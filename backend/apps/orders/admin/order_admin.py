"""Orders admin: `OrderAdmin` (registered here)."""

from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from import_export.admin import ExportMixin
from unfold.admin import ModelAdmin
from unfold.contrib.import_export.forms import ExportForm
from unfold.decorators import display

from apps.ops_console import status
from apps.ops_console.admin_support import ImportExportPermissionsMixin
from apps.ops_console.dates import ist_when
from apps.ops_console.money import inr
from apps.ops_console.pii import (
    address_lines,
    can_view_full_phone,
    customer_label,
    mask_phone,
    order_note,
    person_label,
)
from apps.ops_console.scoping import ScopedStoreFilter, StoreScopedAdminMixin
from apps.orders.admin.actions import OrderDetailActionsMixin
from apps.orders.admin.common import (
    BASIC_SEARCH,
    BILL_ROWS,
    FREE_VALUE_LABEL,
    FULL_SEARCH,
    _full,
    customer_text,
    with_pii_flag,
)
from apps.orders.admin.filters import (
    CustomerFilter,
    OrderDateFilter,
)
from apps.orders.admin.inlines import (
    OrderItemInline,
    PaymentInline,
    RefundInline,
    StatusHistoryInline,
)
from apps.orders.admin.resources import (
    OrderResource,
)
from apps.orders.choices import (
    ActorType,
)
from apps.orders.models import Order
from apps.orders.presenters import free_items_value


