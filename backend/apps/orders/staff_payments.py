"""Payments staff record on pay-later orders (08 §2.2, owner decisions 2026-12-11, DL-88).

Only a staff "pay later" order (`Order.pay_later`) takes recorded payments; the app COD and
online flows are unchanged. Every write runs in one transaction under the order row lock and
appends one `OrderPayment` row (never changed or deleted):

- `record_staff_payment`: money received (CASH, UPI, BANK_TRANSFER, CHEQUE), any time before or
  after delivery; `0 < amount <= amount_due` (no overpayment). Permission
  `orders.create_staff_order` and the order in the user's stores (else "not found").
- `reverse_staff_payment`: a recorded payment was a mistake: a REVERSAL row of the same amount.
- `refund_staff_payment`: money handed back to the customer, only the part received above what
  is due (a cancelled or failed order, or a bill lowered by T8a after a payment).
  Both need `orders.reverse_payment` (Super Admin, Store Manager).
- `mark_paid_in_full` (`orders.services.mark_staff_order_paid`): one payment of the whole
  amount still due.

Money: `Order.amount_received` = PAYMENT - REVERSAL - REFUND (never `amount_paid`, which is the
ONLINE capture and drives gateway refunds). What is owed:
- `billable_total` = `grand_total`, or 0 once the order is CANCELLED / PAYMENT_FAILED /
  DELIVERY_FAILED / RETURNED (nothing is owed for goods never handed over);
- `amount_due` = max(billable_total - amount_received, 0);
- `needs_settlement` = amount_received > billable_total (money to give back or keep by hand;
  nothing happens automatically, staff record a REFUND).

`payment_status` of a pay-later order follows the money while it is billable: nothing received
PAYMENT_PENDING, some PARTIALLY_PAID, all COD_COLLECTED (`paid_later_at` = when the last
payment completed it, `store_payment_mode` = its method when CASH or UPI, else empty). A
cancelled or failed order keeps FAILED (08 T12/T13). The apps see COD_PENDING for both staff-only
values (`choices.app_payment_status`).
"""

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as FormError
from django.db import transaction
from django.db.models import BooleanField, Case, DecimalField, F, Q, Value, When
from django.db.models.functions import Greatest
from django.utils import timezone

from apps.core import audit
from apps.core.errors import ErrorCode
from apps.core.exceptions import ApiError
from apps.core.money import ZERO, money_str, rupees
from apps.orders.choices import (
    STAFF_DUE_STATUSES,
    OrderPaymentKind,
    OrderStatus,
    PaymentStatus,
    StaffPaymentMethod,
    StorePaymentMode,
)
from apps.orders.models import Order, OrderPayment

# Orders that owe nothing any more: the goods were never handed over (or came back).
NOT_BILLABLE = frozenset(
    {
        OrderStatus.CANCELLED,
        OrderStatus.PAYMENT_FAILED,
        OrderStatus.DELIVERY_FAILED,
        OrderStatus.RETURNED,
    }
)
REFERENCE_MAX = OrderPayment._meta.get_field("reference").max_length
NOTE_MAX = OrderPayment._meta.get_field("note").max_length
TOKEN_MAX = OrderPayment._meta.get_field("client_token").max_length
CENT = Decimal("0.01")

# Form error codes (`ValidationError.code`) the panel can map.
AMOUNT_INVALID = "AMOUNT_INVALID"
AMOUNT_ABOVE_DUE = "AMOUNT_ABOVE_DUE"
NOTHING_DUE = "NOTHING_DUE"
PAID_AT_INVALID = "PAID_AT_INVALID"

MSG_NOT_FOUND = "Order not found."
MSG_PAYMENT_NOT_FOUND = "Payment not found."
MSG_NO_PERMISSION = "You do not have permission to do this."
MSG_REVERSE_NO_PERMISSION = "You do not have permission to reverse or refund payments."
MSG_NOT_PAY_LATER = "Payments can be recorded only on pay-later orders."
MSG_METHOD = "Choose how the customer paid: cash, UPI, bank transfer or cheque."
MSG_AMOUNT = "Enter an amount above 0 with at most 2 decimals."
MSG_ABOVE_DUE = "The amount is more than what is still due ({due})."
MSG_NOTHING_DUE = "Nothing is due on this order."
MSG_NOT_BILLABLE = "This order was cancelled or not delivered: nothing is due."
MSG_PAID_AT_FUTURE = "The payment date cannot be in the future."
MSG_PAID_AT_BEFORE = "The payment date cannot be before the order was made."
MSG_PAID_AT_INVALID = "Enter a valid payment date."
MSG_TOKEN_REUSED = "This form was already used for another payment. Reload the page."  # noqa: S105
MSG_REASON = "Enter a reason."
MSG_NOT_A_PAYMENT = "Only a payment can be reversed."
MSG_REVERSAL_ABOVE_RECEIVED = (
    "This payment cannot be reversed: the order has only {received} received after refunds."
)
MSG_NO_EXCESS = "Nothing to refund: the customer has not paid more than is due."
MSG_ABOVE_EXCESS = "The refund is more than the extra money received ({excess})."


