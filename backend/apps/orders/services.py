"""Orders: placement (08 T1/T2), the state machine door `transition()`, payment capture (T3, T3a),
cancellation of an unpaid order (T5), payment-window expiry (T4) and payment retry.

**Lock order** (code review F2, one order for every path, so nothing deadlocks):
1. the `Order` row, 2. the customer's `Cart` row, 3. the `Coupon` row,
4. `StoreInventory` rows in variant-id order.
A path takes the locks it needs in this order and never goes back up:
- placement: cart, coupon, stock (then commit); the gateway call holds no lock (T-814, M6);
  then the order again, to attach the payment attempt;
- capture (T3): order, then cart (to remove the ordered lines);
- cancel (T5) and expiry (T4): order, then stock.

Side effects (notifications from Phase 4/6, refunds) run after commit (`events.emit`,
`payments.refunds.request_refund`).
"""

import hashlib
import json
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.gis.geos import Point
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as FormError
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.accounts.serializers import AddressSerializer
from apps.accounts.services import contact
from apps.cart import services as cart_services
from apps.cart.choices import PaymentUnavailableReason
from apps.cart.models import Cart, CartItem, empty_instructions
from apps.catalog.costs import snapshot_unit_costs
from apps.cms.models import AppConfig
from apps.core.errors import ErrorCode
from apps.core.exceptions import CACHE_ERRORS, ApiError
from apps.core.idempotency import IDEMPOTENCY_HEADER, KEY_REUSED
from apps.core.money import money_str, rupees
from apps.inventory import services as inventory
from apps.orders import events
from apps.orders.choices import (
    ActorType,
    CancelReason,
    FreeSource,
    Fulfilment,
    OrderStatus,
    PaymentMethod,
    PaymentStatus,
    StaffPaymentOption,
    StorePaymentMode,
)
from apps.orders.models import Order, OrderItem, OrderStatusHistory
from apps.orders.serializers import ORDER_ADDRESS_FIELDS
from apps.payments import fees
from apps.payments.gateways import PaymentGatewayError, get_gateway, to_paise
from apps.payments.models import Payment, PaymentAttemptStatus
from apps.payments.refunds import (
    AMOUNT_MISMATCH,
    DUPLICATE_CAPTURE,
    LATE_CAPTURE,
    request_refund,
)
from apps.payments.switch import ensure_online_payments_enabled
from apps.promotions import services as promotions
from apps.stores.services import (
    StoreArea,
    status_message,
    store_status,
)

logger = logging.getLogger(__name__)

MSG_NOT_FOUND = "Order not found."
MSG_EMPTY_CART = "Your cart is empty."
MSG_PENDING = "You have an order awaiting payment. Complete or cancel it first."
MSG_GATEWAY_DOWN = (
    "Online payment is temporarily unavailable. Try again, or choose cash on delivery."
)
MSG_NOT_CANCELLABLE = "This order can no longer be cancelled. Contact support for help."
MSG_WINDOW_ENDED = "The payment window has ended. Place the order again."
MSG_ALREADY_PAID = "This order is already paid."
MSG_NOT_AWAITING = "This order is no longer awaiting payment."

# --------------------------------------------------------------------------- the state machine

# 08 §2, the transitions built so far. Creation (T1 -> PAYMENT_PENDING, T2 -> PLACED) is
# `place_order()`. Phase 4: T6-T8 and the cancellations T11/T12 (`apps.orders.store_ops` for
# the store's moves; T8a changes items, not the status). Phase 5 adds T9/T10/T13/T14. Each
# caller runs its own guards and side effects; anything not listed is refused.
ALLOWED_TRANSITIONS: dict[tuple[str, str], str] = {
    (OrderStatus.PAYMENT_PENDING, OrderStatus.PLACED): "T3",
    (OrderStatus.PAYMENT_PENDING, OrderStatus.PAYMENT_FAILED): "T4",
    (OrderStatus.PAYMENT_PENDING, OrderStatus.CANCELLED): "T5",
    (OrderStatus.PLACED, OrderStatus.ACCEPTED): "T6",
    (OrderStatus.ACCEPTED, OrderStatus.PACKING): "T7",
    (OrderStatus.PACKING, OrderStatus.PACKED): "T8",
    (OrderStatus.PLACED, OrderStatus.CANCELLED): "T11/T12",
    (OrderStatus.ACCEPTED, OrderStatus.CANCELLED): "T11/T12",
    (OrderStatus.PACKING, OrderStatus.CANCELLED): "T12",
    (OrderStatus.PACKED, OrderStatus.CANCELLED): "T12",
    # Phase 5 (apps.delivery.services.tasks; T14 in apps.orders.store_ops.receive_return)
    (OrderStatus.PACKED, OrderStatus.OUT_FOR_DELIVERY): "T9",
    (OrderStatus.OUT_FOR_DELIVERY, OrderStatus.DELIVERED): "T10",
    (OrderStatus.OUT_FOR_DELIVERY, OrderStatus.DELIVERY_FAILED): "T13",
    (OrderStatus.DELIVERY_FAILED, OrderStatus.RETURNED): "T14",
    # Manual orders (08 §2.2; `complete_self_order`). Creation by staff (T2s) is
    # `place_staff_order()`, like T1/T2.
    (OrderStatus.PACKED, OrderStatus.DELIVERED): "T15",
}
# 08 §2.2: moves allowed only for one fulfilment. A no-rider order is never picked up by a rider
# (T9) and a rider order is never completed at the store (T15).
FULFILMENT_ONLY: dict[tuple[str, str], str] = {
    (OrderStatus.PACKED, OrderStatus.OUT_FOR_DELIVERY): Fulfilment.RIDER,
    (OrderStatus.PACKED, OrderStatus.DELIVERED): Fulfilment.SELF,
}
TIMESTAMP_FIELDS = {
    OrderStatus.PLACED: "placed_at",
    OrderStatus.ACCEPTED: "accepted_at",
    OrderStatus.PACKING: "packing_started_at",
    OrderStatus.PACKED: "packed_at",
    OrderStatus.OUT_FOR_DELIVERY: "picked_up_at",
    OrderStatus.DELIVERED: "delivered_at",
    OrderStatus.CANCELLED: "cancelled_at",
    OrderStatus.PAYMENT_FAILED: "payment_failed_at",
    OrderStatus.DELIVERY_FAILED: "delivery_failed_at",
    OrderStatus.RETURNED: "returned_at",
}


def transition(
    order: Order,
    to_status: str,
    *,
    actor=None,
    actor_type: str,
    note: str = "",
    now: datetime | None = None,
    **changes,
) -> Order:
    """The only way an order's status changes (08 §2). Validates the move, sets the state's
    timestamp and any `changes` (e.g. `payment_status`), and writes one append-only
    `OrderStatusHistory` row. Anything not in `ALLOWED_TRANSITIONS`: 409
    `INVALID_STATE_TRANSITION`. The caller holds the order row lock (`select_for_update`) in its
    transaction and runs the move's side effects."""
    if not connection.in_atomic_block:
        raise RuntimeError("transition() runs inside the caller's transaction (order row locked).")
    from_status = order.status
    move = (from_status, to_status)
    if move not in ALLOWED_TRANSITIONS:
        raise ApiError(ErrorCode.INVALID_STATE_TRANSITION, details={"status": from_status})
    only = FULFILMENT_ONLY.get(move)
    if only is not None and order.fulfilment != only:
        raise ApiError(
            ErrorCode.INVALID_STATE_TRANSITION,
            details={"status": from_status, "fulfilment": order.fulfilment},
        )
    now = now or timezone.now()
    order.status = to_status
    stamp = TIMESTAMP_FIELDS[to_status]
    setattr(order, stamp, now)
    for field, value in changes.items():
        setattr(order, field, value)
    order.save(update_fields=["status", stamp, *changes, "updated_at"])
    OrderStatusHistory.objects.create(
        order=order,
        from_status=from_status,
        to_status=to_status,
        actor=actor,
        actor_type=actor_type,
        note=note,
    )
    return order


# --------------------------------------------------------------------------- placement (T1/T2)


@dataclass(frozen=True, slots=True)
class Placement:
    order: Order
    created: bool  # False: a replay of the same Idempotency-Key (200 instead of 201)


def request_fingerprint(store_id: int, address_id: int, payment_method: str, total) -> str:
    """What makes two placement requests "the same" for the Idempotency-Key."""
    data = {
        "store_id": store_id,
        "address_id": address_id,
        "payment_method": payment_method,
        "expected_grand_total": money_str(total),
    }
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def _replay(user, key: str, fingerprint: str) -> Order | None:
    """The order placed earlier with this key; the same key with another body: 400 (DL-44)."""
    order = Order.objects.filter(user=user, idempotency_key=key).first()
    if order is not None and order.request_fingerprint != fingerprint:
        raise ValidationError({IDEMPOTENCY_HEADER: [KEY_REUSED]})
    return order


def place_order(
    user,
    store: StoreArea,
    *,
    address_id: int,
    payment_method: str,
    expected_grand_total: Decimal,
    idempotency_key: str,
    client_app_version: str = "",
    client_platform: str = "",
) -> Placement:
    """08 T1 (ONLINE -> PAYMENT_PENDING) / T2 (COD -> PLACED) from the customer's cart.

    Only a successful placement is remembered under its Idempotency-Key: a repeat returns that
    order. Two concurrent requests with one key race on the unique (user, key) constraint and
    the loser returns the winner's order.

    T-814 (M6): an ONLINE order is created, its stock reserved and its coupon held in one
    transaction that commits **before** the gateway is called, so a slow gateway holds no cart,
    coupon or stock lock. The payment attempt is attached afterwards under the order lock
    (`_start_payment`). If the gateway call fails, the order is ended (T4: reservation and
    coupon hold released) and its Idempotency-Key is freed, so the app's retry starts afresh.
    An order left without an attempt (a crash in between) is completed by a replay of its key
    or failed by `expire_unpaid_orders` when its payment window ends, never left reserved.

    DL-85: with `ONLINE_PAYMENTS_ENABLED` off an ONLINE order is refused (503
    `SERVICE_UNAVAILABLE`, reason `ONLINE_PAYMENTS_DISABLED`) before anything is created.

    2026-11-28: the rider and the store need a number to call. A customer without a login phone
    (an email sign-up) may order when the delivery address has a valid `receiver_phone`; with
    neither the order is refused with 422 `PHONE_REQUIRED` (`details.address_id`), checked in
    `_place` under the cart lock right after the address is resolved. A replay of an already
    placed order is never refused by it."""
    if payment_method == PaymentMethod.ONLINE:
        ensure_online_payments_enabled()
    fingerprint = request_fingerprint(store.pk, address_id, payment_method, expected_grand_total)
    order = _replay(user, idempotency_key, fingerprint)
    if order is not None:
        return Placement(_start_payment(order), created=False)
    try:
        with transaction.atomic():
            order, created = _place(
                user,
                store,
                address_id=address_id,
                payment_method=payment_method,
                expected_grand_total=expected_grand_total,
                key=idempotency_key,
                fingerprint=fingerprint,
                client=(client_app_version or "", client_platform or ""),
            )
    except IntegrityError:
        order = _replay(user, idempotency_key, fingerprint)
        if order is None:
            raise
        created = False
    return Placement(_start_payment(order, end_on_failure=created), created=created)


