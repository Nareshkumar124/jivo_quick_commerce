"""Customer ledger (08 §2.2, owner decisions 2026-12-11, DL-88): what a saved customer owes a
store on staff "pay later" orders.

Entries (chronological, with a running balance; debit = the customer owes more):
- ORDER: a pay-later order placed: debit of its `grand_total` (the current bill: after a T8a
  change it is already the lower one).
- ORDER_CANCELLED: that order cancelled or not delivered (CANCELLED, PAYMENT_FAILED,
  DELIVERY_FAILED, RETURNED): credit of its whole `grand_total` (nothing is owed for it). If
  money was received on it, the balance goes below zero (the store owes the customer) and the
  order is flagged `needs_settlement` until staff record a REFUND.
- PAYMENT: credit; REVERSAL and REFUND: debit (`OrderPayment`).
- Any other order of the customer at that store (paid at the time: app COD/online, or a staff
  order paid at the counter) is listed as ORDER with `pay_later` false and no debit or credit:
  history only, it never changes the balance.

Totals (all time, independent of the date range): `total_billed` = the billable pay-later
bills, `total_received` = net money recorded, `outstanding` = billed - received (negative:
money to give back). The running balance after the last entry equals `outstanding`.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import (
    Count,
    DecimalField,
    F,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce

from apps.core.money import ZERO
from apps.orders.choices import OrderPaymentKind
from apps.orders.models import Order, OrderPayment, StaffCustomer
from apps.orders.staff_payments import NOT_BILLABLE


def can_view_ledger(user) -> bool:
    """Who may read saved customers, ledgers and payment histories (owner decision 2026-12-11):
    the staff order roles (`orders.create_staff_order`: Super Admin, Ops, Store Manager) and the
    view-only Finance role (`roles.LEDGER_VIEW`). Writes keep their own checks."""
    from apps.accounts.roles import LEDGER_VIEW, ORDER_STAFF_CREATE

    if not (user and user.is_active and user.is_staff):
        return False
    return user.has_perm(ORDER_STAFF_CREATE) or user.has_perms(LEDGER_VIEW)


ORDER = "ORDER"
ORDER_CANCELLED = "ORDER_CANCELLED"
MONEY = DecimalField(max_digits=14, decimal_places=2)


@dataclass
class LedgerEntry:
    at: datetime
    kind: str  # ORDER, ORDER_CANCELLED, PAYMENT, REVERSAL, REFUND
    order_id: int
    order_number: str
    debit: Decimal
    credit: Decimal
    balance: Decimal = ZERO
    amount: Decimal = ZERO  # the bill (ORDER rows) or the payment amount
    pay_later: bool = True
    order_status: str = ""
    payment_status: str = ""
    needs_settlement: bool = False
    payment_id: int | None = None
    method: str = ""
    reference: str = ""
    note: str = ""
    reversed: bool = False  # PAYMENT rows: a REVERSAL cancels it


@dataclass
class Ledger:
    customer: StaffCustomer
    date_from: date | None
    date_to: date | None
    opening_balance: Decimal
    entries: list[LedgerEntry] = field(default_factory=list)
    period_debit: Decimal = ZERO
    period_credit: Decimal = ZERO
    closing_balance: Decimal = ZERO
    total_billed: Decimal = ZERO
    total_received: Decimal = ZERO
    outstanding: Decimal = ZERO
    needs_settlement_order_ids: list[int] = field(default_factory=list)


def _ist() -> ZoneInfo:
    return ZoneInfo(settings.STORE_TIME_ZONE)


def _day_start(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=_ist())


def _ended_at(order: Order) -> datetime:
    return (
        order.cancelled_at
        or order.delivery_failed_at
        or order.payment_failed_at
        or order.returned_at
        or order.updated_at
    )


def _customer_orders(customer: StaffCustomer):
    return Order.objects.filter(
        user_id=customer.user_id, store_id=customer.store_id, placed_at__isnull=False
    )


def _entries(customer: StaffCustomer) -> tuple[list[LedgerEntry], list[Order]]:
    orders = list(
        _customer_orders(customer)
        .only(
            "id",
            "order_number",
            "status",
            "payment_status",
            "pay_later",
            "grand_total",
            "amount_received",
            "placed_at",
            "cancelled_at",
            "delivery_failed_at",
            "payment_failed_at",
            "returned_at",
            "updated_at",
        )
        .order_by("placed_at", "id")
    )
    by_id = {order.pk: order for order in orders}
    entries = []
    for order in orders:
        flagged = order.pay_later and order.amount_received > (
            ZERO if order.status in NOT_BILLABLE else order.grand_total
        )
        common = {
            "order_id": order.pk,
            "order_number": order.order_number,
            "pay_later": order.pay_later,
            "order_status": order.status,
            "payment_status": order.payment_status,
            "needs_settlement": flagged,
        }
        debit = order.grand_total if order.pay_later else ZERO
        entries.append(
            LedgerEntry(
                order.placed_at, ORDER, debit=debit, credit=ZERO, amount=order.grand_total, **common
            )
        )
        if order.pay_later and order.status in NOT_BILLABLE:
            entries.append(
                LedgerEntry(
                    _ended_at(order),
                    ORDER_CANCELLED,
                    debit=ZERO,
                    credit=order.grand_total,
                    amount=order.grand_total,
                    **common,
                )
            )
    payments = (
        OrderPayment.objects.filter(order_id__in=by_id)
        .annotate(reversal_id=F("reversed_by__id"))
        .order_by("paid_at", "id")
    )
    for payment in payments:
        order = by_id[payment.order_id]
        credit = payment.kind == OrderPaymentKind.PAYMENT
        entries.append(
            LedgerEntry(
                payment.paid_at,
                payment.kind,
                order_id=order.pk,
                order_number=order.order_number,
                debit=ZERO if credit else payment.amount,
                credit=payment.amount if credit else ZERO,
                amount=payment.amount,
                order_status=order.status,
                payment_status=order.payment_status,
                payment_id=payment.pk,
                method=payment.method,
                reference=payment.reference,
                note=payment.note,
                reversed=payment.reversal_id is not None,
            )
        )
    # Same instant: the bill first, then money, then its cancellation.
    rank = {ORDER: 0, OrderPaymentKind.PAYMENT: 1, OrderPaymentKind.REVERSAL: 2}
    entries.sort(key=lambda e: (e.at, rank.get(e.kind, 3), e.order_id, e.payment_id or 0))
    return entries, orders


def customer_ledger(by, customer_id: int, *, date_from=None, date_to=None) -> Ledger:
    """The ledger of one saved customer (scoped like `customer_book.get_saved_customer`:
    another store's customer is "not found"), for the IST dates `date_from`..`date_to`
    (inclusive, either open). Entries before `date_from` make the `opening_balance`."""
    from apps.orders.customer_book import get_saved_customer

    customer = get_saved_customer(by, customer_id)
    entries, orders = _entries(customer)
    start = _day_start(date_from) if date_from else None
    end = _day_start(date_to) + timedelta(days=1) if date_to else None
    ledger = Ledger(customer, date_from, date_to, opening_balance=ZERO)
    balance = ZERO
    for entry in entries:
        balance += entry.debit - entry.credit
        entry.balance = balance
        if start is not None and entry.at < start:
            ledger.opening_balance = balance
            continue
        if end is not None and entry.at >= end:
            continue
        ledger.entries.append(entry)
        ledger.period_debit += entry.debit
        ledger.period_credit += entry.credit
    ledger.closing_balance = ledger.opening_balance + ledger.period_debit - ledger.period_credit
    pay_later = [order for order in orders if order.pay_later]
    ledger.total_billed = sum(
        (o.grand_total for o in pay_later if o.status not in NOT_BILLABLE), ZERO
    )
    ledger.total_received = sum((o.amount_received for o in pay_later), ZERO)
    ledger.outstanding = ledger.total_billed - ledger.total_received
    ledger.needs_settlement_order_ids = sorted(
        {entry.order_id for entry in entries if entry.needs_settlement}
    )
    return ledger


def _order_sum(expression, *extra, output_field=MONEY) -> Subquery:
    orders = (
        Order.objects.filter(
            *extra,
            user_id=OuterRef("user_id"),
            store_id=OuterRef("store_id"),
            pay_later=True,
            placed_at__isnull=False,
        )
        .order_by()
        .values("user_id")
        .annotate(total=expression)
        .values("total")
    )
    return Subquery(orders, output_field=output_field)


def customer_balances(
    by,
    *,
    store=None,
    q: str = "",
    include_inactive: bool = False,
    only_outstanding: bool = False,
):
    """Saved customers of the user's stores (`customer_book.saved_customers` filters) with
    `total_billed`, `total_received`, `outstanding` (billed - received; negative = money to
    give back), `settlement_orders` (pay-later orders that need settlement) and
    `pay_later_orders`, all as subquery annotations (one query, no N+1). Ordered by outstanding
    (highest first), then name. `only_outstanding`: outstanding != 0."""
    from apps.orders.customer_book import saved_customers

    billable = ~Q(status__in=sorted(NOT_BILLABLE))
    billed = Coalesce(_order_sum(Sum("grand_total"), billable), Value(ZERO), output_field=MONEY)
    received = Coalesce(_order_sum(Sum("amount_received")), Value(ZERO), output_field=MONEY)
    unsettled = (billable & Q(amount_received__gt=F("grand_total"))) | (
        ~billable & Q(amount_received__gt=0)
    )
    count = IntegerField()
    queryset = (
        saved_customers(by, store=store, q=q, include_inactive=include_inactive)
        .annotate(total_billed=billed, total_received=received)
        .annotate(
            outstanding=F("total_billed") - F("total_received"),
            settlement_orders=Coalesce(
                _order_sum(Count("id", filter=unsettled), output_field=count),
                Value(0),
                output_field=count,
            ),
            pay_later_orders=Coalesce(
                _order_sum(Count("id"), output_field=count), Value(0), output_field=count
            ),
        )
    )
    if only_outstanding:
        queryset = queryset.exclude(outstanding=0)
    return queryset.order_by("-outstanding", "name", "id")