@dataclass
class PaymentRecord:
    payment: OrderPayment | None  # None: mark paid on a ₹0 bill (nothing to record)
    order: Order
    created: bool  # False: a repeat (same client token, or an already reversed payment)


# --------------------------------------------------------------------------- money helpers


def billable_total(order: Order) -> Decimal:
    return ZERO if order.status in NOT_BILLABLE else order.grand_total


def amount_due(order: Order) -> Decimal:
    """What the customer still owes on a pay-later order (0 for any other order)."""
    if not order.pay_later:
        return ZERO
    return max(billable_total(order) - order.amount_received, ZERO)


def excess_received(order: Order) -> Decimal:
    """Money received above what is due (to hand back, `refund_staff_payment`)."""
    return max(order.amount_received - billable_total(order), ZERO)


def needs_settlement(order: Order) -> bool:
    return bool(order.pay_later) and order.amount_received > billable_total(order)


def with_dues(queryset):
    """`queryset` (of `Order`) annotated with `billable_total`, `amount_due` and
    `needs_settlement`, the same rules as the functions above, for lists and filters."""
    money = DecimalField(max_digits=12, decimal_places=2)
    billable = Case(
        When(status__in=sorted(NOT_BILLABLE), then=Value(ZERO)),
        default=F("grand_total"),
        output_field=money,
    )
    return queryset.annotate(billable_total=billable).annotate(
        amount_due=Case(
            When(pay_later=True, then=Greatest(F("billable_total") - F("amount_received"), ZERO)),
            default=Value(ZERO),
            output_field=money,
        ),
        needs_settlement=Case(
            When(Q(pay_later=True) & Q(amount_received__gt=F("billable_total")), then=Value(True)),
            default=Value(False),
            output_field=BooleanField(),
        ),
    )


# --------------------------------------------------------------------------- permissions


def can_record_payment(user) -> bool:
    from apps.orders.services import can_create_staff_orders

    return can_create_staff_orders(user)


def can_reverse_payment(user) -> bool:
    """Reversals and refunds: `orders.reverse_payment` (Super Admin, Store Manager)."""
    from apps.accounts.roles import ORDER_REVERSE_PAYMENT

    return bool(user and user.is_active and user.is_staff and user.has_perm(ORDER_REVERSE_PAYMENT))


def _locked_order(by, order_id) -> Order:
    from apps.orders.store_ops import staff_orders

    order = None
    if isinstance(order_id, int) and not isinstance(order_id, bool):
        order = staff_orders(by).select_for_update(of=("self",)).filter(pk=order_id).first()
    if order is None:
        raise FormError(MSG_NOT_FOUND)
    return order


def _check_pay_later(order: Order) -> None:
    if not order.pay_later:
        raise ApiError(
            ErrorCode.INVALID_STATE_TRANSITION,
            MSG_NOT_PAY_LATER,
            details={"status": order.status, "payment_status": order.payment_status},
        )


# --------------------------------------------------------------------------- input


def _field_error(field: str, message: str, code: str | None = None) -> FormError:
    return FormError({field: [FormError(message, code=code)]})


_AMOUNT_RE = re.compile(r"[0-9]{1,12}(\.[0-9]{1,2})?")


def _amount(raw, field: str = "amount") -> Decimal:
    """A typed amount: > 0, at most 2 decimals (no floats), else `ValidationError`."""
    if raw is None or isinstance(raw, bool | float):
        raise _field_error(field, MSG_AMOUNT, AMOUNT_INVALID)
    text = str(raw).strip().replace(",", "")
    if not _AMOUNT_RE.fullmatch(text):
        # ASCII digits only, at most 2 decimals: no exponents ("1e30"), signs or other scripts
        raise _field_error(field, MSG_AMOUNT, AMOUNT_INVALID)
    value = Decimal(text)
    if value <= 0:
        raise _field_error(field, MSG_AMOUNT, AMOUNT_INVALID)
    return value.quantize(CENT)


