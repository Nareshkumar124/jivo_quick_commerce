"""Profit and loss (ADR 0005, 08 §10; brief docs/plan/feature-profit-loss.md). Test case ids
P8-TC-PL-nn.

The `books` fixture is calculated by hand (goods GST 5 % or 18 %, fees 18 %):

Store A, 1 Dec (IST):
- O1 ONLINE delivered 10:00. Oil 2 x ₹210 (snapshot cost ₹95; the history says ₹100: the
  snapshot wins), chia 1 x ₹105 (no cost anywhere: missing). Coupon ₹52.50 -> shares 42.00 /
  10.50. Handling ₹11.80, tip ₹20. Gross 400.00 + 100.00; net 360.00 + 90.00; COGS 190.00.
  Manual refund ₹48.43 -> 48.43 x 460.00 / 484.30 = 46.00, shared over the lines pro rata
  to net sales: oil 36.80, chia 9.20. Fee ₹11.80 (tax 1.80) -> 10.00.
  Rider: base 30 + distance 10 (+ tip 20, excluded).
- O2 SELF (store sale) delivered 12:00: water 10 x ₹110 (18 %, snapshot ₹60) + 1 free carton
  (no snapshot: the history at placement gives ₹60). Gross 932.20, COGS 660.00. No fees.
- O5 delivery failed: no sale; rider base 30 (kept); fee ₹5.90 (tax 0.90) -> 5.00; its damaged
  returned carton: DAMAGE 1 x ₹60. Manual DAMAGE of 2 chia without a cost: missing.
- O6 cancelled: fee ₹2.36 (tax 0.36) -> 2.00 (Razorpay keeps it).
- Rider incentive ₹50 without a task (home store A).
  => delivered 2, gross 1432.20, discounts 50.00, refunds 46.00, net 1336.20, missing sales
  80.80 (90.00 less its refund share 9.20), COGS 850.00, gross profit 405.40 (32.29 %), fees 10.00,
  rider 120.00, gateway 17.00, losses 60.00, net profit 218.40.
Store B, 1 Dec: O4 oil 2 ordered, 1 unavailable (T8a refund ₹210, not subtracted again); cost
  100; payment without a known fee; rider penalty -10.
  => gross 200.00, COGS 100.00, gross profit 100.00 (50.00 %), rider -10.00, net 110.00.
Store A, 2 Dec: O3 oil 1 x ₹210 (cost 100), delivery fee ₹25 -> 21.19. Net profit 121.19.
"""

import csv
import io
import uuid
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from freezegun import freeze_time

from apps.accounts import roles
from apps.accounts.tests.factories import StaffUserFactory
from apps.catalog.models import VariantCost
from apps.catalog.tests.factories import VariantFactory
from apps.delivery.models import DeliveryTask, RiderEarning
from apps.delivery.tests.factories import RiderFactory
from apps.inventory.models import MovementType, StockMovement
from apps.orders.choices import Fulfilment, OrderStatus, PaymentMethod, PaymentStatus
from apps.orders.models import OrderItem
from apps.orders.tests.factories import OrderFactory
from apps.payments.models import Payment, Refund
from apps.reports import pnl, services
from apps.reports.registry import REPORTS
from apps.stores.tests.factories import DarkStoreFactory

pytestmark = pytest.mark.django_db
IST = ZoneInfo("Asia/Kolkata")
D = Decimal
DAY1, DAY2 = date(2026, 12, 1), date(2026, 12, 2)
PROFIT_KEYS = {"pnl_summary", "pnl_monthly", "product_margin"}


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST)


def line(order, variant, quantity, price, *, rate="5.00", cost=None, unavailable=0, free=""):
    price = D(price)
    return OrderItem.objects.create(
        order=order,
        variant=variant,
        product=variant.product,
        product_name=variant.product.name,
        variant_name=variant.name,
        sku=variant.sku,
        gst_rate=D(rate),
        mrp=price if not free else variant.mrp,
        selling_price=D("0.00") if free else price,
        quantity=quantity,
        quantity_unavailable=unavailable,
        line_total=D("0.00") if free else price * (quantity - unavailable),
        is_free=bool(free),
        free_source=free,
        unit_cost=None if cost is None else D(cost),
    )


