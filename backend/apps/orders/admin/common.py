"""Orders admin: shared constants and PII helpers (see `apps.orders.admin`)."""

from datetime import timedelta

from django.db.models import BooleanField, Value

from apps.ops_console.pii import (
    can_view_full_phone,
)
from apps.orders.choices import (
    OrderStatus,
)

# 08 §6.2, in the order the customer's bill shows them.
BILL_ROWS = (
    ("mrp_total", "MRP total"),
    ("item_total", "Item total (selling prices)"),
    ("product_discount", "Product discount (MRP total less item total)"),
    ("coupon_discount", "Coupon discount"),
    ("delivery_fee", "Delivery fee"),
    ("small_cart_fee", "Small-cart fee"),
    ("handling_fee", "Handling fee"),
    ("tip", "Rider tip"),
    ("grand_total", "Grand total (amount payable)"),
    ("amount_refunded", "Amount refunded so far"),
)

FREE_VALUE_LABEL = "Free cartons (MRP value, not charged)"

# 08 §8: the promised delivery time can change before rider pickup (`store_ops.set_eta`).
ETA_CHANGEABLE = frozenset(
    {OrderStatus.PLACED, OrderStatus.ACCEPTED, OrderStatus.PACKING, OrderStatus.PACKED}
)
ETA_SHIFTS = {
    "-60": timedelta(hours=-1),
    "60": timedelta(hours=1),
    "1440": timedelta(days=1),
}

# The "Complete order" choice for a pay-later order handed over without money.
NOT_PAID_YET = ""


FULL_SEARCH = ("user__phone", "address_snapshot__receiver_phone")
BASIC_SEARCH = ("order_number", "coupon_code")


def with_pii_flag(queryset, user):
    """List columns and inline cells do not receive the request: the PII decision travels on
    each row instead."""
    return queryset.annotate(full_pii=Value(can_view_full_phone(user), output_field=BooleanField()))


def _full(obj) -> bool:
    return bool(getattr(obj, "full_pii", False))


HIDDEN_NOTE = "(customer's note, hidden for your role)"


def customer_text(text: str, *, by_customer: bool, full: bool) -> str:
    """Free text a customer wrote (a cancel note, a timeline note) may hold a phone number or an
    address: full-PII roles only. Notes by staff, riders or the system are shown to everyone."""
    text = (text or "").strip()
    if not text:
        return "-"
    return text if full or not by_customer else HIDDEN_NOTE