def _method(raw) -> str:
    if raw not in StaffPaymentMethod.values:
        raise _field_error("method", MSG_METHOD)
    return raw


def _text(raw, limit: int) -> str:
    return " ".join(str(raw or "").split())[:limit]


def _reason(raw) -> str:
    reason = _text(raw, NOTE_MAX)
    if not reason:
        raise _field_error("reason", MSG_REASON)
    return reason


def _ist() -> ZoneInfo:
    return ZoneInfo(settings.STORE_TIME_ZONE)


def _paid_at(raw, order: Order, now: datetime) -> datetime:
    """When the money moved: now by default; a `date` means that IST day (today: now; an
    earlier day: 12:00 IST, never before the order). Never in the future, never before the
    order's IST day."""
    if raw in (None, ""):
        return now
    order_day = timezone.localdate(order.created_at, _ist())
    if isinstance(raw, datetime):
        when = raw if timezone.is_aware(raw) else timezone.make_aware(raw, _ist())
        day = timezone.localdate(when, _ist())
    elif isinstance(raw, date):
        day = raw
        if raw == timezone.localdate(now, _ist()):
            when = now
        else:
            when = max(datetime.combine(raw, time(12), tzinfo=_ist()), order.created_at)
    else:
        raise _field_error("paid_at", MSG_PAID_AT_INVALID, PAID_AT_INVALID)
    if when > now + timedelta(minutes=1):
        raise _field_error("paid_at", MSG_PAID_AT_FUTURE, PAID_AT_INVALID)
    if day < order_day:
        raise _field_error("paid_at", MSG_PAID_AT_BEFORE, PAID_AT_INVALID)
    return when


# --------------------------------------------------------------------------- the one writer


def sync_payment_status(order: Order, *, method: str = "", when: datetime | None = None) -> list:
    """Set a pay-later order's `payment_status` (and `paid_later_at`, `store_payment_mode`)
    from `amount_received` while it is billable. Returns the changed field names (not saved).
    Anything that is not a billable pay-later order in a staff money status is left alone."""
    if not order.pay_later or order.status in NOT_BILLABLE:
        return []
    if order.payment_status not in (*STAFF_DUE_STATUSES, PaymentStatus.COD_COLLECTED):
        return []
    received = order.amount_received
    if received >= order.grand_total:
        status = PaymentStatus.COD_COLLECTED
    elif received > 0:
        status = PaymentStatus.PARTIALLY_PAID
    else:
        status = PaymentStatus.PAYMENT_PENDING
    changed = []
    if status == PaymentStatus.COD_COLLECTED:
        if order.payment_status != PaymentStatus.COD_COLLECTED:
            order.paid_later_at = when or timezone.now()
            order.store_payment_mode = method if method in StorePaymentMode.values else ""
            changed += ["paid_later_at", "store_payment_mode"]
    elif order.paid_later_at is not None or order.store_payment_mode:
        order.paid_later_at = None
        order.store_payment_mode = ""
        changed += ["paid_later_at", "store_payment_mode"]
    if order.payment_status != status:
        order.payment_status = status
        changed.append("payment_status")
    return changed


def _write(
    order: Order,
    by,
    *,
    kind: str,
    amount: Decimal,
    method: str,
    paid_at: datetime,
    reference: str = "",
    note: str = "",
    token: str = "",
    reversal_of: OrderPayment | None = None,
) -> OrderPayment:
    """Append one row and keep the order in step. The caller holds the order row lock."""
    payment = OrderPayment.objects.create(
        order=order,
        kind=kind,
        amount=amount,
        method=method,
        reference=reference,
        note=note,
        paid_at=paid_at,
        recorded_by=by if getattr(by, "pk", None) else None,
        reversal_of=reversal_of,
        client_token=token,
    )
    order.amount_received += payment.signed_amount
    changed = sync_payment_status(order, method=method, when=paid_at)
    order.save(update_fields=["amount_received", *changed, "updated_at"])
    from apps.orders.invoices import forget_pdf_on_commit

    forget_pdf_on_commit(order.pk)  # the invoice's "amount due" line changed
    return payment


def _replay(order: Order, token: str, kind: str, amount: Decimal, method: str):
    if not token:
        return None
    payment = OrderPayment.objects.filter(order=order, client_token=token).first()
    if payment is None:
        return None
    if (payment.kind, payment.amount, payment.method) != (kind, amount, method):
        raise FormError(MSG_TOKEN_REUSED)
    return payment