@admin.register(Order)
class OrderAdmin(
    OrderDetailActionsMixin,
    StoreScopedAdminMixin,
    ImportExportPermissionsMixin,
    ExportMixin,
    ModelAdmin,
):
    list_display = (
        "order_number",
        "created_at",
        "store_code",
        "customer_short",
        "status_badge",
        "fulfilment_badge",
        "payment_method",
        "payment_badge",
        "total",
    )
    list_display_links = ("order_number",)
    list_filter = (
        "status",
        "fulfilment",
        ScopedStoreFilter,
        "payment_method",
        "payment_status",
        ("created_at", OrderDateFilter),
        CustomerFilter,
    )
    list_select_related = ("store", "user", "created_by_staff")
    search_help_text = (
        "Order number or coupon code; customer phone (any part) for roles that see phones"
    )
    ordering = ("-created_at", "-id")
    list_per_page = 50
    show_full_result_count = False
    inlines = [OrderItemInline, PaymentInline, RefundInline, StatusHistoryInline]
    actions_detail = [
        "change_delivery_time",
        "complete_order",
        "switch_no_rider",
        "record_payment",
        "mark_paid",
        "issue_refund",
    ]
    resource_classes = [OrderResource]
    export_form_class = ExportForm
    fieldsets = (
        (
            "Order",
            {
                "fields": (
                    "order_number",
                    "status_badge",
                    "fulfilment_badge",
                    "placed_by_staff",
                    "store_label",
                    "created_at",
                    "placed_at",
                    "promised_delivery",
                    "payment_expires_at",
                )
            },
        ),
        (
            "Customer and delivery",
            {"fields": ("customer", "delivery_address", "delivery_instructions")},
        ),
        (
            "Payment",
            {
                "fields": (
                    "payment_method",
                    "payment_badge",
                    "pay_later_note",
                    "offer_note",
                    "store_payment",
                    "coupon_used",
                )
            },
        ),
        (
            "Vehicle (optional, staff orders)",
            {"fields": ("vehicle_number", "driver_name", "driver_phone_display")},
        ),
        ("Bill (as charged at placement)", {"fields": ("bill",)}),
        (
            "Timeline",
            {
                "fields": (
                    "accepted_at",
                    "packing_started_at",
                    "packed_at",
                    "picked_up_at",
                    "delivered_at",
                    "cancelled_at",
                    "payment_failed_at",
                    "delivery_failed_at",
                    "returned_at",
                )
            },
        ),
        (
            "Cancellation",
            {"fields": ("cancel_reason", "cancelled_by_type", "cancellation_note")},
        ),
        ("App", {"fields": ("client_app_version", "client_platform")}),
    )

    def get_queryset(self, request):
        return with_pii_flag(super().get_queryset(request), request.user)

    # ---------------------------------------------------------------- export (BUG-0011)

    def get_export_queryset(self, request):
        # The changelist's queryset (store-scoped, filtered, searched) with what the rows need.
        return super().get_export_queryset(request).select_related("store", "user")

    def get_data_for_export(self, request, queryset, **kwargs):
        """At most `ORDERS_EXPORT_MAX_ROWS` rows per file (oldest dropped: the list's newest-first
        order); every export is audited (`orders.export`: rows, cap, PII level)."""
        from django.conf import settings

        from apps.core import audit
        from apps.core.net import client_ip

        cap = int(getattr(settings, "ORDERS_EXPORT_MAX_ROWS", 5000))
        rows = queryset.count()
        capped = rows > cap
        if capped:
            queryset = queryset[:cap]
            self.message_user(
                request,
                f"The export has the newest {cap} of {rows} orders. "
                "Narrow the filters for the rest.",
                messages.WARNING,
            )
        audit.record(
            request.user,
            "orders.export",
            ("orders.order", "list"),
            {
                "rows": min(rows, cap),
                "matched": rows,
                "capped": capped,
                "full_pii": can_view_full_phone(request.user),
            },
            ip=client_ip(request),
        )
        return super().get_data_for_export(request, queryset, **kwargs)

    def get_export_resource_kwargs(self, request, **kwargs):
        kwargs = super().get_export_resource_kwargs(request, **kwargs)
        kwargs["full_pii"] = can_view_full_phone(request.user)
        return kwargs

    def get_search_fields(self, request):
        if can_view_full_phone(request.user):
            return (*BASIC_SEARCH, *FULL_SEARCH)
        return BASIC_SEARCH  # masked roles must not probe phones digit by digit

    def get_fieldsets(self, request, obj=None):
        """The "Remarks" row only when the order has some (staff remarks or a customer's note)."""
        if obj is None or not order_note(obj):
            return self.fieldsets
        return tuple(
            (title, {**options, "fields": (*options["fields"], "remarks")})
            if title == "Customer and delivery"
            else (title, options)
            for title, options in self.fieldsets
        )

    def get_readonly_fields(self, request, obj=None):
        names = [name for _title, options in self.fieldsets for name in options["fields"]]
        return [*names, "remarks"]

    # Read-only in Phase 3 for everyone: state changes only through the order services (P4).
    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False

    def get_actions(self, request):
        return {}

    # ---------------------------------------------------------------- list columns

    @display(description="Store", ordering="store__code")
    def store_code(self, obj) -> str:
        return obj.store.code

    @display(description="Customer")
    def customer_short(self, obj) -> str:
        return customer_label(obj.user, full=_full(obj))

    @display(description="Status", ordering="status", label=status.label_tones(status.ORDER))
    def status_badge(self, obj) -> str:
        return status.badge_for(status.ORDER, obj.status).label

    @display(
        description="Payment",
        ordering="payment_status",
        label=status.label_tones(status.ORDER_PAYMENT),
    )
    def payment_badge(self, obj) -> str:
        return status.badge_for(status.ORDER_PAYMENT, obj.payment_status).label

    @display(
        description="Fulfilment", ordering="fulfilment", label=status.label_tones(status.FULFILMENT)
    )
    def fulfilment_badge(self, obj) -> str:
        return status.badge_for(status.FULFILMENT, obj.fulfilment).label

    @display(description="Grand total", ordering="grand_total")
    def total(self, obj) -> str:
        return inr(obj.grand_total)

    # ---------------------------------------------------------------- detail

    @display(description="Promised delivery (IST)")
    def promised_delivery(self, obj) -> str:
        """08 §8: date and time (it can be a day away); "Change delivery time" edits it."""
        return ist_when(obj.eta_at) or "-"

    @display(description="Store")
    def store_label(self, obj) -> str:
        return f"{obj.store.code} {obj.store.name}"

    @display(description="Placed by staff")
    def placed_by_staff(self, obj) -> str:
        if obj.created_by_staff_id is None:
            return "-"  # placed by the customer in the app
        return person_label(obj.created_by_staff, full=_full(obj))

    @display(description="Paid at the store by")
    def store_payment(self, obj) -> str:
        if not obj.store_payment_mode:
            return "Not paid yet" if obj.pay_later and not obj.paid_later_at else "-"
        return status.badge_for(status.STORE_PAYMENT, obj.store_payment_mode).label

    @display(description="Pay later")
    def pay_later_note(self, obj) -> str:
        """08 §2.2: a staff order handed over without money: received / due (DL-88, from the
        service helpers), "needs settlement", when it was paid in full, and the payments page."""
        from apps.orders import staff_payments

        if not obj.pay_later:
            return "-"
        due = staff_payments.amount_due(obj)
        parts = [f"Yes. Received {inr(obj.amount_received)}, due {inr(due)}"]
        if obj.paid_later_at and not due:
            parts.append(f"paid in full {ist_when(obj.paid_later_at)}")
        note = ". ".join(parts) + "."
        warning = ""
        if staff_payments.needs_settlement(obj):
            warning = mark_safe(
                ' <strong class="text-red-600 dark:text-red-400" data-testid="needs-settlement">'
                "Needs settlement: money received on an order that owes less. Record a refund."
                "</strong>"
            )
        return format_html(
            '{}{} <a class="text-primary-600 dark:text-primary-500" href="{}"'
            ' data-testid="payments-link">Payments</a>',
            note,
            warning,
            reverse("ops:order-payments", args=[obj.pk]),
        )

    @display(description="Offer")
    def offer_note(self, obj) -> str:
        """08 §2.2: staff removed the offer (no free cartons) when placing the order."""
        return "Offer removed" if obj.offer_removed else "-"

    @display(description="Driver mobile")
    def driver_phone_display(self, obj) -> str:
        """A driver's phone: masked for roles without full customer details."""
        if not obj.driver_phone:
            return "-"
        return obj.driver_phone if _full(obj) else mask_phone(obj.driver_phone)

    @display(description="Customer")
    def customer(self, obj) -> str:
        text = customer_label(obj.user, full=_full(obj))
        if not _full(obj):
            return text
        if obj.user.cod_blocked:
            text += " (cash on delivery blocked)"
        url = reverse("admin:accounts_customer_change", args=[obj.user_id])
        return format_html(
            '<a class="text-primary-600 dark:text-primary-500" href="{}">{}</a>', url, text
        )

    @display(description="Delivery address")
    def delivery_address(self, obj) -> str:
        lines = address_lines(obj.address_snapshot, full=_full(obj))
        if not lines:
            return "-"
        return format_html_join(mark_safe("<br>"), "{}", ((line,) for line in lines))

    @display(description="Delivery instructions")
    def delivery_instructions(self, obj) -> str:
        data = obj.instructions if isinstance(obj.instructions, dict) else {}
        chips = [str(chip) for chip in data.get("chips") or [] if chip]
        return ", ".join(chips) or "-"

    @display(description="Remarks")
    def remarks(self, obj) -> str:
        """`instructions.note`: the remarks staff typed on the New order form, or the customer's
        note. A customer's free text may hold a phone number or a gate code: full-PII roles
        only; staff remarks are shown to everyone."""
        text = customer_text(
            order_note(obj), by_customer=obj.created_by_staff_id is None, full=_full(obj)
        )
        return format_html(
            '<span class="whitespace-pre-line" data-testid="order-remarks-display">{}</span>',
            text,
        )

    @display(description="Cancel note")
    def cancellation_note(self, obj) -> str:
        by_customer = obj.cancelled_by_type == ActorType.CUSTOMER
        return customer_text(obj.cancel_note, by_customer=by_customer, full=_full(obj))

    @display(description="Coupon")
    def coupon_used(self, obj) -> str:
        return obj.coupon_code or "-"

    @display(description="Bill")
    def bill(self, obj) -> str:
        rows = []
        for name, label in BILL_ROWS:
            if name == "coupon_discount" and obj.coupon_code:
                label = f"{label} ({obj.coupon_code})"
            rows.append((label, inr(getattr(obj, name))))
        # ADR 0002: the free cartons' MRP value (the backend's helper; not charged, so it is
        # outside the grand total). Only for orders with free cartons.
        items = list(obj.items.all()) if obj.pk else []
        if any(item.is_free for item in items):
            rows.insert(2, (FREE_VALUE_LABEL, inr(free_items_value(items))))
        return format_html(
            '<table class="text-sm" data-testid="order-bill"><tbody>{}</tbody></table>',
            format_html_join(
                "",
                '<tr><th class="pr-6 py-0.5 text-left font-normal">{}</th>'
                '<td class="py-0.5 text-right font-medium">{}</td></tr>',
                rows,
            ),
        )