def pay(order, captured, *, fee=None, tax=None, amount=None):
    return Payment.objects.create(
        order=order,
        gateway="RAZORPAY",
        gateway_order_id=f"order_{uuid.uuid4().hex[:14]}",
        gateway_payment_id=f"pay_{uuid.uuid4().hex[:14]}",
        amount=amount or order.amount_paid or order.grand_total,
        status="CAPTURED",
        captured_at=captured,
        gateway_fee=None if fee is None else D(fee),
        gateway_fee_tax=None if tax is None else D(tax),
    )


def refund(payment, amount, reason, when):
    return Refund.objects.create(
        payment=payment,
        order=payment.order,
        amount=D(amount),
        reason=reason,
        status="PROCESSED",
        processed_at=when,
        idempotency_key=f"{reason}:{uuid.uuid4().hex}",
    )


def earn(rider, kind, amount, when, task=None):
    return RiderEarning.objects.create(
        rider=rider, task=task, type=kind, amount=D(amount), earned_at=when
    )


def task_for(order, rider, when):
    return DeliveryTask.objects.create(
        order=order,
        store=order.store,
        status="DELIVERED",
        rider=rider,
        search_started_at=when,
        distance_km=D("2.00"),
        payout_amount=D("40.00"),
    )


def damage(store, variant, units, when, *, cost=None, order=None):
    with freeze_time(when):
        return StockMovement.objects.create(
            store=store,
            variant=variant,
            delta=-units,
            type=MovementType.DAMAGE,
            reason="damaged",
            on_hand_after=100,
            order=order,
            unit_cost=None if cost is None else D(cost),
        )


def delivered(store, when, **fields):
    fields.setdefault("placed_at", when.replace(hour=when.hour - 1))
    return OrderFactory(store=store, status=OrderStatus.DELIVERED, delivered_at=when, **fields)


