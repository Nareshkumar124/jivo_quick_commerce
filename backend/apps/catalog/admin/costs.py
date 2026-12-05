"""Cost price history (ADR 0005), read-only and owners only.

`catalog.VariantCost` rows are append-only and written only through `apps.catalog.costs`
(Ops Console "Cost prices": a typed cost or a CSV upload). This admin only lists them, for the
owners who hold `catalog.view_variantcost` (Super Admin, superusers); every other role gets no
menu entry and a 403. Nothing can be added, changed or deleted here (no admin log entry either).
"""

from django.contrib import admin
from unfold.admin import ModelAdmin
from unfold.decorators import display

from apps.catalog.costs import can_view_costs
from apps.catalog.models import VariantCost
from apps.ops_console.money import inr


@admin.register(VariantCost)
class VariantCostAdmin(ModelAdmin):
    list_display = ("variant_sku", "variant_name", "cost", "effective_from", "source", "created_at")
    list_display_links = ("variant_sku",)
    list_filter = ("source", ("effective_from", admin.DateFieldListFilter))
    list_select_related = ("variant", "variant__product", "created_by")
    search_fields = ("variant__sku", "variant__sap_item_code", "variant__product__name")
    search_help_text = "SKU, SAP item code or product name"
    ordering = ("variant__product__name", "variant_id", "-effective_from", "-id")
    list_per_page = 100
    show_full_result_count = False
    fields = (
        "variant_sku",
        "variant_name",
        "cost",
        "effective_from",
        "source",
        "note",
        "created_by_name",
        "created_at",
    )
    readonly_fields = fields

    def _allowed(self, request) -> bool:
        return can_view_costs(request.user)

    def has_module_permission(self, request) -> bool:
        return self._allowed(request)

    def has_view_permission(self, request, obj=None) -> bool:
        return self._allowed(request)

    def has_add_permission(self, request) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False

    def get_actions(self, request):
        return {}

    @display(description="SKU", ordering="variant__sku")
    def variant_sku(self, obj) -> str:
        return obj.variant.sku

    @display(description="Size")
    def variant_name(self, obj) -> str:
        return f"{obj.variant.product.name} {obj.variant.name}".strip()

    @display(description="Cost (without GST)", ordering="unit_cost")
    def cost(self, obj) -> str:
        return inr(obj.unit_cost)

    @display(description="Added by")
    def created_by_name(self, obj) -> str:
        user = obj.created_by
        if user is None:
            return "-"
        return (user.name or "").strip() or user.email or f"User {user.pk}"
