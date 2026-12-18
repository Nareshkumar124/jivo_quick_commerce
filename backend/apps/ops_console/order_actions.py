"""The **one** door from the panel to the backend services that change orders, refunds, store
switches and customers' COD setting (docs/admin-panel-architecture.md §5). Views and admin
actions call these functions and nothing else; this module calls the owning app's service by
name and never writes a model.

Services (Phase 4, final names; `tests/test_phase4_units.py` checks their signatures):

    orders.store_ops.accept_order(order_id, *, by, eta_at=None, no_rider=False) -> Order    T6
        eta_at (08 §8, 2026-12-07): a new promised delivery time set in the same step
        no_rider (08 §2.2, 2026-12-18): accept a COD app order as SELF (the store delivers)
    orders.store_ops.set_no_rider(order_id, *, by) -> Order                       08 §2.2
        an accepted app order (before pickup) becomes SELF; an assigned rider is freed
    orders.store_ops.set_eta(order_id, *, eta_at, by, reason="") -> Order         08 §8
        the promised delivery time, before rider pickup (same roles as accept)
    orders.services.promised_eta_at(start) -> datetime   (read: the default promise)
    orders.store_ops.start_packing(order_id, *, by) -> Order                               T7
    orders.store_ops.mark_item_unavailable(order_id, item_id, *, unavailable, by) -> Order T8a
        one call per line; `unavailable` is the line's new total (0..quantity)
    orders.store_ops.mark_packed(order_id, *, by) -> Order                                 T8
    orders.store_ops.cancel_by_staff(order_id, *, by, reason, note="") -> Order            T12
        reason: one of orders.choices.StaffCancelReason
    payments.order_refunds.retry_refund(refund_id, *, by) -> Refund        T-401c
    payments.order_refunds.manual_refund(order_id, amount, *, by, note="") -> Refund
        05 §2 Orders "refund (full/partial, within role limit)"; the service enforces the role,
        the Support limit (SUPPORT_REFUND_LIMIT), the refundable cap and ONLINE-only
    orders.store_ops.refundable_amount(order) -> Decimal   (read: shown on the refund form)
    stores.services.set_accepting_orders(store, accepting, *, actor) -> bool
    accounts.services.customers.set_cod_blocked(user_id, blocked, *, by) -> bool

Phase 5 (slice 5.3; 08 §5 step 7, §3, T14):

    delivery.services.dispatch.manual_assign(order_id, rider_id, *, by, ip=None) -> DeliveryTask
    delivery.services.dispatch.unassign(order_id, *, by, ip=None) -> DeliveryTask
    delivery.services.dispatch.retry_dispatch(order_id, *, by, ip=None) -> DeliveryTask
    orders.store_ops.receive_return(order_id, *, by, damaged=None, ip=None) -> Order       T14
        damaged: {order line id: damaged units}

Manual orders (08 §2.2 T2s / T15, feature "manual orders"):

    orders.services.staff_order_bill(user, store, lines, *, fulfilment) -> CartState  (read)
    orders.services.place_staff_order(by, store, *, customer_phone, customer_name, lines,
        fulfilment, payment_mode=None, address_id=None, new_address=None, rider_id=None,
        expected_grand_total=None, idempotency_key=None, ip=None) -> Placement(order, created)
    orders.services.complete_self_order(by, order_id, *, payment_mode=None, ip=None) -> Order
    orders.services.mark_staff_order_paid(by, order_id, *, mode, ip=None) -> Order  (pay later)

The services check the role, scope the order to the caller's stores, lock, transition and
audit. The panel still scopes first (another store's order is a 404 before any call). A service
not on this branch makes `available(action)` False (button hidden or disabled) and a crafted
POST gets `ActionUnavailable` (a `NotImplementedError`), never a half-done change.

Refusals come back as `ActionRefused(message, code)`, `code` one of:
- `forbidden`: Django `PermissionDenied` (role) -> 403
- `not_found`: "Order not found." / the line or refund is not there -> 404
- `invalid`: Django / DRF validation errors (bad input) -> 400
- `state`: `ApiError` (`INVALID_STATE_TRANSITION` and other API errors) -> 409
"""

import importlib
from collections.abc import Callable
from typing import Any

from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import APIException
from rest_framework.exceptions import NotFound as DrfNotFound