def _awaits_first_attempt(order: Order) -> bool:
    return (
        order.payment_method == PaymentMethod.ONLINE
        and order.status == OrderStatus.PAYMENT_PENDING
        and not order.payments.exists()
    )


def _start_payment(order: Order, *, end_on_failure: bool = False) -> Order:
    """T-814 (M6): the gateway order of an ONLINE order placed without one yet, created outside
    any row lock and attached under the order lock (a capture, cancel, expiry or concurrent
    replay in between wins; its extra gateway order is never paid and simply lapses). No-op
    for COD and for orders that already have an attempt. On a gateway failure: 503
    `SERVICE_UNAVAILABLE`; with `end_on_failure` (the request that created the order) the
    order is ended first (`_end_unstarted`)."""
    if not _awaits_first_attempt(order):
        return order
    if order.payment_expires_at is None or order.payment_expires_at <= timezone.now():
        # A stale replay after the payment window: no gateway call; the order is left as it is
        # for `expire_unpaid_orders` to fail (T4) and the response shows no payment to open.
        return order
    try:
        gateway = get_gateway()
        gateway_order = gateway.create_order(
            amount_paise=to_paise(order.grand_total),
            receipt=order.order_number,
            notes={"order_number": order.order_number},
        )
    except PaymentGatewayError as exc:
        logger.warning("Gateway order for %s failed: %s", order.order_number, exc)
        if end_on_failure and not _end_unstarted(order.pk):
            # a concurrent replay attached an attempt; re-read within the owner's orders
            return own_orders(order.user_id).get(pk=order.pk)
        raise ApiError(ErrorCode.SERVICE_UNAVAILABLE, MSG_GATEWAY_DOWN) from exc
    with transaction.atomic():
        order = _locked_order(order.pk)
        if not _awaits_first_attempt(order):
            return order
        Payment.objects.create(
            order=order,
            gateway=gateway.code,
            gateway_order_id=gateway_order.id,
            amount=order.grand_total,
            status=PaymentAttemptStatus.CREATED,
        )
        events.emit(events.PAYMENT_PENDING, order.pk)
    return order


def _end_unstarted(order_id: int) -> bool:
    """The gateway could not start the payment of a new ONLINE order: T4 by the system, which
    releases its reservation and coupon hold, and its Idempotency-Key is freed (renamed to a
    value no client key can take) so the app's retry with the same key places afresh. False
    when the order got an attempt (or moved on) meanwhile and is left as it is."""
    with transaction.atomic():
        order = _locked_order(order_id)
        if not _awaits_first_attempt(order):
            return False
        _end_unpaid(
            order,
            OrderStatus.PAYMENT_FAILED,
            actor=None,
            actor_type=ActorType.SYSTEM,
            note="T4: the payment could not be started (gateway unavailable)",
            idempotency_key=f"gateway-down:{order.pk}",
        )
    return True


