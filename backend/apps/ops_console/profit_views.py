"""Profit & loss pages (ADR 0005, 05 §1.7). Owners only: see `apps.ops_console.profit`.

- `/ops/profit/`: the P&L (formula table, chart, rows per period / store, missing-data notes).
- `/ops/profit/margins/`: product margins, lowest margin first.
- `/ops/profit/costs/`: every size with its current cost and selling price; change a cost
  (HTMX inline form behind a confirm dialog), history per size, CSV upload with a dry run.

GET filters swap only the results region on HTMX requests. Every view is wrapped in
`ops_view(<owner permission>)`, so other roles get the 403 page before any service runs; the
services check the permission again (`PermissionDenied` -> 403).
"""

import csv
import io
import json

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from apps.catalog import costs
from apps.catalog.models import ProductVariant
from apps.ops_console import profit
from apps.ops_console.access import forbidden, is_htmx, ops_view
from apps.ops_console.dates import DISPLAY_TZ
from apps.ops_console.order_views import _form_message, _refused
from apps.ops_console.params import has_nul
from apps.ops_console.views import ops_context
from apps.reports import pnl

ROWS_PER_PAGE = 50
MARGINS_PER_PAGE = 50
COSTS_PER_PAGE = 50
MAX_QUERY = 60
TEMPLATE_NAME = "cost-prices-template.csv"


def _filters(request):
    form = profit.PnlFilterForm(request.GET, user=request.user)
    return form, profit.filter_query(form)


def _page(request, items, per_page: int, param: str = "page"):
    return Paginator(items, per_page).get_page(request.GET.get(param))


def _render(request, page: str, partial: str, context: dict, title: str):
    if is_htmx(request) and request.headers.get("HX-Target") == "profit-region":
        return render(request, partial, context)
    return render(request, page, ops_context(request, title=title, **context))


# --------------------------------------------------------------------------- P&L


@ops_view(profit.VIEW_PROFIT)
def pnl_page(request):
    user = request.user
    form, query = _filters(request)
    context = {"form": form, "tab": "pnl", "tab_query": query, "report": None}
    if not form.is_valid():
        context["filter_error"] = profit.first_error(form)
    else:
        data = form.cleaned_data
        try:
            report = pnl.profit_and_loss(
                user,
                start=data["date_from"],
                end=data["date_to"],
                store_id=data.get("store"),
                period=data["period"],
                by_store=bool(data.get("by_store")),
            )
        except PermissionDenied:
            return forbidden(request)
        except ValidationError as error:
            context["filter_error"] = error.messages[0]
        else:
            context.update(
                report=report,
                lines=profit.formula_lines(report.total),
                notes=profit.warnings(report.total),
                chart=profit.chart_spec(report),
                rows=_page(request, report.rows, ROWS_PER_PAGE),
                show_rows=report.period != "total" or report.by_store,
                period_label=profit.period_label,
            )
    return _render(
        request, "ops/profit/pnl.html", "ops/profit/pnl_results.html", context, "Profit & loss"
    )


@ops_view(profit.VIEW_PROFIT)
def margins_page(request):
    user = request.user
    form, query = _filters(request)
    context = {"form": form, "tab": "margins", "tab_query": query, "margins": None}
    if not form.is_valid():
        context["filter_error"] = profit.first_error(form)
    else:
        data = form.cleaned_data
        try:
            rows = pnl.product_margins(
                user,
                start=data["date_from"],
                end=data["date_to"],
                store_id=data.get("store"),
                by_store=bool(data.get("by_store")),
            )
        except PermissionDenied:
            return forbidden(request)
        except ValidationError as error:
            context["filter_error"] = error.messages[0]
        else:
            context.update(
                margins=_page(request, rows, MARGINS_PER_PAGE),
                by_store=bool(data.get("by_store")),
                missing=sum(1 for row in rows if row.units_missing_cost),
            )
    return _render(
        request,
        "ops/profit/margins.html",
        "ops/profit/margins_results.html",
        context,
        "Product margins",
    )


# --------------------------------------------------------------------------- cost prices


def _variants(query: str):
    rows = ProductVariant.objects.select_related("product").order_by(
        "product__name", "sort_order", "pk"
    )
    if query:
        rows = rows.filter(
            Q(product__name__icontains=query)
            | Q(name__icontains=query)
            | Q(sku__icontains=query)
            | Q(sap_item_code__icontains=query)
        )
    return rows


def _label(variant) -> str:
    return f"{variant.product.name} {variant.name}".strip()