ACCEPT = "accept"
START_PACKING = "start_packing"
MARK_UNAVAILABLE = "mark_unavailable"
MARK_PACKED = "mark_packed"
CANCEL = "cancel"
RETRY_REFUND = "retry_refund"
MANUAL_REFUND = "manual_refund"
SET_ACCEPTING = "set_accepting"
SET_COD_BLOCKED = "set_cod_blocked"
MANUAL_ASSIGN = "manual_assign"
UNASSIGN = "unassign"
RETRY_DISPATCH = "retry_dispatch"
RECEIVE_RETURN = "receive_return"
STAFF_ORDER_BILL = "staff_order_bill"
PLACE_STAFF_ORDER = "place_staff_order"
COMPLETE_SELF_ORDER = "complete_self_order"
MARK_STAFF_ORDER_PAID = "mark_staff_order_paid"
SET_ETA = "set_eta"
SET_NO_RIDER = "set_no_rider"
RECORD_PAYMENT = "record_staff_payment"
REVERSE_PAYMENT = "reverse_staff_payment"
REFUND_PAYMENT = "refund_staff_payment"
CREATE_SAVED_CUSTOMER = "create_saved_customer"
UPDATE_SAVED_CUSTOMER = "update_saved_customer"

STORE_OPS = "apps.orders.store_ops"
DISPATCH_SERVICES = "apps.delivery.services.dispatch"
ORDER_SERVICES = "apps.orders.services"
STAFF_PAYMENTS = "apps.orders.staff_payments"
CUSTOMER_BOOK = "apps.orders.customer_book"
SERVICES: dict[str, tuple[str, str]] = {
    ACCEPT: (STORE_OPS, "accept_order"),
    START_PACKING: (STORE_OPS, "start_packing"),
    MARK_UNAVAILABLE: (STORE_OPS, "mark_item_unavailable"),
    MARK_PACKED: (STORE_OPS, "mark_packed"),
    CANCEL: (STORE_OPS, "cancel_by_staff"),
    RETRY_REFUND: ("apps.payments.order_refunds", "retry_refund"),
    MANUAL_REFUND: ("apps.payments.order_refunds", "manual_refund"),
    SET_ACCEPTING: ("apps.stores.services", "set_accepting_orders"),
    SET_COD_BLOCKED: ("apps.accounts.services.customers", "set_cod_blocked"),
    MANUAL_ASSIGN: (DISPATCH_SERVICES, "manual_assign"),
    UNASSIGN: (DISPATCH_SERVICES, "unassign"),
    RETRY_DISPATCH: (DISPATCH_SERVICES, "retry_dispatch"),
    RECEIVE_RETURN: (STORE_OPS, "receive_return"),
    STAFF_ORDER_BILL: (ORDER_SERVICES, "staff_order_bill"),
    PLACE_STAFF_ORDER: (ORDER_SERVICES, "place_staff_order"),
    COMPLETE_SELF_ORDER: (ORDER_SERVICES, "complete_self_order"),
    MARK_STAFF_ORDER_PAID: (ORDER_SERVICES, "mark_staff_order_paid"),
    SET_ETA: (STORE_OPS, "set_eta"),
    SET_NO_RIDER: (STORE_OPS, "set_no_rider"),
    # Customer ledger (08 §2.2, DL-88)
    RECORD_PAYMENT: (STAFF_PAYMENTS, "record_staff_payment"),
    REVERSE_PAYMENT: (STAFF_PAYMENTS, "reverse_staff_payment"),
    REFUND_PAYMENT: (STAFF_PAYMENTS, "refund_staff_payment"),
    CREATE_SAVED_CUSTOMER: (CUSTOMER_BOOK, "create_saved_customer"),
    UPDATE_SAVED_CUSTOMER: (CUSTOMER_BOOK, "update_saved_customer"),
}

# Staff cancellation reasons (T12 "reason required"): an enum the backend owns.
CANCEL_REASONS = ("apps.orders.choices", "StaffCancelReason")

MSG_UNAVAILABLE = "This action is not available yet."
# Service messages that mean "not in your scope" (store_ops, order_refunds).
NOT_FOUND_MESSAGES = frozenset(
    {
        "Order not found.",
        "This item is not part of the order.",
        "Refund not found.",
        "Payment not found.",
        "Saved customer not found.",
    }
)

FORBIDDEN = "forbidden"
NOT_FOUND = "not_found"
INVALID = "invalid"
STATE = "state"
HTTP_STATUS = {FORBIDDEN: 403, NOT_FOUND: 404, INVALID: 400, STATE: 409}


class ActionUnavailable(NotImplementedError):
    """The backend service for this action is not on this branch yet."""


