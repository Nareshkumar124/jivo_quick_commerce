"""Orders admin CSV / Excel export resource (QA BUG-0011)."""

from import_export import fields as export_fields
from import_export import resources

from apps.ops_console.pii import (
    mask_phone,
)
from apps.orders.models import Order


class OrderResource(resources.ModelResource):
    """Orders export (05 §2 "export CSV", BUG-0011). Built per request with the viewer's PII
    level: full-PII roles get the customer's phone and the delivery locality; everyone else the
    masked phone and no address. Money is written as stored, two decimals."""

    order = export_fields.Field(column_name="order_number", attribute="order_number")
    placed = export_fields.Field(column_name="placed_at_ist")
    store_code = export_fields.Field(column_name="store")
    customer_name = export_fields.Field(column_name="customer_name")
    customer_phone = export_fields.Field(column_name="customer_phone")
    delivery_area = export_fields.Field(column_name="delivery_area")
    status_label = export_fields.Field(column_name="status", attribute="status")
    method = export_fields.Field(column_name="payment_method", attribute="payment_method")
    payment = export_fields.Field(column_name="payment_status", attribute="payment_status")
    coupon = export_fields.Field(column_name="coupon_code", attribute="coupon_code")
    item_total = export_fields.Field(column_name="item_total", attribute="item_total")
    coupon_discount = export_fields.Field(
        column_name="coupon_discount", attribute="coupon_discount"
    )
    delivery_fee = export_fields.Field(column_name="delivery_fee", attribute="delivery_fee")
    small_cart_fee = export_fields.Field(column_name="small_cart_fee", attribute="small_cart_fee")
    handling_fee = export_fields.Field(column_name="handling_fee", attribute="handling_fee")
    tip = export_fields.Field(column_name="tip", attribute="tip")
    grand_total = export_fields.Field(column_name="grand_total", attribute="grand_total")
    amount_refunded = export_fields.Field(
        column_name="amount_refunded", attribute="amount_refunded"
    )

    MONEY = (
        "item_total",
        "coupon_discount",
        "delivery_fee",
        "small_cart_fee",
        "handling_fee",
        "tip",
        "grand_total",
        "amount_refunded",
    )

    class Meta:
        model = Order
        # import-export 4 applies this list to declared fields too: name every column.
        fields = (
            "order",
            "placed",
            "store_code",
            "customer_name",
            "customer_phone",
            "delivery_area",
            "status_label",
            "method",
            "payment",
            "coupon",
            "item_total",
            "coupon_discount",
            "delivery_fee",
            "small_cart_fee",
            "handling_fee",
            "tip",
            "grand_total",
            "amount_refunded",
        )

    def __init__(self, *args, full_pii: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.full_pii = full_pii

    def get_export_order(self):
        return (
            "order",
            "placed",
            "store_code",
            "customer_name",
            "customer_phone",
            "delivery_area",
            "status_label",
            "method",
            "payment",
            "coupon",
            *self.MONEY,
        )

    def dehydrate_placed(self, order) -> str:
        from django.utils import timezone

        from apps.ops_console.dates import DISPLAY_TZ

        moment = order.placed_at or order.created_at
        return timezone.localtime(moment, DISPLAY_TZ).strftime("%Y-%m-%d %H:%M")

    def dehydrate_store_code(self, order) -> str:
        return order.store.code

    def dehydrate_customer_name(self, order) -> str:
        return (order.user.name or "").strip()

    def dehydrate_customer_phone(self, order) -> str:

        phone = order.user.phone or ""
        return phone if self.full_pii else mask_phone(phone)

    def dehydrate_delivery_area(self, order) -> str:
        if not self.full_pii:
            return ""
        snapshot = order.address_snapshot if isinstance(order.address_snapshot, dict) else {}
        parts = (snapshot.get(key) for key in ("area", "city", "pincode"))
        return ", ".join(str(part) for part in parts if part)

    def export_field(self, field, instance, **kwargs):
        value = super().export_field(field, instance, **kwargs)
        if field.column_name in self.MONEY:
            amount = getattr(instance, field.column_name)
            return f"{amount:.2f}" if amount is not None else ""
        return value
