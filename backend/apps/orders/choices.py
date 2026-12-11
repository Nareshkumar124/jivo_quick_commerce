"""Order enums (07 §2.6, 08 §1). Published in the OpenAPI contract (ENUM_NAME_OVERRIDES)."""

from django.db import models


class OrderStatus(models.TextChoices):
    """08 §1. Labels are the customer-facing texts; the apps map statuses to their own text."""

    PAYMENT_PENDING = "PAYMENT_PENDING", "Completing payment…"
    PLACED = "PLACED", "Order placed"
    ACCEPTED = "ACCEPTED", "Order confirmed"
    PACKING = "PACKING", "Packing your order"
    PACKED = "PACKED", "Packed, rider on the way to store"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY", "On the way"
    DELIVERED = "DELIVERED", "Delivered"
    CANCELLED = "CANCELLED", "Cancelled"
    PAYMENT_FAILED = "PAYMENT_FAILED", "Payment failed"
    DELIVERY_FAILED = "DELIVERY_FAILED", "Delivery unsuccessful"
    RETURNED = "RETURNED", "Delivery unsuccessful"


# 08 §1 "Terminal?" column. Everything else is active (`GET /orders/?status=active`).
TERMINAL_STATUSES = frozenset(
    {
        OrderStatus.DELIVERED,
        OrderStatus.CANCELLED,
        OrderStatus.PAYMENT_FAILED,
        OrderStatus.RETURNED,
    }
)
ACTIVE_STATUSES = frozenset(set(OrderStatus) - TERMINAL_STATUSES)


class FreeSource(models.TextChoices):
    """Why a line is free (ADR 0002): the volume offer (1 free carton for every N paid) or a
    free-carton reward the customer applied."""

    VOLUME_OFFER = "VOLUME_OFFER", "Volume offer"
    REWARD = "REWARD", "Reward"


class PaymentMethod(models.TextChoices):
    ONLINE = "ONLINE", "Pay online"
    COD = "COD", "Cash on delivery"


class Fulfilment(models.TextChoices):
    """08 §2.2 (manual orders, 2026-12-05): who takes the order to the customer. Every app order
    is RIDER; only an order placed by staff from the Ops Console can be SELF."""

    RIDER = "RIDER", "Rider delivery"
    SELF = "SELF", "No rider (store hands it over)"


class StorePaymentMode(models.TextChoices):
    """08 §2.2: how a SELF order was paid at the store. A record only: UPI at the store has no
    gateway or QR behind it. `payment_method` stays COD (paid at handover)."""

    CASH = "CASH", "Cash"
    UPI = "UPI", "UPI at the store"


class PaymentStatus(models.TextChoices):
    """07 §2.6 `payment_status`."""

    PENDING = "PENDING", "Awaiting payment"
    PAID = "PAID", "Paid"
    FAILED = "FAILED", "Not paid"
    REFUND_PENDING = "REFUND_PENDING", "Refund in progress"
    REFUNDED = "REFUNDED", "Refunded"
    PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED", "Partially refunded"
    COD_PENDING = "COD_PENDING", "Pay on delivery"
    COD_COLLECTED = "COD_COLLECTED", "Paid on delivery"
    # 08 §2.2 (staff "pay later", owner decision 2026-12-10): a staff-made order handed over
    # without money; COD_COLLECTED once staff mark it paid. Never sent to the apps (see
    # `app_payment_status`): the customer and rider apps see COD_PENDING.
    PAYMENT_PENDING = "PAYMENT_PENDING", "Payment pending"
    # 08 §2.2 (customer ledger, owner decision 2026-12-11, DL-88): a pay-later order with some
    # payments recorded but money still due. Staff-only like PAYMENT_PENDING (apps: COD_PENDING).
    PARTIALLY_PAID = "PARTIALLY_PAID", "Partly paid"


# The staff-only "money still owed" statuses of a pay-later order (never sent to the apps).
STAFF_DUE_STATUSES = frozenset({PaymentStatus.PAYMENT_PENDING, PaymentStatus.PARTIALLY_PAID})


class AppPaymentStatus(models.TextChoices):
    """The `payment_status` values the customer/rider API and sockets publish
    (`PaymentStatusEnum`): every `PaymentStatus` except the staff-only PAYMENT_PENDING and
    PARTIALLY_PAID, so the apps' generated enums never meet an unknown value."""

    PENDING = "PENDING", "Awaiting payment"
    PAID = "PAID", "Paid"
    FAILED = "FAILED", "Not paid"
    REFUND_PENDING = "REFUND_PENDING", "Refund in progress"
    REFUNDED = "REFUNDED", "Refunded"
    PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED", "Partially refunded"
    COD_PENDING = "COD_PENDING", "Pay on delivery"
    COD_COLLECTED = "COD_COLLECTED", "Paid on delivery"