def _audit(by, action: str, order: Order, payment: OrderPayment | None, ip, **extra) -> None:
    audit.record(
        by,
        action,
        order,
        {
            "payment_id": payment.pk if payment else None,
            "kind": payment.kind if payment else None,
            "amount": money_str(payment.amount) if payment else "0.00",
            "method": payment.method if payment else None,
            "amount_received": money_str(order.amount_received),
            "payment_status": order.payment_status,
            **extra,
        },
        ip=ip,
    )


# --------------------------------------------------------------------------- services


def record_staff_payment(
    by,
    order_id: int,
    *,
    amount,
    method: str,
    reference: str = "",
    note: str = "",
    paid_at=None,
    client_token: str = "",
    ip: str | None = None,
) -> PaymentRecord:
    """Record money received on a pay-later order (08 §2.2, DL-88). See the module doc.

    Raises `PermissionDenied` (no `orders.create_staff_order`), `ValidationError` (an order
    outside the user's stores: "not found"; `amount` invalid, above the amount due, or nothing
    due, codes AMOUNT_INVALID / AMOUNT_ABOVE_DUE / NOTHING_DUE; `method`; `paid_at` in the future
    or before the order; a reused `client_token` with other data) or `ApiError`
    INVALID_STATE_TRANSITION (not a pay-later order). `client_token` (the form's one-time token):
    a repeat returns the first payment with `created=False`."""
    if not can_record_payment(by):
        raise PermissionDenied(MSG_NO_PERMISSION)
    method = _method(method)
    amount = _amount(amount)
    reference = _text(reference, REFERENCE_MAX)
    note = _text(note, NOTE_MAX)
    token = _text(client_token, TOKEN_MAX)
    with transaction.atomic():
        order = _locked_order(by, order_id)
        replay = _replay(order, token, OrderPaymentKind.PAYMENT, amount, method)
        if replay is not None:
            return PaymentRecord(replay, order, created=False)
        _check_pay_later(order)
        due = amount_due(order)
        if due <= 0:
            message = MSG_NOT_BILLABLE if order.status in NOT_BILLABLE else MSG_NOTHING_DUE
            raise _field_error("amount", message, NOTHING_DUE)
        if amount > due:
            raise _field_error("amount", MSG_ABOVE_DUE.format(due=rupees(due)), AMOUNT_ABOVE_DUE)
        when = _paid_at(paid_at, order, timezone.now())
        payment = _write(
            order,
            by,
            kind=OrderPaymentKind.PAYMENT,
            amount=amount,
            method=method,
            paid_at=when,
            reference=reference,
            note=note,
            token=token,
        )
        _audit(by, "order.payment_record", order, payment, ip, reference=bool(reference))
    return PaymentRecord(payment, order, created=True)


def reverse_staff_payment(
    by, payment_id: int, *, reason: str, ip: str | None = None
) -> PaymentRecord:
    """Cancel a recorded PAYMENT that was a mistake: a REVERSAL row of the same amount and
    method (`note` = `reason`), `amount_received` and `payment_status` follow. Needs
    `orders.reverse_payment` (`PermissionDenied`); a payment of an order outside the user's
    stores is "not found". A payment already reversed returns its reversal (`created=False`).
    Refused when the order has less received than the payment (a refund already gave it back)."""
    if not can_reverse_payment(by):
        raise PermissionDenied(MSG_REVERSE_NO_PERMISSION)
    reason = _reason(reason)
    from apps.orders.store_ops import staff_orders

    valid = isinstance(payment_id, int) and not isinstance(payment_id, bool)
    order_id = (
        OrderPayment.objects.filter(pk=payment_id, order__in=staff_orders(by))
        .values_list("order_id", flat=True)
        .first()
        if valid
        else None
    )
    if order_id is None:
        raise FormError(MSG_PAYMENT_NOT_FOUND)
    with transaction.atomic():
        order = _locked_order(by, order_id)
        payment = OrderPayment.objects.get(pk=payment_id)
        if payment.kind != OrderPaymentKind.PAYMENT:
            raise FormError(MSG_NOT_A_PAYMENT)
        existing = OrderPayment.objects.filter(reversal_of=payment).first()
        if existing is not None:
            return PaymentRecord(existing, order, created=False)
        if payment.amount > order.amount_received:
            raise FormError(
                MSG_REVERSAL_ABOVE_RECEIVED.format(received=rupees(order.amount_received))
            )
        reversal = _write(
            order,
            by,
            kind=OrderPaymentKind.REVERSAL,
            amount=payment.amount,
            method=payment.method,
            paid_at=timezone.now(),
            reference=payment.reference,
            note=reason,
            reversal_of=payment,
        )
        _audit(by, "order.payment_reverse", order, reversal, ip, reversal_of=payment.pk)
    return PaymentRecord(reversal, order, created=True)