def _next_order_id() -> int:
    """The order's primary key, allocated first so the order number can be built from it
    (`JV-YYMMDD-NNNNNN`, the IST date and the id): unique, no extra sequence or table."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT nextval(pg_get_serial_sequence('orders_order', 'id'))")
        return cursor.fetchone()[0]


def order_number(order_id: int, now: datetime) -> str:
    local = now.astimezone(ZoneInfo(settings.STORE_TIME_ZONE))
    return f"JV-{local:%y%m%d}-{order_id:06d}"


def default_eta_at(now: datetime | None = None) -> datetime:
    """08 §8 at placement (T2, T2s, T3): the promise is `now` + the configured delivery window
    (`AppConfig.delivery_promise_minutes`, default 24 hours). Store staff may change it before
    pickup (`set_eta`). The live ETA (`apps.delivery.services.eta`) is separate and unchanged.
    Also what the ops accept dialog pre-fills."""
    from apps.cms.services import delivery_promise_minutes

    return (now or timezone.now()) + timedelta(minutes=delivery_promise_minutes())


# Earlier name of `default_eta_at` (the panel's first draft used it); same function.
promised_eta_at = default_eta_at


def set_eta(order, eta_at: datetime, *, by_user, reason: str = "") -> Order:
    """08 §8: staff change an order's promised delivery time (`order`: an `Order` or its id).
    The rules, scope and errors are `apps.orders.store_ops.set_eta` (this is the same service
    under the name the panel uses): `PermissionDenied` (role), `ValidationError` ("Order not
    found." outside the caller's stores; `{"eta_at": ...}` past / > 7 days / naive;
    `{"reason": ...}`), `ApiError` `INVALID_STATE_TRANSITION` (not PLACED..PACKED)."""
    from apps.orders import store_ops

    order_id = getattr(order, "pk", order)
    return store_ops.set_eta(order_id, eta_at=eta_at, by=by_user, reason=reason)


def _check_cart(state, *, user, payment_method: str, expected: Decimal) -> None:
    """The 08 T1/T2 guards on the priced cart (the cart's checkout blockers, as errors)."""
    _check_lines(state)
    if state.coupon_check is not None and not state.coupon_check.ok:
        raise state.coupon_check.as_error()
    cart_services.ensure_expected_total(state.bill, expected)
    if payment_method == PaymentMethod.COD:
        _check_cod(state, user)


def _check_cod(state, user) -> None:
    """08 T2: COD enabled for the store, within `cod_max_order_value`, customer not blocked."""
    rules = state.rules
    cod = cart_services.cod_unavailable(rules, user, state.bill.grand_total)
    if cod is not None:
        details = {"reason": str(cod[0])}
        if cod[0] == PaymentUnavailableReason.ABOVE_LIMIT:
            details["cod_max_order_value"] = money_str(rules.cod_max_order_value)
        raise ApiError(ErrorCode.COD_NOT_AVAILABLE, cod[1], details=details)


def _check_lines(state) -> None:
    """The line guards of T1/T2 (and T2s): not empty, stock, minimum per line, minimum order
    value, minimum units."""
    if not state.lines:
        raise ValidationError({"non_field_errors": [MSG_EMPTY_CART]})
    short = [
        {
            "variant_id": line.variant.pk,
            "requested_quantity": line.item.quantity,
            "orderable_quantity": line.summary["orderable_quantity"],
        }
        for line in state.lines
        if line.has_stock_issue
    ]
    if short:
        raise ApiError(ErrorCode.STOCK_UNAVAILABLE, details={"items": short})
    below = next((line for line in state.lines if line.below_minimum), None)
    if below is not None:  # e.g. the minimum was raised after the line was added
        raise cart_services.min_qty_error(
            below.variant.pk,
            below.variant.min_qty_per_order,
            f"{below.variant.product.name} {below.variant.name}",
        )
    rules, total = state.rules, state.bill.item_total
    if total < rules.min_order_value:
        missing = rules.min_order_value - total
        raise ApiError(
            ErrorCode.MIN_ORDER_NOT_MET,
            f"Add items worth {rupees(missing)} more to place your order "
            f"(minimum {rupees(rules.min_order_value)}).",
            details={
                "min_order_value": money_str(rules.min_order_value),
                "item_total": money_str(total),
                "amount_to_min_order": money_str(missing),
            },
        )
    units_missing = state.units_to_min_order
    if units_missing is not None:
        raise ApiError(
            ErrorCode.MIN_UNITS_NOT_MET,
            cart_services.min_units_message(rules, units_missing),
            details={
                "min_order_units": rules.min_order_units,
                "order_units": state.order_units,
                "units_to_min_order": units_missing,
                "order_unit_label": rules.order_unit_label,
            },
        )


def address_snapshot(address) -> dict:
    data = AddressSerializer(address).data
    return {field: data[field] for field in ORDER_ADDRESS_FIELDS}


def _place(
    user,
    store: StoreArea,
    *,
    address_id: int,
    payment_method: str,
    expected_grand_total: Decimal,
    key: str,
    fingerprint: str,
    client: tuple[str, str],
) -> tuple[Order, bool]:
    # Lock 1: the customer's cart row. Serialises this customer's placements, so the replay and
    # pending-order checks below cannot race another request of theirs.
    cart = (
        Cart.objects.select_for_update(of=("self",))
        .select_related("coupon", "address")
        .filter(user=user)
    )
    cart = cart.first()
    if cart is None:
        raise ValidationError({"non_field_errors": [MSG_EMPTY_CART]})
    replay = _replay(user, key, fingerprint)
    if replay is not None:
        return replay, False
    pending = (
        Order.objects.filter(user=user, status=OrderStatus.PAYMENT_PENDING)
        .values_list("pk", flat=True)
        .first()
    )
    if pending is not None:
        raise ApiError(
            ErrorCode.INVALID_STATE_TRANSITION, MSG_PENDING, details={"pending_order_id": pending}
        )
    address = cart_services.resolve_address(user, address_id)
    if not contact.has_delivery_contact(user, address):
        raise ApiError(ErrorCode.PHONE_REQUIRED, details={"address_id": address.pk})
    if not cart_services.serves(store, address):
        raise ApiError(
            ErrorCode.NOT_SERVICEABLE,
            cart_services.not_served_message(store, address, cart_services.MSG_ADDRESS_NOT_SERVED),
            details={"address_id": address.pk},
        )
    now = timezone.now()
    status = store_status(store, now)
    if not status.is_open:
        raise ApiError(
            ErrorCode.STORE_CLOSED,
            status_message(status, now),
            details={"store_id": store.pk, "opens_at": status.opens_at},
        )
    if cart.store_id != store.pk:
        cart.store_id = store.pk
        cart.save(update_fields=["store", "updated_at"])
    state = cart_services.evaluate(cart, store, user, now=now)
    _check_cart(state, user=user, payment_method=payment_method, expected=expected_grand_total)

    bill, online = state.bill, payment_method == PaymentMethod.ONLINE
    order_id = _next_order_id()
    number = order_number(order_id, now)
    expires_at = now + timedelta(minutes=AppConfig.load().payment_window_minutes)
    coupon = state.coupon_check.coupon if state.coupon_check is not None else None
    lat, lng = float(address.lat), float(address.lng)
    order = Order.objects.create(
        id=order_id,
        order_number=number,
        user=user,
        store_id=store.pk,
        address_snapshot=address_snapshot(address),
        delivery_location=Point(lng, lat, srid=4326),
        status=OrderStatus.PAYMENT_PENDING if online else OrderStatus.PLACED,
        payment_method=payment_method,
        payment_status=PaymentStatus.PENDING if online else PaymentStatus.COD_PENDING,
        mrp_total=bill.mrp_total,
        item_total=bill.item_total,
        product_discount=bill.product_discount,
        coupon_discount=bill.coupon_discount,
        delivery_fee=bill.delivery_fee,
        small_cart_fee=bill.small_cart_fee,
        handling_fee=bill.handling_fee,
        tip=bill.tip,
        grand_total=bill.grand_total,
        coupon=coupon,
        coupon_code=coupon.code if coupon else "",
        instructions=cart.instructions or {},
        payment_expires_at=expires_at if online else None,
        placed_at=None if online else now,
        eta_at=None if online else default_eta_at(now),
        idempotency_key=key,
        request_fingerprint=fingerprint,
        client_app_version=client[0][:32],
        client_platform=client[1][:16],
    )
    OrderStatusHistory.objects.create(
        order=order,
        from_status="",
        to_status=order.status,
        actor=user,
        actor_type=ActorType.CUSTOMER,
        note="T1: awaiting online payment" if online else "T2: cash on delivery",
    )
    if coupon is not None:  # Lock 2: the coupon row (re-checks its limits; a reward used once)
        use = promotions.hold_coupon if online else promotions.apply_coupon_now
        use(order, coupon, bill.coupon_discount)
    # Lock 3: stock rows, variant-id order. The free cartons are re-checked on the locked stock
    # (ADR 0002: a free carton never blocks an order).
    free_lines = _free_lines_on_locked_stock(order, store.pk, state)
    _create_items(order, state.lines, free_lines, now)
    inventory.reserve(  # paid + free units together, one reservation per variant
        order,
        store.pk,
        reservation_lines(state.lines, free_lines),
        expires_at=expires_at if online else None,
    )
    if not online:  # ONLINE: the payment attempt and its event follow commit (_start_payment)
        _clear_ordered_lines(cart, order)
        events.emit(events.PLACED, order.pk)
    return order, True


def _create_items(
    order: Order, paid_lines, free_lines, now, price_overrides=None
) -> list[OrderItem]:
    """The order lines (price snapshots), each with its cost snapshot (ADR 0005, 08 §10: the
    variant's cost at placement, paid lines and free cartons alike; None = cost missing).
    `price_overrides` (staff orders, 08 §2.2): custom unit prices, applied by the same
    `cart.services.apply_price_overrides()` as the bill."""
    items = [
        *_order_items(order, paid_lines, price_overrides),
        *_free_order_items(order, free_lines),
    ]
    snapshot_unit_costs(items, now)
    return OrderItem.objects.bulk_create(items)


def _free_lines_on_locked_stock(order: Order, store_id: int, state) -> list:
    """ADR 0002 §3/§6 at placement (code review): the cart's free cartons were chosen on the
    stock read before the locks; a carton may have run out since. Under the stock row locks:
    - the paid units must still fit, else 409 `STOCK_UNAVAILABLE` (paid units only, nothing
      reserved; the transaction rolls back);
    - a REWARD line (all its cartons, ADR 0003) that no longer fits is dropped and the reward
      is **not** used: its redemption is removed and the order keeps no coupon, so it stays
      AVAILABLE;
    - the volume-offer cartons are chosen again on the locked stock: the store's fixed free
      size (ADR 0003; no fallback), else the cheapest size, then the stock fallback (ADR
      0002); when no size fits, the order has no volume-offer carton.
    Never more free cartons than the cart showed. Returns the free lines to store."""
    paid_ids = [line.variant.pk for line in state.lines]
    free_ids = [free.variant.pk for free in state.free_lines]
    available = inventory.lock_available(store_id, [*paid_ids, *free_ids])
    short = [
        {
            "variant_id": line.variant.pk,
            "requested_quantity": line.item.quantity,
            "orderable_quantity": inventory.orderable_quantity(
                available.get(line.variant.pk, 0),
                line.variant.max_qty_per_order,
                line.variant.min_qty_per_order,
            ),
        }
        for line in state.lines
        if line.item.quantity > available.get(line.variant.pk, 0)
    ]
    if short:
        raise ApiError(ErrorCode.STOCK_UNAVAILABLE, details={"items": short})
    paid = {}
    for line in state.lines:
        paid[line.variant.pk] = paid.get(line.variant.pk, 0) + line.item.quantity
    reward = next((f for f in state.free_lines if f.source == FreeSource.REWARD), None)
    if reward is not None:
        need = paid.get(reward.variant.pk, 0) + reward.quantity
        if need > available.get(reward.variant.pk, 0):
            _drop_reward(order)
            reward = None
    extra = {reward.variant.pk: reward.quantity} if reward is not None else {}
    volume = None
    if any(f.source == FreeSource.VOLUME_OFFER for f in state.free_lines):
        volume, _offer = cart_services.volume_offer(
            state.lines,
            state.rules,
            extra=extra,
            available=available,
            fixed=state.fixed_free_variant,
        )
    return [line for line in (volume, reward) if line is not None]


def _drop_reward(order: Order) -> None:
    """The reward's carton cannot be given after all: the order does not use the reward (its
    redemption, made just before in this transaction, is removed; a reward gives no money off,
    so the bill is unchanged)."""
    promotions.forget_use(order)
    order.coupon, order.coupon_code = None, ""
    order.save(update_fields=["coupon", "coupon_code", "updated_at"])
    logger.info("Order %s placed without its reward carton (out of stock)", order.order_number)


def reservation_lines(paid_lines, free_lines) -> list[inventory.ReservationLine]:
    """One reservation line per variant: its paid units plus its free cartons (ADR 0002 §5,
    reserved in the same transaction and lock order as the paid ones)."""
    wanted: dict[int, list] = {}
    for line in paid_lines:
        wanted[line.variant.pk] = [line.variant, line.item.quantity]
    for free in free_lines:
        entry = wanted.setdefault(free.variant.pk, [free.variant, 0])
        entry[1] += free.quantity
    return [
        inventory.ReservationLine(
            variant.pk, quantity, variant.max_qty_per_order, variant.min_qty_per_order
        )
        for variant, quantity in wanted.values()
    ]


def _free_order_items(order: Order, free_lines) -> list[OrderItem]:
    """ADR 0002: the free cartons as order lines at ₹0, `is_free` with their source."""
    items = []
    for free in free_lines:
        variant, product = free.variant, free.variant.product
        items.append(
            OrderItem(
                order=order,
                variant=variant,
                product=product,
                product_name=product.name,
                variant_name=variant.name,
                sku=variant.sku,
                hsn_code=product.hsn_code or "",
                gst_rate=product.gst_rate or Decimal("0.00"),
                image=free.summary["image"],
                mrp=variant.mrp,
                selling_price=Decimal("0.00"),
                quantity=free.quantity,
                line_total=Decimal("0.00"),
                is_free=True,
                free_source=free.source,
            )
        )
    return items


def _order_items(order: Order, lines, price_overrides=None) -> list[OrderItem]:
    items = []
    overrides = price_overrides or {}
    billed = cart_services.apply_price_overrides([line.bill_line for line in lines], overrides)
    for line, bill_line in zip(lines, billed, strict=True):
        variant, product = line.variant, line.variant.product
        overridden = variant.pk in overrides
        items.append(
            OrderItem(
                order=order,
                variant=variant,
                product=product,
                product_name=product.name,
                variant_name=variant.name,
                sku=variant.sku,
                hsn_code=product.hsn_code or "",
                gst_rate=product.gst_rate or Decimal("0.00"),
                image=line.summary["image"],
                mrp=variant.mrp,
                selling_price=bill_line.selling_price,
                quantity=bill_line.quantity,
                line_total=bill_line.line_total,
                price_overridden=overridden,
                default_price=line.bill_line.selling_price if overridden else None,
            )
        )
    return items


def _clear_ordered_lines(cart: Cart, order: Order) -> None:
    """T2/T3 "cart cleared" (PM decision): remove the lines that were ordered, keep anything the
    customer added since, and drop the coupon (it now belongs to the order). The tip and the
    delivery instructions/note also reset, so the next order starts fresh (user, 2026-11-14)."""
    ordered = order.items.filter(is_free=False).values_list("variant_id", flat=True)
    CartItem.objects.filter(cart=cart, variant_id__in=ordered).delete()
    cart.coupon = None
    cart.free_variant = None  # the reward's size goes with the coupon (ADR 0002)
    cart.tip = Decimal("0.00")
    cart.instructions = empty_instructions()
    cart.save(update_fields=["coupon", "free_variant", "tip", "instructions", "updated_at"])


# --------------------------------------------------------------------------- payment capture


def _locked_order(order_id: int) -> Order:
    return Order.objects.select_for_update().get(pk=order_id)


def _capture_row(order: Order, gateway_order_id: str, payment_id: str) -> tuple[Payment, bool]:
    """The Payment row for this capture, and whether it was already recorded (idempotency)."""
    existing = Payment.objects.filter(gateway_payment_id=payment_id).first()
    if existing is not None:
        return existing, existing.status == PaymentAttemptStatus.CAPTURED
    payment = order.payments.filter(gateway_order_id=gateway_order_id).first()
    if payment is None or payment.gateway_payment_id:
        # A second capture on one gateway order (or an unknown one): keep it on its own row.
        payment = Payment(
            order=order,
            gateway=get_gateway().code,
            amount=order.grand_total,
            status=PaymentAttemptStatus.CREATED,
            raw={"gateway_order_id": gateway_order_id},
        )
    return payment, False


def _record_capture(
    order: Order, payment: Payment, payment_id: str, *, method: str, raw, amount=None
) -> None:
    """The caller holds the order lock. Also keeps `order.amount_captured` in step
    (OBS-P3-05)."""
    from apps.payments.captures import sync_amount_captured

    payment.gateway_payment_id = payment_id
    payment.status = PaymentAttemptStatus.CAPTURED
    payment.method = (method or payment.method or "")[:20]
    payment.captured_at = timezone.now()
    if amount is not None:
        payment.amount = amount
    if raw:
        payment.raw = {**(payment.raw or {}), **raw}
    fees.apply_fee(payment, raw)  # ADR 0005: Razorpay's fee/tax from the payment entity
    payment.save()
    fees.queue_fee_lookup(payment)  # verify: no entity in hand, ask the gateway after commit
    sync_amount_captured(order)


@dataclass(frozen=True, slots=True)
class CaptureResult:
    order: Order
    outcome: str  # "placed", "already", "late_capture", "duplicate", "amount_mismatch"


def capture_payment(
    order_id: int,
    *,
    gateway_order_id: str,
    payment_id: str,
    amount_paise: int | None = None,
    method: str = "",
    raw: dict | None = None,
    actor=None,
    actor_type: str = ActorType.SYSTEM,
) -> CaptureResult:
    """The server's decision on a captured payment, whichever of verify, the webhook or the
    expiry job reports it first; a repeat is a no-op (08 §4 rules 1-2).
    - PAYMENT_PENDING -> PLACED (T3): payment CAPTURED, PAID, the reservation stops expiring,
      the coupon is used, the ordered lines leave the cart, ETA set.
    - Order already failed or cancelled (T3a): not revived; the capture is refunded in full.
    - Order already paid with another payment: that extra capture is refunded (DL-45)."""
    with transaction.atomic():
        order = _locked_order(order_id)  # Lock 1: order
        payment, already = _capture_row(order, gateway_order_id, payment_id)
        if already:
            # ADR 0005: the webhook after a verify still brings Razorpay's fee.
            fees.store_fee(payment.pk, raw)
            return CaptureResult(order, "already")
        amount = Decimal(amount_paise) / 100 if amount_paise is not None else None
        if amount_paise is not None and amount_paise != to_paise(order.grand_total):
            # Never a sale: the order is not placed (it keeps waiting for a correct payment until
            # its window ends) and the money is refunded in full, like T3a (advisor, R2b).
            _record_capture(order, payment, payment_id, method=method, raw=raw or {}, amount=amount)
            request_refund(payment, amount, reason=AMOUNT_MISMATCH, key=f"capture:{payment_id}")
            logger.error(
                "Captured %s paise on order %s, which is due %s: not placed, refunded",
                amount_paise,
                order.order_number,
                order.grand_total,
            )
            events.emit(events.LATE_CAPTURE, order.pk)
            return CaptureResult(order, "amount_mismatch")
        _record_capture(order, payment, payment_id, method=method, raw=raw or {}, amount=amount)
        if order.status == OrderStatus.PAYMENT_PENDING:
            now = timezone.now()
            transition(
                order,
                OrderStatus.PLACED,
                actor=actor,
                actor_type=actor_type,
                note=f"T3: payment {payment_id} captured",
                now=now,
                payment_status=PaymentStatus.PAID,
                amount_paid=order.grand_total,
                payment_expires_at=None,
                eta_at=default_eta_at(now),
            )
            inventory.clear_reservation_expiry(order)
            promotions.confirm_coupon(order)
            cart = Cart.objects.select_for_update().filter(user_id=order.user_id).first()  # Lock 2
            if cart is not None:
                _clear_ordered_lines(cart, order)
            events.emit(events.PLACED, order.pk)
            return CaptureResult(order, "placed")
        if order.status in (OrderStatus.PAYMENT_FAILED, OrderStatus.CANCELLED):
            from apps.payments.order_refunds import settle

            request_refund(
                payment, payment.amount, reason=LATE_CAPTURE, key=f"capture:{payment_id}"
            )
            settle(order)  # REFUND_PENDING until this and the order's other refunds are done
            events.emit(events.LATE_CAPTURE, order.pk)
            return CaptureResult(order, "late_capture")
        request_refund(
            payment, payment.amount, reason=DUPLICATE_CAPTURE, key=f"capture:{payment_id}"
        )
        logger.warning("Second capture %s on paid order %s refunded", payment_id, order.pk)
        return CaptureResult(order, "duplicate")


def mark_payment_failed(gateway_order_id: str, *, error_code: str, error_description: str, raw):
    """`payment.failed`: that attempt failed. The order keeps waiting until its window ends (the
    customer may retry); T4 is the expiry job's decision. Under the order lock, and only while
    the attempt is still CREATED, so a capture is never overwritten (code review Minor 4)."""
    order_id = (
        Payment.objects.filter(gateway_order_id=gateway_order_id)
        .values_list("order_id", flat=True)
        .first()
    )
    if order_id is None:
        return False
    with transaction.atomic():
        _locked_order(order_id)  # lock order: the order row first, then its payments
        changed = Payment.objects.filter(
            gateway_order_id=gateway_order_id, status=PaymentAttemptStatus.CREATED
        ).update(
            status=PaymentAttemptStatus.FAILED,
            error_code=(error_code or "")[:64],
            error_description=(error_description or "")[:255],
            raw=raw or {},
            updated_at=timezone.now(),
        )
    return bool(changed)


# --------------------------------------------------------------------------- reads


def own_orders(user):
    return Order.objects.filter(user=user)


def get_own_order(user, order_id: int) -> Order:
    from apps.orders.presenters import with_detail_relations

    order = with_detail_relations(own_orders(user)).filter(pk=order_id).first()
    if order is None:
        raise NotFound(MSG_NOT_FOUND)
    return order


# --------------------------------------------------------------------------- retry, cancel, expiry


def retry_payment(user, order_id: int, idempotency_key: str) -> tuple[Order, Payment]:
    """A new gateway order for an ONLINE order still awaiting payment, before its window ends by
    the **server's** clock (customer app review: never a second payment on a paid order). A
    repeat with the same key returns the same payment."""
    order = own_orders(user).filter(pk=order_id).first()
    if order is None:
        raise NotFound(MSG_NOT_FOUND)
    _check_retryable(order)
    ensure_online_payments_enabled()  # DL-85: cash on delivery only, no gateway call.
    existing = order.payments.filter(idempotency_key=idempotency_key).first()
    if existing is not None:
        return order, existing
    # T-403c: the gateway call runs outside any row lock; the order is re-checked under its lock
    # before the attempt is recorded (a capture or expiry in between wins).
    try:
        gateway = get_gateway()
        gateway_order = gateway.create_order(
            amount_paise=to_paise(order.grand_total),
            receipt=order.order_number,
            notes={"order_number": order.order_number, "retry": idempotency_key},
        )
    except PaymentGatewayError as exc:
        logger.warning("Retry gateway order for %s failed: %s", order.order_number, exc)
        raise ApiError(ErrorCode.SERVICE_UNAVAILABLE, MSG_GATEWAY_DOWN) from exc
    with transaction.atomic():
        order = own_orders(user).select_for_update().get(pk=order.pk)
        _check_retryable(order)
        existing = order.payments.filter(idempotency_key=idempotency_key).first()
        if existing is not None:  # a concurrent repeat with the same key won
            return order, existing
        payment = Payment.objects.create(
            order=order,
            gateway=gateway.code,
            gateway_order_id=gateway_order.id,
            amount=order.grand_total,
            status=PaymentAttemptStatus.CREATED,
            idempotency_key=idempotency_key,
        )
        return order, payment


def _check_retryable(order: Order) -> None:
    if order.status != OrderStatus.PAYMENT_PENDING or order.payment_method != PaymentMethod.ONLINE:
        message = (
            MSG_ALREADY_PAID
            if order.payment_status == PaymentStatus.PAID
            else (
                MSG_WINDOW_ENDED if order.status == OrderStatus.PAYMENT_FAILED else MSG_NOT_AWAITING
            )
        )
        raise ApiError(
            ErrorCode.INVALID_STATE_TRANSITION, message, details={"status": order.status}
        )
    if order.payment_expires_at is None or timezone.now() >= order.payment_expires_at:
        raise ApiError(
            ErrorCode.INVALID_STATE_TRANSITION,
            MSG_WINDOW_ENDED,
            details={"status": order.status},
        )


def _end_unpaid(order: Order, to_status: str, *, actor, actor_type, note: str, **changes) -> None:
    """T4/T5 side effects: stock and coupon hold released, open payment attempts closed; the
    cart is left as it is so the customer can try again."""
    transition(
        order,
        to_status,
        actor=actor,
        actor_type=actor_type,
        note=note,
        payment_status=PaymentStatus.FAILED,
        payment_expires_at=None,
        **changes,
    )
    inventory.release_reservations(order)  # Lock: stock rows, variant-id order
    promotions.release_coupon(order)
    order.payments.filter(status=PaymentAttemptStatus.CREATED).update(
        status=PaymentAttemptStatus.FAILED, error_description=note[:255]
    )


def cancel_order(user, order_id: int, *, reason: str, note: str = "") -> Order:
    """The customer cancels (08 §7): T5 for an unpaid order, T11 for a PLACED or ACCEPTED one
    (`CUSTOMER_CANCEL_UNTIL`). Anything later: 409, "Contact support"."""
    from apps.orders.choices import customer_cancellable

    with transaction.atomic():
        order = own_orders(user).select_for_update().filter(pk=order_id).first()  # Lock 1
        if order is None:
            raise NotFound(MSG_NOT_FOUND)
        if order.status != OrderStatus.PAYMENT_PENDING:
            if order.status not in customer_cancellable():
                raise ApiError(
                    ErrorCode.INVALID_STATE_TRANSITION,
                    MSG_NOT_CANCELLABLE,
                    details={"status": order.status},
                )
            cancel_active(
                order,
                actor=user,
                actor_type=ActorType.CUSTOMER,
                reason=reason if reason in CancelReason.values else CancelReason.OTHER,
                note=note,
            )
            return order
        # A capture being refunded (e.g. a wrong amount) does not stop the cancellation.
        captured = order.payments.filter(
            status=PaymentAttemptStatus.CAPTURED, refunds__isnull=True
        ).exists()
        if captured:
            raise ApiError(
                ErrorCode.INVALID_STATE_TRANSITION,
                MSG_NOT_CANCELLABLE,
                details={"status": order.status},
            )
        _end_unpaid(
            order,
            OrderStatus.CANCELLED,
            actor=user,
            actor_type=ActorType.CUSTOMER,
            note=f"T5: cancelled by the customer ({reason})",
            cancel_reason=reason if reason in CancelReason.values else CancelReason.OTHER,
            cancel_note=(note or "")[:250],
            cancelled_by_type=ActorType.CUSTOMER,
        )
        events.emit(events.CANCELLED, order.pk)
    return order


def expire_order(order_id: int, now: datetime | None = None) -> str:
    """T4 for one order: `placed` (a capture was found after all), `failed`, `skipped` (not due
    any more) or `error` (the gateway could not be asked: retried on the next run)."""
    now = now or timezone.now()
    order = Order.objects.filter(pk=order_id).first()
    if order is None or order.status != OrderStatus.PAYMENT_PENDING:
        return "skipped"
    if order.payment_expires_at is None or order.payment_expires_at > now:
        return "skipped"
    gateway, due = get_gateway(), to_paise(order.grand_total)
    for payment in order.payments.exclude(gateway_order_id=""):
        try:
            found = gateway.fetch_order_payments(payment.gateway_order_id)
        except PaymentGatewayError as exc:
            logger.warning("Expiry of %s postponed: %s", order.order_number, exc)
            return "error"
        for captured in (p for p in found if p.status == "captured"):
            result = capture_payment(
                order.pk,
                gateway_order_id=payment.gateway_order_id,
                payment_id=captured.id,
                amount_paise=captured.amount_paise,
                method=captured.method,
                raw=captured.raw,
            )
            if result.outcome == "placed" or (
                result.outcome == "already" and captured.amount_paise == due
            ):
                return "placed"
            # A capture of the wrong amount is refunded (capture_payment) and never places the
            # order, so it must not keep the order waiting: carry on to T4.
    with transaction.atomic():
        # T-403c: an order another worker holds (a capture or cancel in flight) is left for
        # the next run instead of waiting on its lock.
        order = Order.objects.select_for_update(skip_locked=True).filter(pk=order_id).first()
        if order is None or order.status != OrderStatus.PAYMENT_PENDING:
            return "skipped"
        _end_unpaid(
            order,
            OrderStatus.PAYMENT_FAILED,
            actor=None,
            actor_type=ActorType.SYSTEM,
            note="T4: payment window ended without a captured payment",
        )
        events.emit(events.PAYMENT_FAILED, order.pk)
    return "failed"


def expire_unpaid_orders(now: datetime | None = None, limit: int = 200) -> dict:
    """06 §5 `expire_unpaid_orders` (beat, every minute). Idempotent: each order is re-checked
    under its row lock, so overlapping runs cannot fail an order twice."""
    now = now or timezone.now()
    with _run_lock("orders:expire_unpaid_orders") as acquired:
        if not acquired:
            return {"locked": 1}
        return _expire_due(now, limit)


EXPIRY_LOCK_SECONDS = 5 * 60


class _run_lock:
    """T-403c: one `expire_unpaid_orders` run at a time (beat every minute; a slow gateway can
    make a run longer than that). A Redis lock with a timeout, so a crashed run frees the lock,
    and a **unique token** (redis-py `Lock`: `SET NX PX`, released by an atomic Lua
    compare-and-delete), so a run that outlived its lock never frees the newer run's lock (code
    review). The key is the cache's own key (`cache.make_and_validate_key`), in the cache's
    Redis DB and namespace. If Redis is down the run goes ahead: every order is re-checked under
    its row lock anyway."""

    def __init__(self, key: str) -> None:
        self.key, self.lock = key, None

    def __enter__(self) -> bool:
        from django.core.cache import cache

        try:
            client = cache._cache.get_client(None, write=True)
            lock = client.lock(cache.make_and_validate_key(self.key), timeout=EXPIRY_LOCK_SECONDS)
            if not lock.acquire(blocking=False):
                return False
        except (*CACHE_ERRORS, AttributeError):  # Redis down, or a cache without locks
            logger.warning(
                "expire_unpaid_orders: lock unavailable, running without it", exc_info=True
            )
            return True
        self.lock = lock
        return True

    def __exit__(self, *exc) -> None:
        if self.lock is None:
            return
        from redis.exceptions import LockNotOwnedError

        try:
            self.lock.release()
        except LockNotOwnedError:
            logger.warning("expire_unpaid_orders: run outlived its lock; the newer lock is kept")
        except CACHE_ERRORS:
            logger.warning(
                "expire_unpaid_orders: lock not released (expires by itself)", exc_info=True
            )


def _expire_due(now: datetime, limit: int) -> dict:
    due = (
        Order.objects.filter(status=OrderStatus.PAYMENT_PENDING, payment_expires_at__lte=now)
        .order_by("payment_expires_at")
        .values_list("pk", flat=True)[:limit]
    )
    counts: dict[str, int] = {}
    for order_id in list(due):
        outcome = expire_order(order_id, now)
        counts[outcome] = counts.get(outcome, 0) + 1
    return counts


# --------------------------------------------------------------------------- reorder (P4)


def reorder(user, store: StoreArea, order_id: int) -> tuple[list[dict], int]:
    """`POST /orders/{id}/reorder/` (06 §2.6): put the order's lines back in the cart at the
    store in `X-Store-Id`, as far as they can be ordered now. Idempotent: a line's quantity is
    raised to the ordered units (capped by `orderable_quantity`), never added on top, so a
    retried request changes nothing. Returns the lines that could not be added in full, and
    `added_count`: how many of the order's lines now have at least one unit in the cart."""
    from apps.inventory.services import availability
    from apps.orders.choices import ReorderIssueReason

    order = own_orders(user).prefetch_related("items").filter(pk=order_id).first()
    if order is None:
        raise NotFound(MSG_NOT_FOUND)
    items = list(order.items.all())
    cart = cart_services.get_cart(user, store)
    variants = cart_services.store_variants(
        store.pk, [item.variant_id for item in items], with_images=False
    )
    issues, added = [], 0
    with transaction.atomic():
        cart = Cart.objects.select_for_update().get(pk=cart.pk)
        lines = {line.variant_id: line for line in cart.items.all()}
        for item in items:
            if item.is_free:  # free cartons are never reordered; the cart computes its own
                continue
            wanted = item.quantity - item.quantity_unavailable
            if wanted <= 0:  # the store could not supply this line at all: nothing to reorder
                continue
            variant = variants.get(item.variant_id)
            sellable = (
                variant is not None
                and variant.inv_id is not None
                and cart_services.is_sellable(variant)
            )
            orderable, minimum = 0, 1
            if sellable:
                minimum = variant.min_qty_per_order
                orderable = availability(
                    on_hand=variant.inv_on_hand,
                    reserved=variant.inv_reserved,
                    is_available=variant.inv_is_available,
                    max_qty_per_order=variant.max_qty_per_order,
                    min_qty_per_order=minimum,
                ).orderable_quantity
            line = lines.get(item.variant_id)
            current = line.quantity if line is not None else 0
            target = max(current, min(wanted, orderable))
            # Never more than was ordered, and never a line below the minimum per order: a past
            # order smaller than today's minimum is not put back (MIN_QTY_REQUIRED).
            below_minimum = 0 < target < minimum
            if below_minimum:
                target = current
            added += target > 0
            if target > current:  # target > 0 here, so the variant is sellable at this store
                # The price the customer sees now (API request #56): no "price changed" flag
                # against the old order's price.
                seen = variant.inv_price
                if line is None:
                    CartItem.objects.create(
                        cart=cart,
                        variant_id=item.variant_id,
                        quantity=target,
                        seen_selling_price=seen,
                    )
                else:
                    line.quantity, line.seen_selling_price = target, seen
                    line.save(update_fields=["quantity", "seen_selling_price", "updated_at"])
            if below_minimum or orderable < wanted:
                if not sellable:
                    reason = ReorderIssueReason.NOT_AVAILABLE
                elif orderable == 0:
                    reason = ReorderIssueReason.OUT_OF_STOCK
                elif below_minimum:
                    reason = ReorderIssueReason.MIN_QTY_REQUIRED
                else:
                    reason = ReorderIssueReason.LIMITED_STOCK
                issues.append(
                    {
                        "variant_id": item.variant_id,
                        "product_name": item.product_name,
                        "variant_name": item.variant_name,
                        "requested_quantity": wanted,
                        "added_quantity": target,
                        "reason": reason,
                    }
                )
    return issues, added


# --------------------------------------------------------------------------- invoice (P4)

MSG_INVOICE_NOT_READY = "The invoice is available once the order is delivered."
MSG_INVOICE_UNAVAILABLE = "The invoice cannot be created right now. Try again in a few minutes."


def invoice_link(user, order_id: int) -> dict:
    """`GET /orders/{id}/invoice/`: the invoice of the caller's delivered order, made and
    rendered on the first request (06 §5 `generate_invoice` on demand)."""
    from apps.orders import invoices

    order = own_orders(user).filter(pk=order_id).first()
    if order is None:
        raise NotFound(MSG_NOT_FOUND)
    if not invoices.is_invoiceable(order):
        raise ApiError(
            ErrorCode.INVALID_STATE_TRANSITION,
            MSG_INVOICE_NOT_READY,
            details={"status": order.status},
        )
    invoice = invoices.ensure_invoice(order.pk)
    try:
        invoice = invoices.ensure_pdf(invoice)
    except invoices.InvoiceRenderingUnavailable as exc:
        logger.error("Invoice %s not rendered: %s", invoice.invoice_number, exc)
        raise ApiError(ErrorCode.SERVICE_UNAVAILABLE, MSG_INVOICE_UNAVAILABLE) from exc
    return invoices.signed_link(invoice)


# --------------------------------------------------------------------------- T11 / T12 (P4)


def cancel_active(order: Order, *, actor, actor_type: str, reason: str, note: str = "") -> None:
    """08 T11 (customer) / T12 (store, ops, support) side effects, for an order past payment and
    before pickup. The caller holds the order row lock and has checked who may cancel.
    - the reservation is released (stock is still only reserved before T9, so a PACKED order's
      items go back on the shelf without a stock movement);
    - the coupon redemption is reversed (the coupon can be used again);
    - ONLINE: everything still refundable is refunded to the original payment (08 §6.4: full
      refund; after a T8a partial refund, the rest), `payment_status` REFUND_PENDING;
      COD: nothing is due, `payment_status` FAILED ("Not paid");
    - the delivery task is cancelled: a pending offer withdrawn, the assigned rider freed and
      told (Phase 5, `delivery.services.dispatch.withdraw_for_order`).
    Raises `INVALID_STATE_TRANSITION` from any other state."""
    from apps.delivery.services.dispatch import withdraw_for_order
    from apps.payments import order_refunds

    staff = actor_type != ActorType.CUSTOMER
    label = "T12" if staff else "T11"
    changes = {
        "cancel_reason": reason,
        "cancel_note": (note or "")[:250],
        "cancelled_by_type": actor_type,
    }
    if order.payment_method == PaymentMethod.COD:
        changes["payment_status"] = PaymentStatus.FAILED
    transition(
        order,
        OrderStatus.CANCELLED,
        actor=actor,
        actor_type=actor_type,
        note=f"{label}: cancelled by {actor_type} ({reason})",
        **changes,
    )
    withdraw_for_order(order)  # Lock: the delivery task (after the order), then offers
    inventory.release_reservations(order)  # Lock: stock rows, variant-id order
    promotions.reverse_coupon(order)
    promotions.release_coupon(order)
    if order.payment_method == PaymentMethod.ONLINE:
        refund = order_refunds.refund_order(
            order,
            order_refunds.refundable(order),
            reason=order_refunds.STAFF_CANCEL if staff else order_refunds.CUSTOMER_CANCEL,
            key=f"cancel:{order.pk}",
            initiated_by=actor if staff else None,
        )
        order_refunds.alert_if_not_refunded(order, refund, context=f"{label} cancel")
    events.emit(events.CANCELLED, order.pk)


# ------------------------------------------------------------------- manual orders (T2s, T15)

MSG_STORE_NOT_FOUND = "Store not found."
MSG_NO_LINES = "Add at least one product."
MSG_BAD_LINE = "Each line needs a product and a quantity of at least 1."
MSG_UNKNOWN_VARIANT = "This product does not exist."
MSG_BAD_FULFILMENT = "Choose rider delivery or no rider."
MSG_SELF_PAYMENT = "Choose how the customer pays at the store: cash or UPI."
MSG_RIDER_PAYMENT = "Rider orders are cash on delivery: the rider collects the payment."
MSG_SELF_NO_ADDRESS = "An order without a rider has no delivery address."
MSG_SELF_NO_RIDER = "An order without a rider cannot have a rider assigned."
MSG_ADDRESS_REQUIRED = "Choose a saved address or enter a new one."
MSG_ONE_ADDRESS = "Choose a saved address or enter a new one, not both."
MSG_KEY_REUSED = "This form was already used for another order. Reload the page."
MSG_NOT_SELF = "Only an order without a rider is completed at the store."
MSG_NOT_PACKED = "Mark the order packed before completing it."
MSG_STAFF_NO_PERMISSION = "You do not have permission to do this."
MSG_PRICE_NO_PERMISSION = "You do not have permission to change prices."
MSG_OFFER_NO_PERMISSION = "You do not have permission to remove the offer."
MSG_PRICE_INVALID = "Enter a valid price (0 or more, at most 2 decimals)."
MSG_PRICE_ABOVE_MRP = "The price of {name} cannot be above its MRP ({mrp})."
MSG_PRICE_CONFLICT = "A product is listed twice with different prices."
MSG_PAYMENT_OPTION = "Choose how the customer pays: cash, UPI or pay later."
MSG_RIDER_PAYMENT_LATER = (
    "Rider orders are cash on delivery or pay later: choose pay later or leave it empty."
)
MSG_DRIVER_PHONE = "Enter a valid 10-digit Indian mobile number for the driver."
STAFF_REMARKS_MAX_LENGTH = 500
MSG_REMARKS_TOO_LONG = f"Keep the remarks to {STAFF_REMARKS_MAX_LENGTH} characters or fewer."
MSG_NOT_PAY_LATER = "This order is not a pay-later order."
MSG_PAID_MODE = "Choose how the customer paid: cash or UPI."
# Error codes on the form errors (`ValidationError.code`) for the custom unit price.
PRICE_INVALID = "PRICE_INVALID"
PRICE_ABOVE_MRP = "PRICE_ABOVE_MRP"
STORE_PICKUP_LABEL = "Store pickup"
STAFF_KEY_PREFIX = "staff:"


def can_create_staff_orders(user) -> bool:
    """08 §2.2 (user decision 2026-12-05): Super Admin, Ops and Store Managers (own stores)."""
    from apps.accounts.roles import ORDER_STAFF_CREATE

    return bool(user and user.is_active and user.is_staff and user.has_perm(ORDER_STAFF_CREATE))


def can_set_custom_price(user) -> bool:
    """08 §2.2 (owner decision 2026-12-10): a custom unit price on a staff-made order needs
    `orders.set_custom_price` (Super Admin, Store Manager, or the explicit permission)."""
    from apps.accounts.roles import ORDER_CUSTOM_PRICE

    return bool(user and user.is_active and user.is_staff and user.has_perm(ORDER_CUSTOM_PRICE))


def _require_staff_orders(user) -> None:
    if not can_create_staff_orders(user):
        raise PermissionDenied(MSG_STAFF_NO_PERMISSION)


def _scoped_store(user, store) -> StoreArea:
    """The active store `store` (a `DarkStore` or its id) if it is one of the user's stores
    (`stores_for`); another store looks the same as an unknown one."""
    from apps.stores.services import active_store, stores_for

    store_id = getattr(store, "pk", store)
    valid = isinstance(store_id, int) and not isinstance(store_id, bool)
    if not valid or not stores_for(user).filter(pk=store_id).exists():
        raise FormError({"store": [MSG_STORE_NOT_FOUND]})
    return active_store(store_id)  # 404 STORE_NOT_FOUND when deactivated


def _price_error(message: str = MSG_PRICE_INVALID, code: str = PRICE_INVALID) -> FormError:
    return FormError({"lines": [FormError(message, code=code)]})


def _price_value(raw) -> Decimal | None:
    """A typed custom unit price as a Decimal (None/"" = no custom price), or `ValidationError`
    (code PRICE_INVALID)."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if isinstance(raw, bool | float):
        raise _price_error()
    try:
        price = Decimal(str(raw).strip())
    except (ArithmeticError, ValueError):
        raise _price_error() from None
    if not price.is_finite() or price < 0 or price != price.quantize(Decimal("0.01")):
        raise _price_error()
    return price.quantize(Decimal("0.01"))


def _staff_items(lines) -> list[CartItem]:
    """`lines` as unsaved `CartItem`s (see `_staff_lines`)."""
    return _staff_lines(lines)[0]


def _staff_lines(lines) -> tuple[list[CartItem], dict[int, Decimal]]:
    """`lines` (`[{"variant_id", "quantity", "unit_price"?}]` or `(variant_id, quantity)`
    pairs) as unsaved `CartItem`s (one per variant, repeats added up, variant-id order) and the
    typed custom unit prices (variant id -> price; one variant typed with two prices is
    refused)."""
    from apps.catalog.models import ProductVariant

    wanted: dict[int, int] = {}
    prices: dict[int, Decimal] = {}
    for line in lines or ():
        price = None
        if isinstance(line, dict):
            variant_id, quantity = line.get("variant_id"), line.get("quantity")
            price = _price_value(line.get("unit_price"))
        else:
            try:
                variant_id, quantity = line
            except (TypeError, ValueError):
                raise FormError({"lines": [MSG_BAD_LINE]}) from None
        valid = all(
            isinstance(value, int) and not isinstance(value, bool) and value >= 1
            for value in (variant_id, quantity)
        )
        if not valid:
            raise FormError({"lines": [MSG_BAD_LINE]})
        wanted[variant_id] = wanted.get(variant_id, 0) + quantity
        if price is not None:
            if prices.get(variant_id, price) != price:
                raise _price_error(MSG_PRICE_CONFLICT)
            prices[variant_id] = price
    if not wanted:
        raise FormError({"lines": [MSG_NO_LINES]})
    known = set(ProductVariant.objects.filter(pk__in=wanted).values_list("pk", flat=True))
    if set(wanted) - known:
        raise FormError({"lines": [MSG_UNKNOWN_VARIANT]})
    items = [CartItem(variant_id=pk, quantity=quantity) for pk, quantity in sorted(wanted.items())]
    return items, prices


def _checked_prices(user, lines, prices: dict[int, Decimal]) -> dict[int, Decimal]:
    """08 §2.2 custom unit price: `prices` checked against the priced `lines`
    (`cart.services.price_lines`). A price equal to the line's normal price (store price after
    tiers) is no custom price. Any other needs `orders.set_custom_price` (`PermissionDenied`)
    and price <= the variant's MRP (`ValidationError` code PRICE_ABOVE_MRP). Returns the real
    overrides (variant id -> price)."""
    overrides = {}
    for line in lines:
        price = prices.get(line.variant.pk)
        if price is None or price == line.unit_price:
            continue
        if not can_set_custom_price(user):
            raise PermissionDenied(MSG_PRICE_NO_PERMISSION)
        if price > line.variant.mrp:
            name = f"{line.variant.product.name} {line.variant.name}"
            message = MSG_PRICE_ABOVE_MRP.format(name=name, mrp=rupees(line.variant.mrp))
            raise _price_error(message, PRICE_ABOVE_MRP)
        overrides[line.variant.pk] = price
    return overrides


def _check_remove_offer(user, remove_offer) -> bool:
    """08 §2.2 "remove offer": only staff who may set custom prices (`PermissionDenied`)."""
    if not remove_offer:
        return False
    if not can_set_custom_price(user):
        raise PermissionDenied(MSG_OFFER_NO_PERMISSION)
    return True


def _staff_state(user, items, prices, store_id: int, fulfilment: str, remove_offer=False):
    """The staff order's `CartState`: lines priced at the store, custom prices checked, billed
    by `compute_bill()` with them (`remove_offer`: no free cartons)."""
    lines = cart_services.price_lines(items, store_id)
    overrides = _checked_prices(user, lines, prices)
    return cart_services.evaluate_priced(
        lines,
        store_id,
        fulfilment=fulfilment,
        price_overrides=overrides,
        remove_offer=remove_offer,
    )


def _clean_vehicle(vehicle_number, driver_name, driver_phone) -> dict:
    """Optional vehicle details (08 §2.2): trimmed; the driver's phone, when given, an Indian
    mobile stored as +91XXXXXXXXXX."""
    from apps.accounts.services import customers

    phone = (driver_phone or "").strip()
    if phone:
        try:
            phone = customers.normalise_mobile(phone)
        except FormError:
            raise FormError({"driver_phone": [MSG_DRIVER_PHONE]}) from None
    return {
        "vehicle_number": " ".join((vehicle_number or "").split()).upper()[:20],
        "driver_name": " ".join((driver_name or "").split())[:100],
        "driver_phone": phone,
    }


def _clean_remarks(remarks) -> str:
    """Optional staff remarks (saved as the order's `instructions.note`): trimmed, at most
    `STAFF_REMARKS_MAX_LENGTH` characters."""
    text = (remarks or "").strip()
    if len(text) > STAFF_REMARKS_MAX_LENGTH:
        raise FormError({"remarks": [MSG_REMARKS_TOO_LONG]})
    return text


def _check_fulfilment(fulfilment: str) -> None:
    if fulfilment not in Fulfilment.values:
        raise FormError({"fulfilment": [MSG_BAD_FULFILMENT]})


def staff_order_bill(user, store, lines, *, fulfilment: str, remove_offer: bool = False):
    """The live bill for the Ops Console's "New order" form (08 §2.2): `lines` priced at the
    store by `cart.services.evaluate_lines()` (no coupon, no tip; SELF: no delivery, handling
    or small-cart fee). Returns the `CartState` (`bill`, `lines` with their stock `issue`,
    `free_lines`, `free_offer`). No lines yet (an empty form): an empty bill. Nothing is locked
    or saved; placement re-checks everything. A line may carry `unit_price` (a custom price,
    checked as at placement: permission and MRP); each line shows `billed_price`.
    `remove_offer`: no free cartons (needs `orders.set_custom_price`, else `PermissionDenied`)."""
    _require_staff_orders(user)
    _check_fulfilment(fulfilment)
    remove_offer = _check_remove_offer(user, remove_offer)
    area = _scoped_store(user, store)
    if not lines:
        return cart_services.evaluate_lines(
            [], area.pk, fulfilment=fulfilment, remove_offer=remove_offer
        )
    items, prices = _staff_lines(lines)
    return _staff_state(user, items, prices, area.pk, fulfilment, remove_offer)


def staff_request_fingerprint(
    store_id: int,
    phone: str,
    fulfilment: str,
    payment_mode: str,
    address,
    items,
    prices: dict | None = None,
    vehicle: dict | None = None,
    remove_offer: bool = False,
    remarks: str = "",
) -> str:
    """What makes two staff placements with one form token "the same"."""
    data = {
        **({"remove_offer": True} if remove_offer else {}),
        **({"remarks": remarks} if remarks else {}),
        "prices": {str(k): str(v) for k, v in (prices or {}).items()},
        "vehicle": vehicle or {},
        "store_id": store_id,
        "phone": phone,
        "fulfilment": fulfilment,
        "payment_mode": payment_mode,
        "address": address,
        "lines": [[item.variant_id, item.quantity] for item in items],
    }
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def _check_staff_options(fulfilment, payment_mode, address_id, new_address, rider_id) -> None:
    if fulfilment == Fulfilment.SELF:
        if payment_mode not in StaffPaymentOption.values:
            raise FormError({"payment_mode": [MSG_PAYMENT_OPTION]})
        if address_id is not None or new_address:
            raise FormError({"address": [MSG_SELF_NO_ADDRESS]})
        if rider_id is not None:
            raise FormError({"rider": [MSG_SELF_NO_RIDER]})
        return
    if payment_mode and payment_mode != StaffPaymentOption.PAY_LATER:
        raise FormError({"payment_mode": [MSG_RIDER_PAYMENT_LATER]})
    if address_id is None and not new_address:
        raise FormError({"address": [MSG_ADDRESS_REQUIRED]})
    if address_id is not None and new_address:
        raise FormError({"address": [MSG_ONE_ADDRESS]})


def place_staff_order(
    by,
    store,
    *,
    customer_phone: str = "",
    customer_name: str = "",
    lines,
    fulfilment: str,
    payment_mode: str | None = None,
    address_id: int | None = None,
    new_address: dict | None = None,
    rider_id: int | None = None,
    expected_grand_total: Decimal | None = None,
    idempotency_key: str | None = None,
    ip: str | None = None,
    vehicle_number: str = "",
    driver_name: str = "",
    driver_phone: str = "",
    remove_offer: bool = False,
    saved_customer_id: int | None = None,
    save_customer: bool = True,
    remarks: str = "",
) -> Placement:
    """08 T2s (manual orders, §2.2): ops or a store manager (own stores) places an order for a
    customer from the Ops Console. It goes straight to PLACED (payment_method COD,
    payment_status COD_PENDING) with the stock reserved exactly like T2 (rows locked in
    variant-id order, free cartons re-checked under the locks), then follows the normal flow.

    - The customer is found by `customer_phone` or created without OTP (`customer_name` is kept
      on the order's address snapshot; a new user also gets it as their name).
    - `fulfilment` SELF: no address, no rider, `payment_mode` CASH or UPI (a record only); the
      bill has no delivery, handling or small-cart fee; never dispatched; completed by
      `complete_self_order()` (T15) once PACKED.
    - `fulfilment` RIDER: `address_id` (a live address of the customer) or `new_address` (the
      Address API fields, saved to the customer) served by the store, store open, the T2 COD
      checks; no `payment_mode` (the rider collects COD at T10). `rider_id`: the rider is
      assigned at once with the manual-assign service, in the same transaction (if that fails,
      nothing is created).
    - Money only from `compute_bill()`; `expected_grand_total` (the total the form showed), when
      sent, must match (else 409 PRICE_CHANGED). No coupon, no tip.
    - `idempotency_key` (the form's one-time token): a repeat returns the first order
      (`created=False`); the same key with other data is refused.
    - Extras (owner decisions 2026-12-10): a line may carry `unit_price` (a custom price, needs
      `orders.set_custom_price`, 0..MRP; stored on the line with `price_overridden` and
      `default_price`); `payment_mode` PAY_LATER (SELF or RIDER): `pay_later`, payment_status
      PAYMENT_PENDING, nothing collected at handover (`mark_staff_order_paid()` later), the T2
      COD checks skipped; optional `vehicle_number`, `driver_name`, `driver_phone`.
    - `remove_offer` (owner decision 2026-12-10, needs `orders.set_custom_price`): no free
      cartons on this order (volume offer and any other automatic free item); paid lines and
      prices unchanged; recorded as `offer_removed`.
    - Saved customers (DL-88, 2026-12-11): `saved_customer_id` (an active saved customer of
      this store, `orders.customer_book`) instead of `customer_phone`; its name is used unless
      `customer_name` is given, and a RIDER order with no address takes its default address.
      `save_customer` (default true): the customer is added to the store's customer book
      (`customer_book.remember`, never overwriting a saved one's details).
    - `remarks` (optional, trimmed, at most 500 characters): saved as the order's
      `instructions` `{"chips": [], "note": remarks}`, the same field as a customer's note.

    Raises `PermissionDenied` (role), `ValidationError` (input; a store outside the user's
    stores is "not found") or `ApiError` (the T2 guards, with a readable `.message`)."""
    from apps.accounts.services import customers

    _require_staff_orders(by)
    _check_fulfilment(fulfilment)
    payment_mode = payment_mode or ""
    if saved_customer_id is not None:
        from apps.orders import customer_book

        saved = customer_book.saved_for_order(by, store, saved_customer_id)
        customer_phone = saved.user.phone
        customer_name = customer_name or saved.name
        if fulfilment == Fulfilment.RIDER and address_id is None and not new_address:
            address_id = customer_book.default_address_id(saved)
    _check_staff_options(fulfilment, payment_mode, address_id, new_address, rider_id)
    remove_offer = _check_remove_offer(by, remove_offer)
    area = _scoped_store(by, store)
    items, prices = _staff_lines(lines)
    vehicle = _clean_vehicle(vehicle_number, driver_name, driver_phone)
    remarks = _clean_remarks(remarks)
    phone = customers.normalise_mobile(customer_phone)
    name = customers.clean_customer_name(customer_name)
    key = f"{STAFF_KEY_PREFIX}{idempotency_key or uuid.uuid4().hex}"[:64]
    fingerprint = staff_request_fingerprint(
        area.pk,
        phone,
        fulfilment,
        payment_mode,
        address_id or new_address,
        items,
        prices,
        vehicle,
        remove_offer,
        remarks,
    )
    try:
        with transaction.atomic():
            customer, new_customer = customers.find_or_create_walk_in(phone, name)
            replay = _staff_replay(customer, key, fingerprint)
            if replay is not None:
                return Placement(replay, created=False)
            order, address = _place_staff(
                by,
                area,
                customer,
                name=name,
                items=items,
                prices=prices,
                vehicle=vehicle,
                remove_offer=remove_offer,
                remarks=remarks,
                fulfilment=fulfilment,
                payment_mode=payment_mode,
                address=(address_id, new_address),
                expected=expected_grand_total,
                key=key,
                fingerprint=fingerprint,
                new_customer=new_customer,
                ip=ip,
            )
            if save_customer:
                from apps.orders import customer_book

                customer_book.remember(by, area.pk, customer, name=name, address=address)
            if rider_id is not None:
                from apps.delivery.services.dispatch import manual_assign

                manual_assign(order.pk, rider_id, by=by, ip=ip)
    except IntegrityError:
        # The same form token placed concurrently: the winner's order.
        customer = customers.find_or_create_walk_in(phone, name)[0]
        replay = _staff_replay(customer, key, fingerprint)
        if replay is None:
            raise
        return Placement(replay, created=False)
    return Placement(order, created=True)


def _staff_replay(customer, key: str, fingerprint: str) -> Order | None:
    order = Order.objects.filter(user=customer, idempotency_key=key).first()
    if order is not None and order.request_fingerprint != fingerprint:
        raise FormError(MSG_KEY_REUSED)
    return order


def _staff_address(customer, address_id: int | None, new_address: dict | None):
    """RIDER: the customer's live address `address_id`, or `new_address` validated by the
    Address API serializer and saved to the customer."""
    from apps.accounts.services.addresses import create_address, live_addresses

    if address_id is not None:
        address = live_addresses(customer).filter(pk=address_id).first()
        if address is None:
            raise FormError({"address": [cart_services.MSG_ADDRESS_NOT_FOUND]})
        return address
    serializer = AddressSerializer(data=new_address)
    if not serializer.is_valid():
        raise FormError(
            {
                f"address.{field}": [str(e) for e in errors]
                for field, errors in serializer.errors.items()
            }
        )
    return create_address(customer, serializer.validated_data)


def store_pickup_snapshot(store_id: int, name: str, phone: str) -> tuple[dict, Point]:
    """08 §2.2: a SELF order's address snapshot (the store's own address, "Store pickup", with
    the customer's name and phone) and its location (the store's). `store_id` must already be
    scoped to the staff user (`create_staff_order` passes the `_scoped_store` result)."""
    from apps.accounts.choices import AddressLabel
    from apps.accounts.models import Address
    from apps.stores.models import DarkStore

    store = DarkStore.objects.get(pk=store_id)
    point = store.location
    address = Address(
        label=AddressLabel.OTHER,
        custom_label=STORE_PICKUP_LABEL,
        receiver_name=name,
        receiver_phone=phone,
        house=store.name[:120],
        building_street=store.address[:200],
        city=store.city,
        state=store.state,
        pincode=store.pincode,
        lat=Decimal(str(round(point.y, 6))),
        lng=Decimal(str(round(point.x, 6))),
    )
    return address_snapshot(address), Point(point.x, point.y, srid=4326)


def _rider_drop(area: StoreArea, customer, address, now) -> tuple[dict, Point, object]:
    """RIDER: the delivery address (served by the store) while the store is open: its snapshot,
    its point and the `Address`."""
    address = _staff_address(customer, *address)
    if not cart_services.serves(area, address):
        raise ApiError(
            ErrorCode.NOT_SERVICEABLE,
            cart_services.not_served_message(area, address, cart_services.MSG_ADDRESS_NOT_SERVED),
            details={"address_id": address.pk},
        )
    status = store_status(area, now)
    if not status.is_open:
        raise ApiError(
            ErrorCode.STORE_CLOSED,
            status_message(status, now),
            details={"store_id": area.pk, "opens_at": status.opens_at},
        )
    point = Point(float(address.lng), float(address.lat), srid=4326)
    return address_snapshot(address), point, address


def _place_staff(
    by,
    area: StoreArea,
    customer,
    *,
    name: str,
    items: list[CartItem],
    prices: dict[int, Decimal],
    vehicle: dict,
    remove_offer: bool,
    remarks: str,
    fulfilment: str,
    payment_mode: str,
    address: tuple[int | None, dict | None],
    expected: Decimal | None,
    key: str,
    fingerprint: str,
    new_customer: bool,
    ip: str | None,
) -> tuple[Order, object]:
    """The T2s order and the RIDER delivery `Address` (None for SELF)."""
    from apps.core import audit
    from apps.orders.store_ops import actor_type_for

    now = timezone.now()
    self_order = fulfilment == Fulfilment.SELF
    drop = None
    if self_order:
        snapshot, location = store_pickup_snapshot(area.pk, name, customer.phone)
    else:
        snapshot, location, drop = _rider_drop(area, customer, address, now)
    state = _staff_state(by, items, prices, area.pk, fulfilment, remove_offer)
    _check_lines(state)
    if expected is not None:
        cart_services.ensure_expected_total(state.bill, expected)
    pay_later = payment_mode == StaffPaymentOption.PAY_LATER
    if not self_order and not pay_later:
        _check_cod(state, customer)  # the rider carries the cash: the T2 COD rules
    custom_prices = [
        {
            "variant_id": line.variant.pk,
            "sku": line.variant.sku,
            "default_price": money_str(line.unit_price),
            "price": money_str(state.price_overrides[line.variant.pk]),
        }
        for line in state.lines
        if line.variant.pk in state.price_overrides
    ]

    bill = state.bill
    order_id = _next_order_id()
    order = Order.objects.create(
        id=order_id,
        order_number=order_number(order_id, now),
        user=customer,
        store_id=area.pk,
        address_snapshot=snapshot,
        delivery_location=location,
        status=OrderStatus.PLACED,
        payment_method=PaymentMethod.COD,
        payment_status=PaymentStatus.PAYMENT_PENDING if pay_later else PaymentStatus.COD_PENDING,
        mrp_total=bill.mrp_total,
        item_total=bill.item_total,
        product_discount=bill.product_discount,
        coupon_discount=bill.coupon_discount,
        delivery_fee=bill.delivery_fee,
        small_cart_fee=bill.small_cart_fee,
        handling_fee=bill.handling_fee,
        tip=bill.tip,
        grand_total=bill.grand_total,
        instructions={**empty_instructions(), "note": remarks},
        placed_at=now,
        eta_at=default_eta_at(now),
        idempotency_key=key,
        request_fingerprint=fingerprint,
        fulfilment=fulfilment,
        created_by_staff=by,
        store_payment_mode="" if pay_later else payment_mode,
        pay_later=pay_later,
        offer_removed=remove_offer,
        **vehicle,
    )
    OrderStatusHistory.objects.create(
        order=order,
        from_status="",
        to_status=OrderStatus.PLACED,
        actor=by,
        actor_type=actor_type_for(by),
        note=(
            ("T2s: placed by staff, no rider" if self_order else "T2s: placed by staff, rider")
            + (", pay later" if pay_later else "")
            + (", offer removed" if remove_offer else "")
            + "".join(
                f", {c['sku']} at {c['price']} (was {c['default_price']})" for c in custom_prices
            )
        )[:255],
    )
    # Stock rows in variant-id order; the volume-offer cartons re-checked on the locked stock.
    free_lines = _free_lines_on_locked_stock(order, area.pk, state)
    _create_items(order, state.lines, free_lines, now, state.price_overrides)
    inventory.reserve(order, area.pk, reservation_lines(state.lines, free_lines))
    audit.record(
        by,
        "order.staff_create",
        order,
        {
            "fulfilment": fulfilment,
            "store_payment_mode": order.store_payment_mode,
            "pay_later": pay_later,
            "grand_total": money_str(order.grand_total),
            "new_customer": new_customer,
            "custom_prices": custom_prices,
            "offer_removed": remove_offer,
            "vehicle": any(vehicle.values()),
            "remarks": bool(remarks),
        },
        ip=ip,
    )
    events.emit(events.PLACED, order.pk)
    return order, drop


def complete_self_order(
    by, order_id: int, *, payment_mode: str | None = None, ip: str | None = None
) -> Order:
    """08 T15 (manual orders, §2.2): ops or a store manager (own stores) hands a PACKED no-rider
    order over and takes the payment at the store. In one transaction, under the order row
    lock: DELIVERED through `transition()`, the stock committed exactly as at T9
    (`on_hand -= qty`, `reserved -= qty`, `StockMovement(SALE)`), payment_status COD_COLLECTED
    (no rider cash ledger, no rider earnings, no delivery OTP), `payment_mode` (CASH or UPI,
    optional) corrects how the store was paid, audit log; after commit the invoice, the
    customer's notification (push only with the app) and the board (event `order.delivered`).

    Double-click safe: an order already DELIVERED is returned unchanged (the payment mode of the
    first completion wins; a different `payment_mode` on a repeat is ignored). A RIDER order,
    or one not PACKED: 409 `INVALID_STATE_TRANSITION`. An order outside the user's stores:
    `ValidationError` ("not found")."""
    from apps.core import audit
    from apps.orders.store_ops import actor_type_for, staff_orders

    _require_staff_orders(by)
    if payment_mode and payment_mode not in StorePaymentMode.values:
        raise FormError({"payment_mode": [MSG_SELF_PAYMENT]})
    with transaction.atomic():
        order = (
            staff_orders(by)
            .select_for_update(of=("self",))
            .select_related("store")
            .filter(pk=order_id)
            .first()
        )
        if order is None:
            raise FormError(MSG_NOT_FOUND)
        if order.fulfilment != Fulfilment.SELF:
            raise ApiError(
                ErrorCode.INVALID_STATE_TRANSITION,
                MSG_NOT_SELF,
                details={"status": order.status, "fulfilment": order.fulfilment},
            )
        if order.status == OrderStatus.DELIVERED:
            return order  # a repeat (double click): nothing more to do
        if order.status != OrderStatus.PACKED:
            raise ApiError(
                ErrorCode.INVALID_STATE_TRANSITION, MSG_NOT_PACKED, details={"status": order.status}
            )
        if order.pay_later:
            # Pay later (08 §2.2): handed over; the money is whatever was recorded (DL-88). A
            # payment mode now means "paid the rest at the handover": one payment of it.
            from apps.orders import staff_payments

            mode = payment_mode or ""
            paid_now = bool(mode) and staff_payments.amount_due(order) > 0
            transition(
                order,
                OrderStatus.DELIVERED,
                actor=by,
                actor_type=actor_type_for(by),
                note=(
                    f"T15: completed at the store (pay later, rest paid: {mode})"
                    if paid_now
                    else "T15: completed at the store (pay later)"
                ),
            )
            if paid_now:
                staff_payments.complete_pay_later_at_handover(order, by, mode)
        else:
            mode = payment_mode or order.store_payment_mode or StorePaymentMode.CASH
            changes = {"payment_status": PaymentStatus.COD_COLLECTED, "store_payment_mode": mode}
            transition(
                order,
                OrderStatus.DELIVERED,
                actor=by,
                actor_type=actor_type_for(by),
                note=f"T15: completed at the store ({mode})",
                **changes,
            )
        committed = inventory.commit_reservations(
            order, actor=by, reason=f"Order {order.order_number} completed at the store"
        )
        if not committed and order.items.exists():  # the stock ledger would miss this sale
            logger.warning("Order %s completed with no active stock reservation", order.pk)
        audit.record(
            by,
            "order.complete_self",
            order,
            {
                "status": [OrderStatus.PACKED, OrderStatus.DELIVERED],
                "store_payment_mode": mode,
                "payment_status": order.payment_status,
                "grand_total": money_str(order.grand_total),
            },
            ip=ip,
        )
        events.emit(events.DELIVERED, order.pk)
        from apps.orders.invoices import queue_invoice_on_commit

        queue_invoice_on_commit(order.pk)
    return order


def mark_staff_order_paid(by, order_id: int, *, mode: str, ip: str | None = None) -> Order:
    """08 §2.2 pay later: staff record that a pay-later order was paid in full (`mode` CASH or
    UPI, a record only: no gateway, no rider cash ledger). Since DL-88 (owner decision
    2026-12-11) a thin wrapper of the customer ledger: one `OrderPayment` of the whole amount
    still due (`staff_payments.mark_paid_in_full`), any time before or after delivery; then
    COD_COLLECTED with `store_payment_mode` = `mode` and `paid_later_at`, audit
    `order.mark_paid`. Same permission and store scope as the other staff order actions
    (`orders.create_staff_order`, `staff_orders`): an order of another store is "not found"
    (`ValidationError`). Idempotent: an order already paid (or cancelled) is returned
    unchanged. Not a pay-later order: 409 `INVALID_STATE_TRANSITION`."""
    from apps.orders import staff_payments

    return staff_payments.mark_paid_in_full(by, order_id, mode=mode, ip=ip)


def all_orders(
    user,
    *,
    payment_status: str | None = None,
    source: str | None = None,
    status: str | None = None,
    date_from=None,
    date_to=None,
    q: str | None = None,
):
    """The "All orders" list for the Ops Console: the user's stores' orders (`staff_orders`),
    newest first, annotated with `source` (OrderSource: STAFF when `created_by_staff` is set,
    else APP) and filtered by `payment_status`, `source`, order `status`, the IST placement
    dates `date_from`..`date_to` (inclusive, `date`s; orders never placed fall back to
    `created_at`) and `q` (order number, customer phone or name, contains). Store, customer
    and staff creator are joined."""
    from django.db.models import Case, Q, Value, When
    from django.db.models.functions import Coalesce

    from apps.orders.choices import OrderSource
    from apps.orders.store_ops import staff_orders

    queryset = (
        staff_orders(user)
        .select_related("store", "user", "created_by_staff")
        .annotate(
            source=Case(
                When(created_by_staff__isnull=False, then=Value(OrderSource.STAFF)),
                default=Value(OrderSource.APP),
            ),
            placed_or_created=Coalesce("placed_at", "created_at"),
        )
        .order_by("-created_at", "-pk")
    )
    if payment_status:
        queryset = queryset.filter(payment_status=payment_status)
    if source == OrderSource.STAFF:
        queryset = queryset.filter(created_by_staff__isnull=False)
    elif source == OrderSource.APP:
        queryset = queryset.filter(created_by_staff__isnull=True)
    if status:
        queryset = queryset.filter(status=status)
    tz = ZoneInfo(settings.STORE_TIME_ZONE)
    if date_from:
        start = datetime(date_from.year, date_from.month, date_from.day, tzinfo=tz)
        queryset = queryset.filter(placed_or_created__gte=start)
    if date_to:
        end = datetime(date_to.year, date_to.month, date_to.day, tzinfo=tz) + timedelta(days=1)
        queryset = queryset.filter(placed_or_created__lt=end)
    term = (q or "").strip()
    if term:
        queryset = queryset.filter(
            Q(order_number__icontains=term)
            | Q(user__phone__icontains=term)
            | Q(user__name__icontains=term)
        )
    return queryset