@pytest.fixture
def books(db):
    a = DarkStoreFactory(code="PLA")
    b = DarkStoreFactory(code="PLB")
    oil = VariantFactory(sku="PL-OIL")
    chia = VariantFactory(sku="PL-CHIA")
    water = VariantFactory(sku="PL-WATER")
    VariantCost.objects.create(variant=oil, unit_cost=D("100.00"), effective_from=at(DAY1, 0))
    VariantCost.objects.create(
        variant=water, unit_cost=D("60.00"), effective_from=datetime(2026, 11, 1, tzinfo=IST)
    )
    rider_a = RiderFactory(preferred_store=a)
    rider_a.home_store = a
    rider_a.save()
    rider_b = RiderFactory(preferred_store=b)
    rider_b.home_store = b
    rider_b.save()

    o1 = delivered(
        a,
        at(DAY1, 10),
        payment_method=PaymentMethod.ONLINE,
        payment_status=PaymentStatus.PAID,
        mrp_total=D("525.00"),
        item_total=D("525.00"),
        product_discount=D("0.00"),
        coupon_discount=D("52.50"),
        handling_fee=D("11.80"),
        tip=D("20.00"),
        grand_total=D("504.30"),
        amount_paid=D("504.30"),
    )
    line(o1, oil, 2, "210.00", cost="95.00")
    line(o1, chia, 1, "105.00")
    p1 = pay(o1, at(DAY1, 9, 50), fee="11.80", tax="1.80")
    refund(p1, "48.43", "manual", at(DAY1, 18))
    t1 = task_for(o1, rider_a, at(DAY1, 9))
    for kind, amount in (("BASE", "30.00"), ("DISTANCE", "10.00"), ("TIP", "20.00")):
        earn(rider_a, kind, amount, at(DAY1, 10), task=t1)

    o2 = delivered(
        a,
        at(DAY1, 12),
        fulfilment=Fulfilment.SELF,
        store_payment_mode="CASH",
        payment_status=PaymentStatus.COD_COLLECTED,
        mrp_total=D("1100.00"),
        item_total=D("1100.00"),
        product_discount=D("0.00"),
        grand_total=D("1100.00"),
    )
    line(o2, water, 10, "110.00", rate="18.00", cost="60.00")
    line(o2, water, 1, "110.00", rate="18.00", free="VOLUME_OFFER")

    o5 = OrderFactory(
        store=a,
        status=OrderStatus.RETURNED,
        payment_method=PaymentMethod.ONLINE,
        payment_status=PaymentStatus.PAID,
        placed_at=at(DAY1, 13),
        delivery_failed_at=at(DAY1, 14),
        returned_at=at(DAY1, 15),
        mrp_total=D("210.00"),
        item_total=D("210.00"),
        product_discount=D("0.00"),
        grand_total=D("210.00"),
        amount_paid=D("210.00"),
    )
    line(o5, oil, 1, "210.00", cost="100.00")
    pay(o5, at(DAY1, 13, 5), fee="5.90", tax="0.90")
    t5 = task_for(o5, rider_a, at(DAY1, 13))
    earn(rider_a, "BASE", "30.00", at(DAY1, 13, 30), task=t5)
    damage(a, water, 1, at(DAY1, 15), cost="60.00", order=o5)
    damage(a, chia, 2, at(DAY1, 16))

    o6 = OrderFactory(
        store=a,
        status=OrderStatus.CANCELLED,
        payment_method=PaymentMethod.ONLINE,
        payment_status=PaymentStatus.REFUNDED,
        placed_at=at(DAY1, 17),
        cancelled_at=at(DAY1, 17, 10),
    )
    pay(o6, at(DAY1, 17, 2), fee="2.36", tax="0.36", amount=D("300.00"))
    earn(rider_a, "INCENTIVE", "50.00", at(DAY1, 20))

    o4 = delivered(
        b,
        at(DAY1, 15),
        payment_method=PaymentMethod.ONLINE,
        payment_status=PaymentStatus.PAID,
        mrp_total=D("210.00"),
        item_total=D("210.00"),
        product_discount=D("0.00"),
        grand_total=D("210.00"),
        amount_paid=D("420.00"),
    )
    line(o4, oil, 2, "210.00", cost="100.00", unavailable=1)
    p4 = pay(o4, at(DAY1, 14))
    refund(p4, "210.00", "item_unavailable", at(DAY1, 14, 30))
    earn(rider_b, "PENALTY", "-10.00", at(DAY1, 19))

    o3 = delivered(
        a,
        at(DAY2, 9),
        mrp_total=D("210.00"),
        item_total=D("210.00"),
        product_discount=D("0.00"),
        delivery_fee=D("25.00"),
        grand_total=D("235.00"),
    )
    line(o3, oil, 1, "210.00", cost="100.00")
    return {"a": a, "b": b, "oil": oil, "chia": chia, "water": water}


@pytest.fixture
def owner():
    user = StaffUserFactory(email=f"{uuid.uuid4().hex[:12]}@jivo.test")
    user.groups.add(Group.objects.get(name=roles.SUPER_ADMIN))
    return user


def figures(row) -> dict:
    data = row.as_dict()
    return {key: data[key] for key in data if key not in ("period", "store")}


STORE_A_DAY1 = {
    "delivered_orders": 2,
    "gross_sales": D("1432.20"),
    "discounts": D("50.00"),
    "refunds": D("46.00"),
    "net_sales": D("1336.20"),
    "cogs": D("850.00"),
    "missing_cost_lines": 1,
    "missing_cost_sales": D("80.80"),
    "costed_sales": D("1255.40"),
    "gross_profit": D("405.40"),
    "gross_margin_pct": D("32.29"),
    "customer_fees": D("10.00"),
    "rider_pay": D("120.00"),
    "gateway_fees": D("17.00"),
    "payments_missing_fee": 0,
    "stock_losses": D("60.00"),
    "missing_cost_damage_units": 2,
    "net_profit": D("218.40"),
    "complete": False,
}


