"""Purchase history (owner decision 2026-12-07): every stock inward with its purchase price.

**Owners only**, like the cost prices page: the page and its export need
`catalog.view_variantcost` (`apps.ops_console.profit.VIEW_COSTS`); the backend service
`inventory.services.purchase_history(user, ...)` checks the permission again and scopes the
stores. The panel computes nothing: quantity, price and line total are the service's values.
"""

import csv
import io
from datetime import timedelta

from django import forms
from django.utils import timezone
from unfold.widgets import UnfoldAdminSelectWidget, UnfoldAdminTextInputWidget

from apps.catalog.models import ProductVariant
from apps.ops_console.dates import DISPLAY_TZ, local_today
from apps.ops_console.report_filters import max_range_days
from apps.stores.services import stores_for

FILTER_KEYS = ("date_from", "date_to", "store", "variant")
DEFAULT_DAYS = 30
# Exports above this run as a backend Celery job (agent rule 9); the page refuses a bigger one
# and asks for a shorter range instead of building it in the request.
MAX_EXPORT_ROWS = 10_000
EXPORT_COLUMNS = (
    "Date (IST)",
    "Store",
    "Product",
    "Size",
    "SKU",
    "Quantity",
    "Price per unit (without GST)",
    "Line total",
    "Supplier bill no.",
    "Added by",
)


class PurchaseFilterForm(forms.Form):
    """IST date range (default: the last 30 days), one of the user's stores or all, one size
    or all."""

    date_from = forms.DateField(label="From", widget=UnfoldAdminTextInputWidget({"type": "date"}))
    date_to = forms.DateField(label="To", widget=UnfoldAdminTextInputWidget({"type": "date"}))
    store = forms.TypedChoiceField(
        label="Store", required=False, coerce=int, empty_value=None, widget=UnfoldAdminSelectWidget
    )
    variant = forms.TypedChoiceField(
        label="Product",
        required=False,
        coerce=int,
        empty_value=None,
        widget=UnfoldAdminSelectWidget,
    )

    def __init__(self, data, *, user, **kwargs):
        if not data or not any(key in data for key in FILTER_KEYS):
            today = local_today()
            data = {
                "date_from": (today - timedelta(days=DEFAULT_DAYS - 1)).isoformat(),
                "date_to": today.isoformat(),
            }
        super().__init__(data, **kwargs)
        stores = stores_for(user).only("pk", "code", "name").order_by("code")
        self.fields["store"].choices = [("", "All stores")] + [
            (store.pk, f"{store.code} · {store.name}") for store in stores
        ]
        variants = (
            ProductVariant.objects.select_related("product")
            .only("pk", "name", "sku", "product__name")
            .order_by("product__name", "sort_order", "pk")
        )
        self.fields["variant"].choices = [("", "All products")] + [
            (variant.pk, f"{variant.product.name} {variant.name} ({variant.sku})")
            for variant in variants
        ]

    def clean(self):
        data = super().clean()
        start, end = data.get("date_from"), data.get("date_to")
        if start and end:
            if start > end:
                self.add_error("date_to", "The end date is before the start date.")
            elif (end - start).days + 1 > max_range_days():
                self.add_error("date_to", f"Choose at most {max_range_days()} days.")
        return data


def filter_query(form) -> str:
    from django.utils.http import urlencode

    if not form.is_valid():
        return ""
    data = form.cleaned_data
    params = {"date_from": data["date_from"].isoformat(), "date_to": data["date_to"].isoformat()}
    for key in ("store", "variant"):
        if data.get(key) is not None:
            params[key] = data[key]
    return urlencode(params)


def added_by(user) -> str:
    if user is None:
        return "System"
    return user.name or user.email or f"User {user.pk}"


def export_rows(rows) -> list[list]:
    """The table as plain values (dates in IST, amounts as the stored 2-decimal strings)."""
    from apps.core.export_formats import escape_formula

    out = []
    for row in rows:
        when = timezone.localtime(row.created_at, DISPLAY_TZ).strftime("%Y-%m-%d %H:%M")
        values = [
            when,
            row.store.code,
            row.variant.product.name,
            row.variant.name,
            row.variant.sku,
            row.delta,
            "" if row.unit_cost is None else str(row.unit_cost),
            "" if row.line_total is None else str(row.line_total),
            row.bill_no,
            added_by(row.created_by),
        ]
        out.append([escape_formula(value) for value in values])
    return out


def to_csv(rows) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(EXPORT_COLUMNS)
    writer.writerows(export_rows(rows))
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def to_xlsx(rows) -> bytes:
    import tablib

    dataset = tablib.Dataset(*export_rows(rows), headers=list(EXPORT_COLUMNS))
    dataset.title = "Purchases"
    return dataset.export("xlsx")
