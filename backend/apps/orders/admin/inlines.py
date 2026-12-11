"""Orders admin read-only inlines: lines, payments, refunds, timeline."""

from unfold.admin import TabularInline
from unfold.decorators import display

from apps.ops_console import status
from apps.ops_console.money import inr
from apps.ops_console.pii import (
    person_label,
)
from apps.orders.admin.common import (
    _full,
    customer_text,
    with_pii_flag,
)
from apps.orders.choices import (
    ActorType,
)
from apps.orders.models import OrderItem, OrderStatusHistory
from apps.payments.models import Payment, Refund


class ReadOnlyInline(TabularInline):
    extra = 0
    can_delete = False
    show_change_link = False

    def has_add_permission(self, request, obj=None) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


class OrderItemInline(ReadOnlyInline):
    model = OrderItem
    fields = (
        "product_name",
        "variant_name",
        "free_badge",
        "sku",
        "hsn_code",
        "gst_rate",
        "mrp_inr",
        "price_inr",
        "custom_price_note",
        "quantity",
        "quantity_unavailable",
        "line_total_inr",
    )
    readonly_fields = fields
    verbose_name_plural = "Items (names and prices as ordered; free cartons at ₹0)"

    @display(description="Free", label=status.label_tones(status.FREE_SOURCE))
    def free_badge(self, obj) -> str:
        """ADR 0002: a free carton, by source. Paid lines show "-"."""
        if not obj.is_free:
            return "-"
        return status.badge_for(status.FREE_SOURCE, obj.free_source).label

    @display(description="MRP")
    def mrp_inr(self, obj) -> str:
        return inr(obj.mrp)

    @display(description="Selling price")
    def price_inr(self, obj) -> str:
        return inr(obj.selling_price)

    @display(description="Line total")
    def line_total_inr(self, obj) -> str:
        return inr(obj.line_total)

    @display(description="Custom price")
    def custom_price_note(self, obj) -> str:
        """08 §2.2: a staff-set unit price, with the normal price it replaced."""
        if not getattr(obj, "price_overridden", False):
            return "-"
        return f"Custom price (normal {inr(obj.default_price)})"


class PaymentInline(ReadOnlyInline):
    """Visible with `payments.view_payment` only (Django checks the inline model's permission)."""

    model = Payment
    fields = (
        "created_at",
        "gateway",
        "method",
        "status_badge",
        "amount_inr",
        "gateway_order_id",
        "gateway_payment_id",
        "captured_at",
        "error",
    )
    readonly_fields = fields
    ordering = ("created_at", "id")
    verbose_name_plural = "Payment attempts"

    @display(description="Status", label=status.label_tones(status.PAYMENT))
    def status_badge(self, obj) -> str:
        return status.badge_for(status.PAYMENT, obj.status).label

    @display(description="Amount")
    def amount_inr(self, obj) -> str:
        return inr(obj.amount)

    @display(description="Error")
    def error(self, obj) -> str:
        return " ".join(part for part in (obj.error_code, obj.error_description) if part) or "-"


class RefundInline(ReadOnlyInline):
    """Visible with `payments.view_refund` only."""

    model = Refund
    fk_name = "order"
    fields = (
        "created_at",
        "amount_inr",
        "status_badge",
        "reason",
        "gateway_refund_id",
        "initiated",
        "processed_at",
    )
    readonly_fields = fields
    ordering = ("created_at", "id")
    verbose_name_plural = "Refunds"

    def get_queryset(self, request):
        return with_pii_flag(super().get_queryset(request), request.user).select_related(
            "initiated_by"
        )

    @display(description="Amount")
    def amount_inr(self, obj) -> str:
        return inr(obj.amount)

    @display(description="Status", label=status.label_tones(status.REFUND))
    def status_badge(self, obj) -> str:
        return status.badge_for(status.REFUND, obj.status).label

    @display(description="Initiated by")
    def initiated(self, obj) -> str:
        if obj.initiated_by_id is None:
            return "Automatic"
        return person_label(obj.initiated_by, full=_full(obj))


class StatusHistoryInline(ReadOnlyInline):
    model = OrderStatusHistory
    fields = (
        "created_at",
        "from_badge",
        "to_badge",
        "actor_type",
        "actor_display",
        "note_display",
    )
    readonly_fields = fields
    ordering = ("created_at", "id")
    verbose_name_plural = "Status history (timeline)"

    def get_queryset(self, request):
        return with_pii_flag(super().get_queryset(request), request.user).select_related("actor")

    @display(description="From", label=status.label_tones(status.ORDER))
    def from_badge(self, obj) -> str:
        return status.badge_for(status.ORDER, obj.from_status).label if obj.from_status else "-"

    @display(description="To", label=status.label_tones(status.ORDER))
    def to_badge(self, obj) -> str:
        return status.badge_for(status.ORDER, obj.to_status).label

    @display(description="By")
    def actor_display(self, obj) -> str:
        return person_label(obj.actor, full=_full(obj)) if obj.actor_id else "-"

    @display(description="Note")
    def note_display(self, obj) -> str:
        by_customer = obj.actor_type == ActorType.CUSTOMER
        return customer_text(obj.note, by_customer=by_customer, full=_full(obj))