class TestFigures:
    def test_hand_calculated_day_and_store(self, books, owner):
        """P8-TC-PL-12: every line of the formula on the hand-calculated fixture (discounts,
        manual refund, free carton, SELF order, damage, missing cost, gateway fees, rider pay
        without tips, T8a not counted twice, failed and cancelled orders' costs only)."""
        report = pnl.profit_and_loss(owner, start=DAY1, end=DAY2, period="day", by_store=True)
        rows = {(row.period, row.store): row for row in report.rows}
        assert list(rows) == [(DAY1, "PLA"), (DAY1, "PLB"), (DAY2, "PLA")]
        assert figures(rows[(DAY1, "PLA")]) == STORE_A_DAY1
        b = rows[(DAY1, "PLB")]
        assert (b.delivered_orders, b.gross_sales, b.refunds, b.cogs) == (
            1,
            D("200.00"),
            D("0.00"),
            D("100.00"),
        )
        assert (b.gross_profit, b.gross_margin_pct, b.rider_pay) == (
            D("100.00"),
            D("50.00"),
            D("-10.00"),
        )
        assert (b.payments_missing_fee, b.gateway_fees, b.net_profit) == (1, D("0.00"), D("110.00"))
        day2 = rows[(DAY2, "PLA")]
        assert (day2.customer_fees, day2.net_profit, day2.complete) == (
            D("21.19"),
            D("121.19"),
            True,
        )
        assert report.total.net_profit == D("449.59")
        assert report.total.delivered_orders == 4

    def test_month_and_total_grouping(self, books, owner):
        """P8-TC-PL-13: by month (per store and all stores) and the whole range."""
        months = pnl.profit_and_loss(owner, start=DAY1, end=DAY2, period="month", by_store=True)
        assert [(row.period, row.store) for row in months.rows] == [
            (date(2026, 12, 1), "PLA"),
            (date(2026, 12, 1), "PLB"),
        ]
        assert months.rows[0].net_profit == D("339.59")  # 218.40 + 121.19
        total = pnl.profit_and_loss(owner, start=DAY1, end=DAY2, period="total")
        (row,) = total.rows
        assert (row.period, row.store) == (None, None)
        assert (row.gross_sales, row.cogs, row.gross_profit, row.net_profit) == (
            D("1832.20"),
            D("1050.00"),
            D("605.40"),
            D("449.59"),
        )
        assert row.gross_margin_pct == D("36.57")  # 605.40 / 1655.40
        days = pnl.profit_and_loss(owner, start=DAY1, end=DAY2)
        assert [(r.period, r.store) for r in days.rows] == [(DAY1, None), (DAY2, None)]
        assert days.rows[0].net_profit == D("328.40")  # 218.40 + 110.00

    def test_one_store(self, books, owner):
        """P8-TC-PL-13: a store filter keeps only that store's sales and costs."""
        report = pnl.profit_and_loss(owner, start=DAY1, end=DAY1, store_id=books["b"].pk)
        (row,) = report.rows
        assert (row.delivered_orders, row.rider_pay, row.net_profit) == (
            1,
            D("-10.00"),
            D("110.00"),
        )

    def test_product_margins(self, books, owner):
        """P8-TC-PL-14: per size: units (incl. free), net sales, cost, profit, margin; lowest
        margin first; a size without any cost has no profit or margin (not 0)."""
        rows = pnl.product_margins(owner, start=DAY1, end=DAY2)
        assert [
            (r.sku, r.units, r.free_units, r.revenue, r.cost, r.profit, r.margin_pct) for r in rows
        ] == [
            ("PL-WATER", 11, 1, D("932.20"), D("660.00"), D("272.20"), D("29.20")),
            ("PL-OIL", 4, 0, D("723.20"), D("390.00"), D("333.20"), D("46.07")),
            ("PL-CHIA", 1, 0, D("80.80"), D("0.00"), None, None),
        ]
        by_store = pnl.product_margins(owner, start=DAY1, end=DAY2, by_store=True)
        assert {(r.store, r.sku, r.units) for r in by_store} >= {
            ("PLA", "PL-OIL", 3),
            ("PLB", "PL-OIL", 1),
        }

    def test_refund_share_of_a_missing_cost_line_is_left_out_too(self, books, owner):
        """Review fix (08 §10): the manual refund is shared over the order's lines, so the line
        without a cost leaves out its refund share with its sale; the costed lines' margin base
        is lowered only by their own share (oil 36.80 of 46.00)."""
        report = pnl.profit_and_loss(owner, start=DAY1, end=DAY1, store_id=books["a"].pk)
        row = report.rows[0]
        assert row.refunds == D("46.00")
        assert row.missing_cost_sales == D("80.80")  # 90.00 - 9.20
        # costed base = oil 360.00 - 36.80 + water 932.20 (the free carton has no sales)
        assert row.costed_sales == D("1255.40")
        margins = {r.sku: r for r in pnl.product_margins(owner, start=DAY1, end=DAY1)}
        assert margins["PL-CHIA"].revenue_missing_cost == D("80.80")
        assert margins["PL-OIL"].revenue == D("523.20")  # 360.00 - 36.80 + O4 200.00

    def test_refund_spread_rounding_goes_to_the_last_line(self):
        lines = [
            pnl._SaleLine(DAY1, "S", n, "s", "p", "v", 1, False, D("1"), D(net), None)
            for n, net in enumerate(("10.00", "10.00", "10.00"))
        ]
        lines.append(pnl._SaleLine(DAY1, "S", 9, "s", "p", "v", 1, True, D("0"), D("0"), None))
        pnl._spread_refund(lines, D("10.00"))
        assert [line.refund for line in lines] == [D("3.33"), D("3.33"), D("3.34"), D("0.00")]

    def test_query_count_does_not_grow_with_orders(self, books):
        """Review fix: build_pnl and build_margins use a fixed number of queries (N vs 2N)."""
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        from apps.reports.registry import ReportQuery
        from apps.stores.models import DarkStore

        query = ReportQuery(stores=DarkStore.objects.all(), start=DAY1, end=DAY2, all_stores=True)

        def counts():
            with CaptureQueriesContext(connection) as pnl_queries:
                pnl.build_pnl(query, period="day", by_store=True)
            with CaptureQueriesContext(connection) as margin_queries:
                pnl.build_margins(query, by_store=True)
            return len(pnl_queries), len(margin_queries)

        before = counts()
        for hour in range(10, 15):  # 5 more delivered orders with lines, refunds and payments
            order = delivered(
                books["a"],
                at(DAY2, hour),
                mrp_total=D("210.00"),
                item_total=D("210.00"),
                product_discount=D("0.00"),
                grand_total=D("210.00"),
            )
            line(order, books["oil"], 1, "210.00", cost="100.00")
            line(order, books["chia"], 1, "105.00")
        assert counts() == before

    def test_empty_range(self, books, owner):
        report = pnl.profit_and_loss(owner, start=date(2026, 10, 1), end=date(2026, 10, 2))
        assert report.rows == []
        assert report.total.net_profit == D("0.00")
        assert report.total.gross_margin_pct is None

    def test_bad_period_and_dates(self, books, owner):
        with pytest.raises(ValidationError):
            pnl.profit_and_loss(owner, start=DAY1, end=DAY1, period="week")
        with pytest.raises(ValidationError):
            pnl.profit_and_loss(owner, start=DAY2, end=DAY1)
        with pytest.raises(ValueError, match="period"):
            pnl.build_pnl(None, period="year")

    def test_cost_entered_later_fills_a_missing_snapshot(self, books, owner):
        """P8-TC-PL-15: a back-dated cost fills lines that had none; snapshots stay."""
        VariantCost.objects.create(
            variant=books["chia"], unit_cost=D("40.00"), effective_from=at(DAY1, 0)
        )
        row = pnl.profit_and_loss(owner, start=DAY1, end=DAY1, store_id=books["a"].pk).rows[0]
        assert (row.missing_cost_lines, row.missing_cost_sales, row.cogs) == (
            0,
            D("0.00"),
            D("890.00"),
        )
        assert (row.missing_cost_damage_units, row.stock_losses) == (0, D("140.00"))


