"""Orders admin list filters."""

from django.contrib import admin

from apps.ops_console.params import parse_ascii_id


class OrderDateFilter(admin.DateFieldListFilter):
    """Created today / last 7 days / this month / this year, in IST (staff time zone)."""

    def __init__(self, field, request, params, model, model_admin, field_path):
        super().__init__(field, request, params, model, model_admin, field_path)
        self.title = "order date (IST)"


class CustomerFilter(admin.SimpleListFilter):
    """`?customer=<user id>`: the "See all orders" link on a customer page. Shown only while it
    is in use (as "This customer", never a name or phone); it only narrows the already
    store-scoped list."""

    title = "customer"
    parameter_name = "customer"

    def lookups(self, request, model_admin):
        value = request.GET.get(self.parameter_name, "")
        return [(value, "This customer")] if value else []

    def has_output(self) -> bool:
        return bool(self.value())  # Django applies only the filters that have output

    def queryset(self, request, queryset):
        value = self.value()
        if not value:
            return queryset
        user_id = parse_ascii_id(value)
        if user_id is None:
            return queryset.none()
        return queryset.filter(user_id=user_id)