def app_payment_status(value: str) -> str:
    """`Order.payment_status` as the apps see it: the staff-only PAYMENT_PENDING and
    PARTIALLY_PAID (pay later) -> COD_PENDING."""
    return AppPaymentStatus.COD_PENDING if value in STAFF_DUE_STATUSES else value


class StaffPaymentOption(models.TextChoices):
    """08 §2.2: how a staff-made order will be paid (the form's choice, not stored as such).
    CASH / UPI: SELF only, recorded in `store_payment_mode`. PAY_LATER: SELF or RIDER, the order
    is `pay_later` with payment_status PAYMENT_PENDING until `mark_staff_order_paid()`."""

    CASH = "CASH", "Cash"
    UPI = "UPI", "UPI at the store"
    PAY_LATER = "PAY_LATER", "Pay later"


class StaffPaymentMethod(models.TextChoices):
    """08 §2.2 (owner decision 2026-12-11): how a customer paid a staff pay-later order (a record
    only: no gateway). `OrderPayment.method`."""

    CASH = "CASH", "Cash"
    UPI = "UPI", "UPI"
    BANK_TRANSFER = "BANK_TRANSFER", "Bank transfer (NEFT/IMPS)"
    CHEQUE = "CHEQUE", "Cheque"


class OrderPaymentKind(models.TextChoices):
    """`OrderPayment.kind` (08 §2.2): PAYMENT = money received; REVERSAL = a recorded payment
    cancelled as a mistake (points at it); REFUND = money handed back to the customer (only the
    part received above what is due, e.g. after a cancellation)."""

    PAYMENT = "PAYMENT", "Payment"
    REVERSAL = "REVERSAL", "Reversal"
    REFUND = "REFUND", "Refund"


class OrderSource(models.TextChoices):
    """Where an order came from (derived from `created_by_staff`, for the staff order lists)."""

    APP = "APP", "Customer app"
    STAFF = "STAFF", "Made by staff"


class OrderListStatus(models.TextChoices):
    """The `status` filter of `GET /orders/`."""

    ACTIVE = "active", "Active (not finished yet)"
    PAST = "past", "Past (delivered, cancelled, failed or returned)"


class CancelReason(models.TextChoices):
    """Customer cancellation reasons (03 §2.10 reason picker)."""

    CHANGE_PAYMENT_METHOD = "CHANGE_PAYMENT_METHOD", "I want to pay another way"
    PAYMENT_PROBLEM = "PAYMENT_PROBLEM", "The payment did not work"
    ORDERED_BY_MISTAKE = "ORDERED_BY_MISTAKE", "I ordered by mistake"
    CHANGED_MIND = "CHANGED_MIND", "I changed my mind"
    DELIVERY_TOO_SLOW = "DELIVERY_TOO_SLOW", "Delivery is taking too long"
    OTHER = "OTHER", "Other"


class ActorType(models.TextChoices):
    """Who made a state change (07 §2.6 `OrderStatusHistory.actor_type`, `cancelled_by_type`)."""

    CUSTOMER = "customer", "Customer"
    STORE = "store", "Store staff"
    RIDER = "rider", "Rider"
    OPS = "ops", "Ops / support"
    SYSTEM = "system", "System"


class StaffCancelReason(models.TextChoices):
    """Phase 4 (08 T12): why the store, ops or support cancelled an order (reason required)."""

    ITEMS_UNAVAILABLE = "ITEMS_UNAVAILABLE", "Items are not available at the store"
    STORE_CLOSING = "STORE_CLOSING", "The store had to close"
    ADDRESS_ISSUE = "ADDRESS_ISSUE", "We could not deliver to this address"
    CUSTOMER_REQUEST = "CUSTOMER_REQUEST", "Cancelled at your request"
    SUSPECTED_FRAUD = "SUSPECTED_FRAUD", "The order could not be verified"
    NO_RIDER = "NO_RIDER", "No delivery partner was available"
    OTHER_STAFF = "OTHER_STAFF", "Cancelled by the store"


class OrderCancelReason(models.TextChoices):
    """Every cancellation reason an order can carry (`Order.cancellation.reason`): the customer's
    (`CancelReason`), the staff's (`StaffCancelReason`) and the system's."""

    CHANGE_PAYMENT_METHOD = (
        CancelReason.CHANGE_PAYMENT_METHOD.value,
        CancelReason.CHANGE_PAYMENT_METHOD.label,
    )
    PAYMENT_PROBLEM = CancelReason.PAYMENT_PROBLEM.value, CancelReason.PAYMENT_PROBLEM.label
    ORDERED_BY_MISTAKE = (
        CancelReason.ORDERED_BY_MISTAKE.value,
        CancelReason.ORDERED_BY_MISTAKE.label,
    )
    CHANGED_MIND = CancelReason.CHANGED_MIND.value, CancelReason.CHANGED_MIND.label
    DELIVERY_TOO_SLOW = CancelReason.DELIVERY_TOO_SLOW.value, CancelReason.DELIVERY_TOO_SLOW.label
    OTHER = CancelReason.OTHER.value, CancelReason.OTHER.label
    ITEMS_UNAVAILABLE = (
        StaffCancelReason.ITEMS_UNAVAILABLE.value,
        StaffCancelReason.ITEMS_UNAVAILABLE.label,
    )
    STORE_CLOSING = StaffCancelReason.STORE_CLOSING.value, StaffCancelReason.STORE_CLOSING.label
    ADDRESS_ISSUE = StaffCancelReason.ADDRESS_ISSUE.value, StaffCancelReason.ADDRESS_ISSUE.label
    CUSTOMER_REQUEST = (
        StaffCancelReason.CUSTOMER_REQUEST.value,
        StaffCancelReason.CUSTOMER_REQUEST.label,
    )
    SUSPECTED_FRAUD = (
        StaffCancelReason.SUSPECTED_FRAUD.value,
        StaffCancelReason.SUSPECTED_FRAUD.label,
    )
    NO_RIDER = StaffCancelReason.NO_RIDER.value, StaffCancelReason.NO_RIDER.label
    OTHER_STAFF = StaffCancelReason.OTHER_STAFF.value, StaffCancelReason.OTHER_STAFF.label