class TestAccess:
    def test_owner_roles_have_the_permission(self, owner, superuser):
        """P8-TC-PL-16: Super Admin (group) and superusers only."""
        assert pnl.can_view_profit(owner)
        assert pnl.can_view_profit(superuser)
        assert PROFIT_KEYS <= {spec.key for spec in services.available_reports(owner)}
        assert PROFIT_KEYS <= {spec.key for spec in services.available_reports(superuser)}

    @pytest.mark.parametrize("role", sorted(set(roles.ROLE_PERMISSIONS) - {roles.SUPER_ADMIN}))
    def test_every_other_role_is_refused(self, books, role):
        """P8-TC-PL-17: Ops, Store Manager, Store Staff, Catalog Manager, Support and Finance
        see no profit, no margin and no cost (service, report list, report, CSV, export)."""
        user = StaffUserFactory(email=f"{uuid.uuid4().hex[:12]}@jivo.test")
        user.groups.add(Group.objects.get(name=role))
        assert not pnl.can_view_profit(user)
        with pytest.raises(PermissionDenied):
            pnl.profit_and_loss(user, start=DAY1, end=DAY1)
        with pytest.raises(PermissionDenied):
            pnl.product_margins(user, start=DAY1, end=DAY1)
        assert not PROFIT_KEYS & {spec.key for spec in services.available_reports(user)}
        for key in PROFIT_KEYS:
            with pytest.raises(PermissionDenied):
                services.run_report(user, key, start=DAY1, end=DAY1)
            with pytest.raises(PermissionDenied):
                services.report_csv(user, key, start=DAY1, end=DAY1)
            with pytest.raises(PermissionDenied):
                services.request_export(user, key, start=DAY1, end=DAY1)

    def test_customer_and_plain_staff_are_refused(self, user, staff_user):
        assert not pnl.can_view_profit(user)
        assert not pnl.can_view_profit(staff_user)
        assert not pnl.can_view_profit(None)
        with pytest.raises(PermissionDenied):
            pnl.profit_and_loss(staff_user)


