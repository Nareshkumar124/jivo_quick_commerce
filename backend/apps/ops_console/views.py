"""Ops Console layout context and the dashboard views (05 §1.1).

Thin: access checks in `access.ops_view`, reads in `selectors` / `dashboard*`. The other screens
live in their own `*_views` modules; every state change there goes through the owning app's
services (`order_actions`, `delivery_ops`, `store_management`, ...), never a direct save."""

from django.contrib import admin
from django.shortcuts import render

from apps.ops_console import capabilities, dashboard_orders, selectors
from apps.ops_console import dashboard as dashboard_blocks
from apps.ops_console.access import is_htmx, ops_view
from apps.ops_console.navigation import visible_sections

VIEW_CUSTOMERS = "accounts.view_customer"
VIEW_STAFF = "accounts.view_user"
VIEW_APP_CONFIG = "cms.view_appconfig"


def ops_context(request, **extra) -> dict:
    """Layout context: the admin site's theme (colours, titles, environment badge) so both
    layers look the same, plus the Ops sidebar and the user's roles.

    Built once per request (cached on the request). An HTMX partial request gets no layout at
    all: htmx swaps only the target region (`hx-select`), so the sidebar, roles and admin theme
    would be thrown away. A history restore (back button; `historyCacheSize` is 0) swaps the
    whole body, so it gets the full layout."""
    layout = getattr(request, "_ops_layout", None)
    if layout is None:
        layout = {} if _is_partial(request) else _layout(request)
        request._ops_layout = layout
    return {**layout, **extra}


def _is_partial(request) -> bool:
    return is_htmx(request) and request.headers.get("HX-History-Restore-Request") != "true"


def _layout(request) -> dict:
    context = admin.site.each_context(request)
    context.update(
        ops_nav=visible_sections(request.user),
        user_roles=selectors.role_names(request.user),
        ops_live_url=live_feed_url(request.user),
    )
    return context


def live_feed_url(user) -> str:
    """The ops socket path for users the socket accepts (`orders.view_order`; the consumer also
    needs a store and re-checks everything itself), else "" (no live client, polling only)."""
    from apps.realtime import contract
    from apps.realtime.consumers import LIVE_BOARD_PERMISSION

    if user.is_active and user.is_staff and user.has_perm(LIVE_BOARD_PERMISSION):
        return contract.OPS_SOCKET
    return ""


@ops_view()
def dashboard(request):
    """Every staff member may open the dashboard; each card needs its own permission. Roles
    with none of them get an empty state, never placeholder numbers."""
    user = request.user
    context = ops_context(request, title="Dashboard")
    if user.has_perm(VIEW_CUSTOMERS):
        context["customers"] = selectors.customer_stats()
        context["signups_chart"] = dashboard_blocks.signups_chart()
        context["signups_table"] = dashboard_blocks.signups_table(request)
    if user.has_perm(VIEW_STAFF):
        context["staff_roles"] = selectors.staff_per_role()
    if user.has_perm(VIEW_APP_CONFIG):
        context["app_config"] = selectors.app_config_status()
    operations = selectors.operations_stats(user)
    if operations.any:
        context["operations"] = operations
    if capabilities.allowed(user, capabilities.REPORTS):
        context["orders_section"] = dashboard_orders.build(request)
    return render(request, "ops/dashboard.html", context)


@ops_view(capability=capabilities.REPORTS)
def dashboard_orders_partial(request):
    """HTMX partial: the order KPIs, charts and alerts for the chosen day and store (05 §1.1)."""
    return render(
        request,
        "ops/partials/order_dashboard.html",
        {"orders_section": dashboard_orders.build(request)},
    )


@ops_view()
def dashboard_operations(request):
    """HTMX partial: the store, catalog and stock cards (polled every 60 s). Each card checks its
    own permission inside `operations_stats`; a role with none gets an empty fragment."""
    return render(
        request,
        "ops/partials/operations_kpis.html",
        {"operations": selectors.operations_stats(request.user)},
    )


@ops_view(VIEW_CUSTOMERS)
def dashboard_customer_kpis(request):
    """HTMX partial: the customer KPI cards (polled every 60 s)."""
    return render(
        request, "ops/partials/customer_kpis.html", {"customers": selectors.customer_stats()}
    )


@ops_view(VIEW_CUSTOMERS)
def dashboard_signups(request):
    """HTMX partial: the results region of the recent sign-ups table."""
    return render(
        request,
        "ops/components/data_table_results.html",
        {"table": dashboard_blocks.signups_table(request)},
    )