class OrderRefundReason(models.TextChoices):
    """Why money went back to the customer (`Order.refunds[].reason`), grouped for display."""

    ORDER_CANCELLED = "ORDER_CANCELLED", "Order cancelled"
    ITEMS_UNAVAILABLE = "ITEMS_UNAVAILABLE", "Items not available"
    DELIVERY_FAILED = "DELIVERY_FAILED", "Delivery unsuccessful"
    PAYMENT_ISSUE = "PAYMENT_ISSUE", "Extra or late payment returned"
    GOODWILL = "GOODWILL", "Refund from customer support"


class OrderRefundStatus(models.TextChoices):
    """A refund as the customer sees it. A refund the gateway refused is retried by ops, so it
    stays PENDING for the customer."""

    PENDING = "PENDING", "Refund in progress"
    PROCESSED = "PROCESSED", "Refunded"


class ReorderIssueReason(models.TextChoices):
    """Why a line of a past order could not be put back in the cart in full."""

    OUT_OF_STOCK = "OUT_OF_STOCK", "Out of stock"
    LIMITED_STOCK = "LIMITED_STOCK", "Only part of the quantity is available"
    NOT_AVAILABLE = "NOT_AVAILABLE", "No longer sold at this store"
    MIN_QTY_REQUIRED = "MIN_QTY_REQUIRED", "Fewer units than the minimum per order"


# 08 §1 order of the store's work: the customer may cancel up to `CUSTOMER_CANCEL_UNTIL`.
STORE_FLOW = (
    OrderStatus.PLACED,
    OrderStatus.ACCEPTED,
    OrderStatus.PACKING,
    OrderStatus.PACKED,
)


def customer_cancellable() -> frozenset[str]:
    """08 §7: PAYMENT_PENDING plus the store states up to the setting `CUSTOMER_CANCEL_UNTIL`
    (default ACCEPTED). T11 covers PLACED/ACCEPTED only, so a later setting is capped there."""
    from django.conf import settings

    until = getattr(settings, "CUSTOMER_CANCEL_UNTIL", OrderStatus.ACCEPTED)
    allowed = {OrderStatus.PAYMENT_PENDING}
    for status in (OrderStatus.PLACED, OrderStatus.ACCEPTED):
        allowed.add(status)
        if status == until:
            break
    return frozenset(allowed)


class RatingTarget(models.TextChoices):
    """07 §2.6 `Rating.target`: one rating row per order and target."""

    ORDER = "ORDER", "Order"
    RIDER = "RIDER", "Rider"


class RatingTag(models.TextChoices):
    """Rating tags (03 §2.9; the customer app's proposed codes). The rider tags go on the rider's
    rating, the others on the order's."""

    ON_TIME = "ON_TIME", "On time"
    WELL_PACKED = "WELL_PACKED", "Well packed"
    FRESH_PRODUCTS = "FRESH_PRODUCTS", "Fresh products"
    POLITE_RIDER = "POLITE_RIDER", "Polite rider"
    LATE_DELIVERY = "LATE_DELIVERY", "Late delivery"
    DAMAGED_ITEMS = "DAMAGED_ITEMS", "Damaged items"
    MISSING_ITEMS = "MISSING_ITEMS", "Missing items"
    RUDE_RIDER = "RUDE_RIDER", "Rude rider"


# Rider-only tags: stored on the RIDER row only, and need rider_stars.
RIDER_RATING_TAGS = frozenset({RatingTag.POLITE_RIDER, RatingTag.RUDE_RIDER})
# Tags about the delivery as a whole: stored on the ORDER row and copied to the RIDER row when
# the rider is rated (the rider app's tags: ON_TIME, POLITE_RIDER, LATE_DELIVERY, RUDE_RIDER).
SHARED_RATING_TAGS = frozenset({RatingTag.ON_TIME, RatingTag.LATE_DELIVERY})
