"""Profit and loss (ADR 0005, 08 §10). Owners only: permission `reports.view_profit`. All money is
`Decimal`, every amount **excluding GST**, rounded half-up to the paisa per line.

The Ops Console / admin call only these:
- `can_view_profit(user) -> bool`
- `profit_and_loss(user, *, start, end, store_id=None, period="day", by_store=False)
  -> PnlReport`: rows per period ("day", "month" or "total") and, with `by_store`, per store;
  plus `total` (the whole range, every store asked for).
- `product_margins(user, *, start, end, store_id=None, by_store=False)
  -> list[ProductMarginRow]`: per size (and store), lowest margin first.
Both raise `PermissionDenied` without the permission (or for a store outside the user's scope)
and `ValidationError` for bad dates or ranges (as every report, `REPORT_MAX_RANGE_DAYS`).

The report registry (`apps.reports.registry`: `pnl_summary`, `pnl_monthly`, `product_margin`)
uses `pnl_rows(query, period)` and `margin_rows(query)` for the screens' CSV downloads and exports.

Definitions (08 §10):
- **Sales** come from DELIVERED orders on the IST day of `delivered_at`: units = ordered -
  unavailable. Gross sales = units x price without GST; discounts = the coupon share (the
  invoice rule: pro rata to line value, the last line takes the remainder) without GST;
  refunds = PROCESSED `manual` refunds of those orders, without GST pro rata to the order's
  invoice (taxable / total), then shared over the order's lines pro rata to their net sales.
  `item_unavailable` refunds are already in the lower bill.
- **COGS** = units (paid + free cartons) x the line's `unit_cost` snapshot, else the cost in the
  history at placement. Lines with no cost are counted (`missing_cost_lines`) and their net sales
  (`missing_cost_sales`) are left out of gross profit and margin, never costed at 0.
- **Customer fees** = delivery + small-cart + handling fees without GST (`INVOICE_FEE_GST_RATE`).
- **Rider pay** = earnings BASE, DISTANCE, INCENTIVE and PENALTY on the IST day of `earned_at`
  (tips excluded), store = the task's order store, else the rider's home store, else the store
  applied for. Includes pay kept for failed or returned deliveries (08 §2 notes).
- **Gateway fees** = captured Razorpay payments' `gateway_fee - gateway_fee_tax` on the IST day of
  `captured_at` (any order state: Razorpay keeps the fee on a refund); captures without a known
  fee are counted (`payments_missing_fee`).
- **Stock losses** = DAMAGE units x the movement's `unit_cost` (else the history at that time);
  units without a cost are counted (`missing_cost_damage_units`).
- net sales = gross sales - discounts - refunds; gross profit = net sales - missing-cost sales -
  COGS; net profit = gross profit + customer fees - rider pay - gateway fees - stock losses.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field, fields
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, DecimalField, F, Q, Sum
from django.db.models.functions import Coalesce, TruncDate

from apps.core.money import round_money
from apps.reports.registry import ReportQuery, ist

ZERO = Decimal("0.00")
HUNDRED = Decimal("100")
VIEW_PROFIT = "reports.view_profit"
PERIODS = ("day", "month", "total")
MSG_NO_PERMISSION = "You do not have permission to see profit and loss."
MONEY_FIELD = DecimalField(max_digits=14, decimal_places=2)


def can_view_profit(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and user.is_active
        and user.is_staff
        and user.has_perm(VIEW_PROFIT)
    )


def percent(part: Decimal, whole: Decimal) -> Decimal | None:
    if not whole:
        return None
    return (part * HUNDRED / whole).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def without_gst(amount: Decimal, rate: Decimal) -> Decimal:
    return round_money(amount * HUNDRED / (HUNDRED + (rate or ZERO)))


# --------------------------------------------------------------------------- results


@dataclass
class PnlRow:
    """One P&L row. `period`: the IST day ("day"), the first day of the month ("month") or None
    ("total"). `store`: the store code, or None when stores are not split."""

    period: date | None = None
    store: str | None = None
    delivered_orders: int = 0
    gross_sales: Decimal = ZERO
    discounts: Decimal = ZERO
    refunds: Decimal = ZERO
    cogs: Decimal = ZERO
    missing_cost_lines: int = 0
    missing_cost_sales: Decimal = ZERO
    customer_fees: Decimal = ZERO
    rider_pay: Decimal = ZERO
    gateway_fees: Decimal = ZERO
    payments_missing_fee: int = 0
    stock_losses: Decimal = ZERO
    missing_cost_damage_units: int = 0

    ADDITIVE = (
        "delivered_orders",
        "gross_sales",
        "discounts",
        "refunds",
        "cogs",
        "missing_cost_lines",
        "missing_cost_sales",
        "customer_fees",
        "rider_pay",
        "gateway_fees",
        "payments_missing_fee",
        "stock_losses",
        "missing_cost_damage_units",
    )

    @property
    def net_sales(self) -> Decimal:
        return self.gross_sales - self.discounts - self.refunds

    @property
    def costed_sales(self) -> Decimal:
        """Net sales of the lines that have a cost (the base of the margin)."""
        return self.net_sales - self.missing_cost_sales

    @property
    def gross_profit(self) -> Decimal:
        return self.costed_sales - self.cogs

    @property
    def gross_margin_pct(self) -> Decimal | None:
        return percent(self.gross_profit, self.costed_sales)

    @property
    def net_profit(self) -> Decimal:
        return (
            self.gross_profit
            + self.customer_fees
            - self.rider_pay
            - self.gateway_fees
            - self.stock_losses
        )

    @property
    def complete(self) -> bool:
        """True when no cost or fee was missing."""
        return not (
            self.missing_cost_lines or self.missing_cost_damage_units or self.payments_missing_fee
        )

    def add(self, other: "PnlRow") -> None:
        for name in self.ADDITIVE:
            setattr(self, name, getattr(self, name) + getattr(other, name))

    def as_dict(self) -> dict:
        data = {f.name: getattr(self, f.name) for f in fields(self)}
        for name in (
            "net_sales",
            "costed_sales",
            "gross_profit",
            "gross_margin_pct",
            "net_profit",
            "complete",
        ):
            data[name] = getattr(self, name)
        return data


@dataclass
class PnlReport:
    start: date
    end: date
    period: str
    by_store: bool
    rows: list[PnlRow] = field(default_factory=list)
    total: PnlRow = field(default_factory=PnlRow)


@dataclass
class ProductMarginRow:
    store: str | None
    variant_id: int
    sku: str
    product: str
    variant: str
    units: int = 0  # delivered, paid + free cartons
    free_units: int = 0
    units_missing_cost: int = 0
    revenue: Decimal = ZERO  # net sales without GST, after the coupon and refund shares
    revenue_missing_cost: Decimal = ZERO
    cost: Decimal = ZERO  # lines with a cost

    @property
    def costed_revenue(self) -> Decimal:
        return self.revenue - self.revenue_missing_cost

    @property
    def profit(self) -> Decimal | None:
        if self.units_missing_cost == self.units:
            return None  # no line has a cost
        return self.costed_revenue - self.cost

    @property
    def margin_pct(self) -> Decimal | None:
        profit = self.profit
        return None if profit is None else percent(profit, self.costed_revenue)


# --------------------------------------------------------------------------- building blocks


@dataclass
class _SaleLine:
    day: date
    store: str
    variant_id: int
    sku: str
    product: str
    variant: str
    units: int
    is_free: bool
    gross: Decimal  # without GST, before the coupon share
    net: Decimal  # without GST, after the coupon share
    cost: Decimal | None  # units x unit cost; None = cost missing
    refund: Decimal = ZERO  # this line's share of the order's manual refunds, without GST

    @property
    def revenue(self) -> Decimal:
        """Net sales of the line after its refund share (without GST)."""
        return self.net - self.refund


@dataclass
class _SaleOrder:
    day: date
    store: str
    fees: Decimal  # without GST
    refunds: Decimal  # without GST
    lines: list[_SaleLine]


def _delivered(query: ReportQuery):
    from apps.orders.choices import OrderStatus
    from apps.orders.models import Order

    return Order.objects.filter(
        store__in=query.stores,
        status=OrderStatus.DELIVERED,
        delivered_at__gte=query.since,
        delivered_at__lt=query.until,
    )


def _cost_book():
    from apps.catalog.costs import CostBook
    from apps.catalog.models import VariantCost

    return CostBook(VariantCost.objects.values_list("variant_id", flat=True).distinct())


def _sale_orders(query: ReportQuery, book) -> Iterator[_SaleOrder]:
    from apps.payments.models import Refund, RefundStatus
    from apps.payments.order_refunds import MANUAL

    orders = _delivered(query)
    refunds = dict(
        Refund.objects.filter(order__in=orders, reason=MANUAL, status=RefundStatus.PROCESSED)
        .values("order_id")
        .annotate(amount=Coalesce(Sum("amount"), ZERO, output_field=MONEY_FIELD))
        .values_list("order_id", "amount")
    )
    fee_rate = settings.INVOICE_FEE_GST_RATE
    rows = (
        orders.select_related("store")
        .prefetch_related("items")
        .only(
            "store__code",
            "delivered_at",
            "placed_at",
            "created_at",
            "coupon_discount",
            "delivery_fee",
            "small_cart_fee",
            "handling_fee",
        )
        .order_by("delivered_at", "id")
    )
    tz = ist()
    for order in rows.iterator(chunk_size=500):
        day = order.delivered_at.astimezone(tz).date()
        placed = order.placed_at or order.created_at
        coming = [i for i in order.items.all() if i.quantity > i.quantity_unavailable]
        paid = [i for i in coming if not i.is_free]
        values = [i.selling_price * (i.quantity - i.quantity_unavailable) for i in paid]
        total = sum(values, ZERO)
        discount, left = order.coupon_discount, order.coupon_discount
        shares = {}
        for index, (item, value) in enumerate(zip(paid, values, strict=True)):
            last = index == len(paid) - 1
            share = left if last else (round_money(discount * value / total) if total else ZERO)
            left -= share
            shares[item.pk] = (value, share)
        lines, gross_incl, gross_excl = [], ZERO, ZERO
        for item in coming:
            units = item.quantity - item.quantity_unavailable
            value, share = shares.get(item.pk, (ZERO, ZERO))
            rate = item.gst_rate or ZERO
            unit_cost = item.unit_cost
            if unit_cost is None:
                unit_cost = book.at(item.variant_id, placed)
            net = without_gst(value - share, rate)
            lines.append(
                _SaleLine(
                    day=day,
                    store=order.store.code,
                    variant_id=item.variant_id,
                    sku=item.sku,
                    product=item.product_name,
                    variant=item.variant_name,
                    units=units,
                    is_free=item.is_free,
                    gross=without_gst(value, rate),
                    net=net,
                    cost=None if unit_cost is None else round_money(unit_cost * units),
                )
            )
            gross_incl += value - share
            gross_excl += net
        fees_incl = ZERO
        fees = ZERO
        for amount in (order.delivery_fee, order.small_cart_fee, order.handling_fee):
            if amount > ZERO:
                fees_incl += amount
                fees += without_gst(amount, fee_rate)
        refund = refunds.get(order.pk, ZERO)
        if refund:
            invoice_total, invoice_taxable = gross_incl + fees_incl, gross_excl + fees
            refund = (
                round_money(refund * invoice_taxable / invoice_total) if invoice_total else refund
            )
            _spread_refund(lines, refund)
        yield _SaleOrder(day=day, store=order.store.code, fees=fees, refunds=refund, lines=lines)


def _spread_refund(lines: list[_SaleLine], refund: Decimal) -> None:
    """08 §10: an order's manual refund (without GST) is shared over its lines pro rata to their
    net sales (the last line with sales takes the rounding remainder), so a line left out of the
    margin (no cost) also leaves out its part of the refund."""
    selling = [line for line in lines if line.net > ZERO]
    total = sum((line.net for line in selling), ZERO)
    left = refund
    for index, line in enumerate(selling):
        last = index == len(selling) - 1
        share = left if last else round_money(refund * line.net / total)
        line.refund, left = share, left - share


def _store_codes() -> dict[int, str]:
    from apps.stores.models import DarkStore

    return dict(DarkStore.objects.values_list("pk", "code"))


def _rider_pay(query: ReportQuery) -> Iterator[tuple[date, str, Decimal]]:
    from apps.delivery.choices import EarningType
    from apps.delivery.models import RiderEarning

    rows = (
        RiderEarning.objects.filter(earned_at__gte=query.since, earned_at__lt=query.until)
        .exclude(type=EarningType.TIP)
        .annotate(
            pnl_store=Coalesce(
                "task__order__store_id", "rider__home_store_id", "rider__preferred_store_id"
            )
        )
    )
    if not query.all_stores:
        rows = rows.filter(pnl_store__in=query.stores.values("pk"))
    codes = _store_codes()
    for row in (
        rows.annotate(day=TruncDate("earned_at", tzinfo=ist()))
        .values("day", "pnl_store")
        .annotate(amount=Coalesce(Sum("amount"), ZERO, output_field=MONEY_FIELD))
        .order_by("day", "pnl_store")
    ):
        yield row["day"], codes.get(row["pnl_store"], ""), row["amount"]


def _gateway_fees(query: ReportQuery) -> Iterator[tuple[date, str, Decimal, int]]:
    from apps.payments.fees import FEE_GATEWAYS
    from apps.payments.models import Payment, PaymentAttemptStatus

    known = Q(gateway_fee__isnull=False)
    rows = (
        Payment.objects.filter(
            order__store__in=query.stores,
            status=PaymentAttemptStatus.CAPTURED,
            gateway__in=FEE_GATEWAYS,
            captured_at__gte=query.since,
            captured_at__lt=query.until,
        )
        .annotate(day=TruncDate("captured_at", tzinfo=ist()))
        .values("day", "order__store__code")
        .annotate(
            fees=Coalesce(
                Sum(F("gateway_fee") - Coalesce("gateway_fee_tax", ZERO), filter=known),
                ZERO,
                output_field=MONEY_FIELD,
            ),
            missing=Count("id", filter=~known),
        )
        .order_by("day", "order__store__code")
    )
    for row in rows:
        yield row["day"], row["order__store__code"], row["fees"], row["missing"]


def _stock_losses(query: ReportQuery, book) -> Iterator[tuple[date, str, Decimal, int]]:
    from apps.inventory.models import MovementType, StockMovement

    rows = (
        StockMovement.objects.filter(
            store__in=query.stores,
            type=MovementType.DAMAGE,
            created_at__gte=query.since,
            created_at__lt=query.until,
        )
        .values_list("created_at", "store__code", "variant_id", "delta", "unit_cost")
        .order_by("created_at", "id")
    )
    tz = ist()
    for created_at, code, variant_id, delta, unit_cost in rows.iterator(chunk_size=2000):
        units = -delta
        if unit_cost is None:
            unit_cost = book.at(variant_id, created_at)
        day = created_at.astimezone(tz).date()
        if unit_cost is None:
            yield day, code, ZERO, units
        else:
            yield day, code, round_money(unit_cost * units), 0


def _bucket(day: date, period: str) -> date | None:
    if period == "day":
        return day
    if period == "month":
        return day.replace(day=1)
    return None


def build_pnl(query: ReportQuery, *, period: str = "day", by_store: bool = False) -> PnlReport:
    """The P&L for an already scoped query (no permission check: callers check it)."""
    if period not in PERIODS:
        raise ValueError(f"period must be one of {PERIODS}")
    book = _cost_book()
    rows: dict[tuple, PnlRow] = {}

    def row(day: date, store: str) -> PnlRow:
        key = (_bucket(day, period), store if by_store else None)
        if key not in rows:
            rows[key] = PnlRow(period=key[0], store=key[1])
        return rows[key]

    for order in _sale_orders(query, book):
        target = row(order.day, order.store)
        target.delivered_orders += 1
        target.customer_fees += order.fees
        target.refunds += order.refunds
        for line in order.lines:
            target.gross_sales += line.gross
            target.discounts += line.gross - line.net
            if line.cost is None:
                target.missing_cost_lines += 1
                target.missing_cost_sales += line.revenue
            else:
                target.cogs += line.cost
    for day, store, amount in _rider_pay(query):
        row(day, store).rider_pay += amount
    for day, store, fees, missing in _gateway_fees(query):
        target = row(day, store)
        target.gateway_fees += fees
        target.payments_missing_fee += missing
    for day, store, loss, missing_units in _stock_losses(query, book):
        target = row(day, store)
        target.stock_losses += loss
        target.missing_cost_damage_units += missing_units
    ordered = [rows[key] for key in sorted(rows, key=lambda k: (k[0] or date.min, k[1] or ""))]
    report = PnlReport(
        start=query.start, end=query.end, period=period, by_store=by_store, rows=ordered
    )
    for item in ordered:
        report.total.add(item)
    return report


def build_margins(query: ReportQuery, *, by_store: bool = False) -> list[ProductMarginRow]:
    """Product margins for an already scoped query (no permission check)."""
    book = _cost_book()
    rows: dict[tuple, ProductMarginRow] = {}
    for order in _sale_orders(query, book):
        for line in order.lines:
            key = (order.store if by_store else None, line.variant_id)
            target = rows.get(key)
            if target is None:
                target = rows[key] = ProductMarginRow(
                    store=key[0],
                    variant_id=line.variant_id,
                    sku=line.sku,
                    product=line.product,
                    variant=line.variant,
                )
            target.units += line.units
            target.revenue += line.revenue
            if line.is_free:
                target.free_units += line.units
            if line.cost is None:
                target.units_missing_cost += line.units
                target.revenue_missing_cost += line.revenue
            else:
                target.cost += line.cost

    def order_key(item: ProductMarginRow):
        margin = item.margin_pct
        return (margin is None, margin if margin is not None else ZERO, item.store or "", item.sku)

    return sorted(rows.values(), key=order_key)


# --------------------------------------------------------------------------- owner entry points


def _scoped_query(user, start, end, store_id) -> ReportQuery:
    from apps.reports.services import _dates, scoped_stores
    from apps.stores.services import sees_all_stores

    if not can_view_profit(user):
        raise PermissionDenied(MSG_NO_PERMISSION)
    start, end = _dates(start, end)
    return ReportQuery(
        stores=scoped_stores(user, store_id),
        start=start,
        end=end,
        all_stores=store_id is None and sees_all_stores(user),
    )


def profit_and_loss(
    user,
    *,
    start: date | None = None,
    end: date | None = None,
    store_id: int | None = None,
    period: str = "day",
    by_store: bool = False,
) -> PnlReport:
    if period not in PERIODS:
        raise ValidationError(f"Group by one of: {', '.join(PERIODS)}.")
    return build_pnl(_scoped_query(user, start, end, store_id), period=period, by_store=by_store)


def product_margins(
    user,
    *,
    start: date | None = None,
    end: date | None = None,
    store_id: int | None = None,
    by_store: bool = False,
) -> list[ProductMarginRow]:
    return build_margins(_scoped_query(user, start, end, store_id), by_store=by_store)


# --------------------------------------------------------------------------- registry builders


def _period_label(value: date | None, period: str) -> str:
    if value is None:
        return "total"
    return value.strftime("%Y-%m") if period == "month" else value.isoformat()


def pnl_rows(query: ReportQuery, period: str) -> Iterator[tuple]:
    report = build_pnl(query, period=period, by_store=True)
    for item in report.rows:
        yield (
            _period_label(item.period, period),
            item.store,
            item.delivered_orders,
            item.gross_sales,
            item.discounts,
            item.refunds,
            item.net_sales,
            item.cogs,
            item.gross_profit,
            item.gross_margin_pct,
            item.customer_fees,
            item.rider_pay,
            item.gateway_fees,
            item.stock_losses,
            item.net_profit,
            item.missing_cost_lines,
            item.missing_cost_sales,
            item.missing_cost_damage_units,
            item.payments_missing_fee,
        )


def margin_rows(query: ReportQuery) -> Iterator[tuple]:
    for item in build_margins(query, by_store=True):
        yield (
            item.store,
            item.sku,
            item.product,
            item.variant,
            item.units,
            item.free_units,
            item.revenue,
            item.cost if item.units_missing_cost < item.units else None,
            item.profit,
            item.margin_pct,
            item.units_missing_cost,
            item.revenue_missing_cost,
        )