class ActionRefused(Exception):
    """The service refused. `message` is for staff; `code` picks the HTTP status; `fields`
    (Django validation errors with a dict only) maps form fields to their messages."""

    def __init__(self, message: str, code: str = STATE, fields: dict | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.fields = fields or {}

    @property
    def status(self) -> int:
        return HTTP_STATUS.get(self.code, 409)


def _lookup(module: str, name: str) -> Any:
    try:
        return getattr(importlib.import_module(module), name, None)
    except ModuleNotFoundError:
        return None


def _service(action: str) -> Callable:
    function = _lookup(*SERVICES[action])
    if function is None or not callable(function):
        module, name = SERVICES[action]
        raise ActionUnavailable(f"{module}.{name} does not exist yet.")
    return function


def cancel_reasons() -> list[tuple[str, str]] | None:
    enum = _lookup(*CANCEL_REASONS)
    return list(enum.choices) if enum is not None else None


def available(action: str) -> bool:
    if _lookup(*SERVICES[action]) is None:
        return False
    if action == CANCEL:
        return cancel_reasons() is not None
    return True


def availability() -> dict[str, bool]:
    """For templates: `actions.accept`, `actions.cancel`, ..."""
    return {action: available(action) for action in SERVICES}


def _detail_text(detail) -> str:
    if isinstance(detail, dict):
        parts = []
        for value in detail.values():
            parts.extend(value if isinstance(value, list) else [value])
        return " ".join(str(part) for part in parts)
    if isinstance(detail, list):
        return " ".join(str(part) for part in detail)
    return str(detail)


def refusal(error: Exception) -> ActionRefused:
    """A service exception as an `ActionRefused`."""
    if isinstance(error, PermissionDenied):
        return ActionRefused(str(error) or "You do not have permission to do this.", FORBIDDEN)
    if isinstance(error, DjangoValidationError):
        message = " ".join(error.messages)
        fields = error.message_dict if hasattr(error, "error_dict") else None
        code = NOT_FOUND if message in NOT_FOUND_MESSAGES else INVALID
        return ActionRefused(message, code, fields)
    if isinstance(error, DrfNotFound):
        return ActionRefused(_detail_text(error.detail), NOT_FOUND)
    # ApiError (has .message) and other DRF errors.
    message = getattr(error, "message", None) or _detail_text(error.detail)
    code = INVALID if getattr(error, "status_code", 409) == 400 else STATE
    return ActionRefused(str(message), code)


def _call(action: str, *args, **kwargs):
    function = _service(action)
    try:
        return function(*args, **kwargs)
    except (APIException, DjangoValidationError, PermissionDenied) as error:
        raise refusal(error) from error


# --------------------------------------------------------------------------- orders


def accept(order, *, actor, eta_at=None, no_rider: bool = False):
    """T6. `eta_at` (aware datetime, optional): a new promised delivery time set in the same
    step; left out when staff kept the time shown. `no_rider` (08 §2.2): the store delivers
    the order itself (COD app orders, `orders.create_staff_order`; the service checks both)."""
    kwargs = {"by": actor}
    if eta_at is not None:
        kwargs["eta_at"] = eta_at
    if no_rider:
        kwargs["no_rider"] = True
    return _call(ACCEPT, order.pk, **kwargs)


def set_no_rider(order, *, actor):
    """08 §2.2: an accepted app order, before rider pickup, goes without a rider (SELF)."""
    return _call(SET_NO_RIDER, order.pk, by=actor)


# 08 §2.2 "no rider" on an app order: before pickup (PLACED for accept, then these).
NO_RIDER_STATES = frozenset({"PLACED", "ACCEPTED", "PACKING", "PACKED"})


def no_rider_possible(order) -> bool:
    """The order could go without a rider (display rule; the service re-checks everything):
    a rider order paid by cash on delivery, still at the store."""
    return (
        order.fulfilment == "RIDER"
        and order.payment_method == "COD"
        and order.status in NO_RIDER_STATES
    )


def can_choose_no_rider(user, order) -> bool:
    """Show the "No rider" choice to `user` for `order`: the order allows it, the user may make
    staff orders (`orders.create_staff_order`, capability NEW_ORDER) and the service exists."""
    from apps.ops_console import capabilities

    return (
        no_rider_possible(order)
        and capabilities.allowed(user, capabilities.NEW_ORDER)
        and available(SET_NO_RIDER if order.status != "PLACED" else ACCEPT)
    )


def set_eta(order, eta_at, *, actor, reason: str = ""):
    """08 §8: change the promised delivery time (before rider pickup)."""
    return _call(SET_ETA, order.pk, eta_at=eta_at, by=actor, reason=reason)


DEFAULT_ETA = (ORDER_SERVICES, "promised_eta_at")


def default_eta_at(now=None):
    """The default promise from `now` (placement + the configured window, 24 h by default),
    from the backend; None while the service is not on this branch."""
    from django.utils import timezone

    function = _lookup(*DEFAULT_ETA)
    if function is None:
        return None
    return function(now or timezone.now())


def start_packing(order, *, actor):
    return _call(START_PACKING, order.pk, by=actor)


def mark_unavailable(order, item_id: int, unavailable: int, *, actor):
    return _call(MARK_UNAVAILABLE, order.pk, item_id, unavailable=unavailable, by=actor)


def mark_packed(order, *, actor):
    return _call(MARK_PACKED, order.pk, by=actor)


def cancel(order, *, actor, reason: str, note: str = ""):
    if cancel_reasons() is None:
        raise ActionUnavailable("orders.choices.StaffCancelReason does not exist yet.")
    return _call(CANCEL, order.pk, by=actor, reason=reason, note=note)


# --------------------------------------------------------------------------- refunds, stores


def retry_refund(refund, *, actor):
    return _call(RETRY_REFUND, refund.pk, by=actor)


def manual_refund(order, amount, *, actor, note: str = ""):
    return _call(MANUAL_REFUND, order.pk, amount, by=actor, note=note)


REFUNDABLE = (STORE_OPS, "refundable_amount")


def refundable(order):
    """What can still be refunded on the order, as the server computes it (display only)."""
    function = _lookup(*REFUNDABLE)
    if function is None:
        raise ActionUnavailable("orders.store_ops.refundable_amount does not exist yet.")
    return function(order)


def set_accepting(store, accepting: bool, *, actor) -> bool:
    return _call(SET_ACCEPTING, store, accepting, actor=actor)


def set_cod_blocked(user_id: int, blocked: bool, *, actor) -> bool:
    return _call(SET_COD_BLOCKED, user_id, blocked, by=actor)


# --------------------------------------------------------------------------- dispatch, returns


def manual_assign(order_id: int, rider_id: int, *, actor, ip: str | None = None):
    return _call(MANUAL_ASSIGN, order_id, rider_id, by=actor, ip=ip)


def unassign(order_id: int, *, actor, ip: str | None = None):
    return _call(UNASSIGN, order_id, by=actor, ip=ip)


def retry_dispatch(order_id: int, *, actor, ip: str | None = None):
    return _call(RETRY_DISPATCH, order_id, by=actor, ip=ip)


def receive_return(order, damaged: dict[int, int], *, actor, ip: str | None = None):
    return _call(RECEIVE_RETURN, order.pk, by=actor, damaged=damaged, ip=ip)


# --------------------------------------------------------------------------- manual orders


def staff_order_bill(
    store_id: int, lines: list[dict], *, actor, fulfilment: str, remove_offer: bool = False
):
    """The live bill of the "New order" form (nothing saved): the service's `CartState`.
    `remove_offer` (08 §2.2): no free cartons; the service checks the permission."""
    return _call(
        STAFF_ORDER_BILL, actor, store_id, lines, fulfilment=fulfilment, remove_offer=remove_offer
    )


def place_staff_order(store_id: int, *, actor, ip: str | None = None, **kwargs):
    """T2s. `kwargs` are the service's keyword arguments (customer, lines, fulfilment, ...)."""
    return _call(PLACE_STAFF_ORDER, actor, store_id, ip=ip, **kwargs)


def complete_self_order(order, *, actor, payment_mode: str = "", ip: str | None = None):
    """T15: a PACKED no-rider order handed over and paid at the store."""
    return _call(COMPLETE_SELF_ORDER, actor, order.pk, payment_mode=payment_mode or None, ip=ip)


def mark_staff_order_paid(order, *, actor, mode: str, ip: str | None = None):
    """08 §2.2 pay later: an order with money due (PAYMENT_PENDING or PARTIALLY_PAID) paid in
    full (CASH or UPI), any time (DL-88)."""
    return _call(MARK_STAFF_ORDER_PAID, actor, order.pk, mode=mode, ip=ip)


# --------------------------------------------------------------------------- customer ledger
# 08 §2.2 (owner decisions 2026-12-11, DL-88):
#   orders.staff_payments.record_staff_payment(by, order_id, *, amount, method, reference="",
#       note="", paid_at=None, client_token="", ip=None) -> PaymentRecord
#   orders.staff_payments.reverse_staff_payment(by, payment_id, *, reason, ip=None)
#   orders.staff_payments.refund_staff_payment(by, order_id, *, amount, method, reason,
#       reference="", paid_at=None, client_token="", ip=None)
#   orders.customer_book.create_saved_customer(by, store, *, phone, name, ...) / update_...


def record_payment(order, *, actor, ip: str | None = None, **kwargs):
    return _call(RECORD_PAYMENT, actor, order.pk, ip=ip, **kwargs)


def reverse_payment(payment_id: int, *, actor, reason: str, ip: str | None = None):
    return _call(REVERSE_PAYMENT, actor, payment_id, reason=reason, ip=ip)


def refund_payment(order, *, actor, ip: str | None = None, **kwargs):
    return _call(REFUND_PAYMENT, actor, order.pk, ip=ip, **kwargs)


def create_saved_customer(store_id: int, *, actor, ip: str | None = None, **kwargs):
    return _call(CREATE_SAVED_CUSTOMER, actor, store_id, ip=ip, **kwargs)


def update_saved_customer(customer_id: int, *, actor, ip: str | None = None, **changes):
    return _call(UPDATE_SAVED_CUSTOMER, actor, customer_id, ip=ip, **changes)