class TestRegistryAndCsv:
    def test_reports_are_registered_with_the_profit_permission(self):
        for key in PROFIT_KEYS:
            assert REPORTS[key].permission == "reports.view_profit"

    def test_pnl_csv(self, books, owner):
        """P8-TC-PL-18: CSV download of the daily P&L (owner)."""
        content = services.report_csv(owner, "pnl_summary", start=DAY1, end=DAY2)
        rows = list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))
        assert [(r["period"], r["store"]) for r in rows] == [
            ("2026-12-01", "PLA"),
            ("2026-12-01", "PLB"),
            ("2026-12-02", "PLA"),
        ]
        first = rows[0]
        assert (first["net_sales"], first["gross_margin_pct"], first["net_profit"]) == (
            "1336.20",
            "32.29",
            "218.40",
        )
        assert first["missing_cost_lines"] == "1"
        monthly = services.run_report(owner, "pnl_monthly", start=DAY1, end=DAY2)
        assert [row[:2] for row in monthly.rows] == [["2026-12", "PLA"], ["2026-12", "PLB"]]

    def test_margin_csv(self, books, owner):
        result = services.run_report(owner, "product_margin", start=DAY1, end=DAY2)
        rows = [dict(zip(result.columns, row, strict=True)) for row in result.rows]
        chia = next(r for r in rows if r["sku"] == "PL-CHIA")
        assert (chia["cost"], chia["profit"], chia["margin_pct"], chia["units_missing_cost"]) == (
            "",
            "",
            "",
            "1",
        )
        water = next(r for r in rows if r["sku"] == "PL-WATER")
        assert (water["units"], water["free_units"], water["profit"]) == ("11", "1", "272.20")

    def test_export_runs_for_the_owner(self, books, owner, django_capture_on_commit_callbacks):
        with django_capture_on_commit_callbacks(execute=True):
            export = services.request_export(owner, "product_margin", start=DAY1, end=DAY2)
        export.refresh_from_db()
        assert (export.status, export.row_count) == ("DONE", 4)