@ops_view(profit.VIEW_COSTS)
def costs_page(request):
    user = request.user
    query = request.GET.get("q", "").strip()[:MAX_QUERY]
    if has_nul(query):
        query = ""
    try:
        current = costs.current_costs(user)
    except PermissionDenied:
        return forbidden(request)
    page = _page(request, _variants(query), COSTS_PER_PAGE)
    for variant in page.object_list:
        variant.label = _label(variant)
        variant.current_cost = current.get(variant.pk)
    context = ops_context(
        request,
        title="Cost prices",
        tab="costs",
        tab_query="",
        page=page,
        query=query,
        missing=ProductVariant.objects.filter(is_active=True).exclude(pk__in=list(current)).count(),
        can_manage=costs.can_manage_costs(user),
    )
    return render(request, "ops/profit/costs.html", context)


@ops_view(profit.VIEW_COSTS)
def cost_history_page(request, variant_id: int):
    variant = ProductVariant.objects.select_related("product").filter(pk=variant_id).first()
    if variant is None:
        raise Http404("No such size.")
    user = request.user
    try:
        history = list(costs.cost_history(user, variant.pk))
        current = costs.current_costs(user).get(variant.pk)
    except PermissionDenied:
        return forbidden(request)
    variant.label = _label(variant)
    context = ops_context(
        request,
        title=f"Cost history: {variant.label}",
        tab="costs",
        tab_query="",
        variant=variant,
        history=history,
        current_cost=current,
        now=timezone.now(),
        can_manage=costs.can_manage_costs(user),
    )
    return render(request, "ops/profit/cost_history.html", context)


def _done(request, message: str, back: str) -> HttpResponse:
    if is_htmx(request):
        response = HttpResponse(status=204)
        response["HX-Trigger"] = json.dumps(
            {"ops:toast": {"message": message, "tone": "success"}, "ops:refresh": True}
        )
        return response
    messages.success(request, message)
    return redirect(back)


def _service_message(error: ValidationError) -> str:
    if hasattr(error, "message_dict"):
        return " ".join(m for msgs in error.message_dict.values() for m in msgs)
    return " ".join(error.messages)


@require_POST
@ops_view(profit.VIEW_COSTS, profit.ADD_COSTS)
def cost_set(request, variant_id: int):
    variant = ProductVariant.objects.select_related("product").filter(pk=variant_id).first()
    if variant is None:
        raise Http404("No such size.")
    back = request.POST.get("back") or ""
    if back != reverse("ops:cost-history", args=[variant.pk]):
        back = reverse("ops:costs")
    form = profit.CostForm(request.POST)
    if not form.is_valid():
        return _refused(request, _form_message(form), 400, back)
    data = form.cleaned_data
    try:
        row = costs.set_variant_cost(
            request.user,
            variant.pk,
            data["unit_cost"],
            effective_from=data.get("effective_from"),
            note=data.get("note", ""),
        )
    except PermissionDenied:
        return _refused(request, costs.MSG_NO_PERMISSION, 403, back)
    except ValidationError as error:
        return _refused(request, _service_message(error), 400, back)
    start = timezone.localtime(row.effective_from, DISPLAY_TZ)
    when = "now" if data.get("effective_from") is None else start.strftime("%d %b %Y")
    from apps.ops_console.money import inr

    return _done(
        request, f"Cost of {_label(variant)} saved: {inr(row.unit_cost)} from {when}.", back
    )


# --------------------------------------------------------------------------- CSV


@ops_view(profit.VIEW_COSTS)
def cost_template(request):
    """`sku,unit_cost,effective_from` plus every active size's product and size name (extra
    columns the import ignores) with the cost left empty: fill in the sizes to change and delete
    the other rows (the import is all rows or none)."""
    from apps.core.export_formats import escape_formula

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([*costs.COLUMNS, "product", "size"])
    for variant in _variants("").filter(is_active=True):
        writer.writerow(
            [escape_formula(v) for v in (variant.sku, "", "", variant.product.name, variant.name)]
        )
    response = HttpResponse(
        ("﻿" + buffer.getvalue()).encode("utf-8"), content_type="text/csv; charset=utf-8"
    )
    response["Content-Disposition"] = f'attachment; filename="{TEMPLATE_NAME}"'
    response["X-Content-Type-Options"] = "nosniff"
    return response


def _import_page(request, form, *, result=None, content="", status=200):
    context = ops_context(
        request,
        title="Upload cost prices",
        tab="costs",
        tab_query="",
        form=form,
        result=result,
        content=content,
        max_rows=costs.MAX_IMPORT_ROWS,
    )
    return render(request, "ops/profit/cost_import.html", context, status=status)