def refund_staff_payment(
    by,
    order_id: int,
    *,
    amount,
    method: str,
    reason: str,
    reference: str = "",
    paid_at=None,
    client_token: str = "",
    ip: str | None = None,
) -> PaymentRecord:
    """Record money handed back to the customer (settling an order that `needs_settlement`):
    a REFUND row, `0 < amount <= excess_received(order)`. Needs `orders.reverse_payment`.
    Same scope, input and `client_token` rules as `record_staff_payment`."""
    if not can_reverse_payment(by):
        raise PermissionDenied(MSG_REVERSE_NO_PERMISSION)
    method = _method(method)
    amount = _amount(amount)
    reason = _reason(reason)
    reference = _text(reference, REFERENCE_MAX)
    token = _text(client_token, TOKEN_MAX)
    with transaction.atomic():
        order = _locked_order(by, order_id)
        replay = _replay(order, token, OrderPaymentKind.REFUND, amount, method)
        if replay is not None:
            return PaymentRecord(replay, order, created=False)
        _check_pay_later(order)
        excess = excess_received(order)
        if excess <= 0:
            raise _field_error("amount", MSG_NO_EXCESS, NOTHING_DUE)
        if amount > excess:
            raise _field_error(
                "amount", MSG_ABOVE_EXCESS.format(excess=rupees(excess)), AMOUNT_ABOVE_DUE
            )
        when = _paid_at(paid_at, order, timezone.now())
        refund = _write(
            order,
            by,
            kind=OrderPaymentKind.REFUND,
            amount=amount,
            method=method,
            paid_at=when,
            reference=reference,
            note=reason,
            token=token,
        )
        _audit(by, "order.payment_refund", order, refund, ip)
    return PaymentRecord(refund, order, created=True)


def mark_paid_in_full(by, order_id: int, *, mode: str, ip: str | None = None) -> Order:
    """`orders.services.mark_staff_order_paid`: one payment (`mode` CASH or UPI) of the whole
    amount still due, any time (before or after delivery). Idempotent: an order that is no
    longer PAYMENT_PENDING / PARTIALLY_PAID (paid, or cancelled) is returned unchanged. A ₹0
    bill is marked paid without a payment row. Audit `order.mark_paid`."""
    from apps.orders.services import MSG_PAID_MODE

    if not can_record_payment(by):
        raise PermissionDenied(MSG_NO_PERMISSION)
    if mode not in StorePaymentMode.values:
        raise FormError({"mode": [MSG_PAID_MODE]})
    with transaction.atomic():
        order = _locked_order(by, order_id)
        _check_pay_later(order)
        if order.payment_status not in STAFF_DUE_STATUSES or order.status in NOT_BILLABLE:
            return order  # already paid (a repeat), or nothing is owed any more
        before = order.payment_status
        due = amount_due(order)
        now = timezone.now()
        payment = None
        if due > 0:
            payment = _write(
                order,
                by,
                kind=OrderPaymentKind.PAYMENT,
                amount=due,
                method=mode,
                paid_at=now,
            )
        else:
            changed = sync_payment_status(order, method=mode, when=now)
            order.save(update_fields=[*changed, "updated_at"])
        _audit(
            by,
            "order.mark_paid",
            order,
            payment,
            ip,
            store_payment_mode=mode,
            grand_total=money_str(order.grand_total),
            payment_status_change=[before, order.payment_status],
        )
    return order


def after_bill_change(order: Order) -> list:
    """T8a lowered the bill of a pay-later order (caller holds the lock and saves): the status
    follows (a partly paid order may now be fully paid). Returns the changed fields."""
    if not order.pay_later or order.amount_received <= 0:
        return []
    return sync_payment_status(order, when=timezone.now())


def complete_pay_later_at_handover(order: Order, by, mode: str) -> OrderPayment | None:
    """T15 with a payment mode on a pay-later order (paid at the handover after all): one
    payment of whatever is still due. The caller holds the order row lock."""
    due = amount_due(order)
    if due <= 0:
        return None
    return _write(
        order,
        by,
        kind=OrderPaymentKind.PAYMENT,
        amount=due,
        method=mode,
        paid_at=timezone.now(),
    )