@require_http_methods(["GET", "POST"])
@ops_view(profit.VIEW_COSTS, profit.ADD_COSTS)
def cost_import(request):
    """GET: the upload form. POST `step=preview` (a file): the dry run's row report, and a
    confirm button carrying the same text when every row is fine. POST `step=confirm` (the
    text): the real import, all rows or none; the service checks every row again."""
    user = request.user
    if request.method == "GET":
        return _import_page(request, profit.CostUploadForm())
    if request.POST.get("step") == "confirm":
        content = request.POST.get("content", "")
        if not content or len(content.encode("utf-8")) > profit.MAX_UPLOAD_BYTES:
            messages.error(request, "Upload the file again.")
            return redirect("ops:cost-import")
        try:
            result = costs.import_costs_csv(user, content, dry_run=False)
        except PermissionDenied:
            return forbidden(request)
        if result.ok:
            rows = "row" if result.saved == 1 else "rows"
            messages.success(request, f"Imported {result.saved} cost {rows}.")
            return redirect("ops:costs")
        return _import_page(request, profit.CostUploadForm(), result=result, content="", status=400)
    form = profit.CostUploadForm(request.POST, request.FILES)
    if not form.is_valid():
        return _import_page(request, form, status=400)
    raw = form.cleaned_data["file"].read()
    try:
        result = costs.import_costs_csv(user, raw, dry_run=True)
    except PermissionDenied:
        return forbidden(request)
    text = profit.decode(raw) if result.ok else ""
    return _import_page(request, profit.CostUploadForm(), result=result, content=text or "")


# --------------------------------------------------------------------------- purchase history

PURCHASES_PER_PAGE = 50
EXPORT_TYPES = {
    "csv": ("text/csv; charset=utf-8", "csv"),
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
}


def _purchase_rows(user, data):
    """The service's rows (it checks the owner permission and the store scope), with each line's
    total as a database expression of the stored quantity and price."""
    from django.db.models import DecimalField, ExpressionWrapper, F

    from apps.inventory.services import purchase_history

    rows = purchase_history(
        user,
        store=data.get("store"),
        variant=data.get("variant"),
        date_from=data["date_from"],
        date_to=data["date_to"],
    )
    if "line_total" not in rows.query.annotations:
        rows = rows.annotate(
            line_total=ExpressionWrapper(
                F("delta") * F("unit_cost"),
                output_field=DecimalField(max_digits=16, decimal_places=2),
            )
        )
    return rows


@ops_view(profit.VIEW_COSTS)
def purchases_page(request):
    """Every inward with a purchase price (owners only). `?export=csv|xlsx`: the filtered rows
    as a file (at most `purchases.MAX_EXPORT_ROWS`)."""
    from apps.ops_console import purchases

    user = request.user
    form = purchases.PurchaseFilterForm(request.GET, user=user)
    export = request.GET.get("export", "")
    context = {
        "form": form,
        "tab": "purchases",
        "tab_query": "",
        "rows": None,
        "export_query": purchases.filter_query(form),
    }
    if not form.is_valid():
        context["filter_error"] = profit.first_error(form)
    else:
        try:
            rows = _purchase_rows(user, form.cleaned_data)
        except PermissionDenied:
            return forbidden(request)
        if export in EXPORT_TYPES:
            items = list(rows[: purchases.MAX_EXPORT_ROWS + 1])
            if len(items) > purchases.MAX_EXPORT_ROWS:
                context["filter_error"] = (
                    f"More than {purchases.MAX_EXPORT_ROWS:,} rows: choose a shorter period, "
                    "one store or one product, then export again."
                )
            else:
                content_type, extension = EXPORT_TYPES[export]
                body = purchases.to_csv(items) if export == "csv" else purchases.to_xlsx(items)
                response = HttpResponse(body, content_type=content_type)
                data = form.cleaned_data
                name = f"purchases-{data['date_from']:%Y%m%d}-{data['date_to']:%Y%m%d}"
                response["Content-Disposition"] = f'attachment; filename="{name}.{extension}"'
                response["X-Content-Type-Options"] = "nosniff"
                return response
        else:
            page = _page(request, rows, PURCHASES_PER_PAGE)
            for row in page.object_list:
                row.added_by = purchases.added_by(row.created_by)
            context["rows"] = page
    return _render(
        request,
        "ops/profit/purchases.html",
        "ops/profit/purchases_results.html",
        context,
        "Purchase history",
    )
