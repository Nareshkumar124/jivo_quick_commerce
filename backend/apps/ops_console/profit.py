"""Profit & loss pages (ADR 0005, 08 §10, 05 §1.7): the P&L, product margins and cost prices.

**Owners only** (user decision, 2026-12-05): Super Admin and Django superusers. The pages need
the backend's owner permissions, which `accounts.roles` gives only to the Super Admin group:

- P&L and product margins: `reports.view_profit`
- Cost prices (view): `catalog.view_variantcost`; change and CSV upload: also
  `catalog.add_variantcost`

Every other role gets 403 on every page and button and no sidebar link.

The panel computes no money. It calls only these backend services (signatures read on
2026-12-05), which check the permission again, validate and audit:

    reports.pnl.profit_and_loss(user, *, start, end, store_id=None, period, by_store) -> PnlReport
    reports.pnl.product_margins(user, *, start, end, store_id=None, by_store) -> list[...]
    catalog.costs.current_costs(user) -> {variant_id: Decimal}
    catalog.costs.cost_history(user, variant_id=None) -> QuerySet[VariantCost]
    catalog.costs.set_variant_cost(user, variant_id, unit_cost, *, effective_from, note)
    catalog.costs.import_costs_csv(user, content, *, dry_run) -> CostImportResult

The only adding up here is `PnlRow.add` (the service's own method) to fold the per-store rows
of a period into the chart's one bar per period.
"""

from datetime import date

from django import forms
from unfold.widgets import (
    UnfoldAdminSelectWidget,
    UnfoldAdminTextInputWidget,
    UnfoldBooleanWidget,
)

from apps.ops_console.dates import local_today
from apps.ops_console.report_filters import max_range_days
from apps.stores.services import stores_for

VIEW_PROFIT = "reports.view_profit"
VIEW_COSTS = "catalog.view_variantcost"
ADD_COSTS = "catalog.add_variantcost"

PERIOD_CHOICES = (("day", "Day"), ("month", "Month"), ("total", "Whole period"))
FILTER_KEYS = ("date_from", "date_to", "store", "period", "by_store")
MAX_UPLOAD_BYTES = 1024 * 1024  # 5000 rows of "sku,unit_cost,effective_from" fit easily
MAX_NOTE = 200
MINUS = "\N{MINUS SIGN}"  # shown before a subtracted amount


def month_start(day: date) -> date:
    return day.replace(day=1)


class PnlFilterForm(forms.Form):
    """Date range (IST days, default this month), one of the user's stores or all, group by
    day / month / whole period and an optional split by store."""

    date_from = forms.DateField(label="From", widget=UnfoldAdminTextInputWidget({"type": "date"}))
    date_to = forms.DateField(label="To", widget=UnfoldAdminTextInputWidget({"type": "date"}))
    store = forms.TypedChoiceField(
        label="Store", required=False, coerce=int, empty_value=None, widget=UnfoldAdminSelectWidget
    )
    period = forms.ChoiceField(
        label="Group by",
        required=False,
        choices=PERIOD_CHOICES,
        widget=UnfoldAdminSelectWidget,
    )
    by_store = forms.BooleanField(
        label="Split by store", required=False, widget=UnfoldBooleanWidget
    )

    def __init__(self, data, *, user, **kwargs):
        if not data or not any(key in data for key in FILTER_KEYS):
            today = local_today()
            data = {
                "date_from": month_start(today).isoformat(),
                "date_to": today.isoformat(),
                "period": "day",
            }
        super().__init__(data, **kwargs)
        stores = stores_for(user).only("pk", "code", "name").order_by("code")
        self.fields["store"].choices = [("", "All stores")] + [
            (store.pk, f"{store.code} · {store.name}") for store in stores
        ]

    def clean(self):
        data = super().clean()
        data["period"] = data.get("period") or "day"
        start, end = data.get("date_from"), data.get("date_to")
        if start and end:
            if start > end:
                self.add_error("date_to", "The end date is before the start date.")
            elif (end - start).days + 1 > max_range_days():
                self.add_error("date_to", f"Choose at most {max_range_days()} days.")
            if end > local_today():
                self.add_error("date_to", "The end date is in the future.")
        return data


def first_error(form) -> str:
    errors = [error for field_errors in form.errors.values() for error in field_errors]
    return errors[0] if errors else "Choose valid dates and a store."


def filter_query(form) -> str:
    """The valid filters as a query string, for the tab links (P&L <-> margins)."""
    from django.utils.http import urlencode

    if not form.is_valid():
        return ""
    data = form.cleaned_data
    params = {
        "date_from": data["date_from"].isoformat(),
        "date_to": data["date_to"].isoformat(),
        "period": data["period"],
    }
    if data.get("store") is not None:
        params["store"] = data["store"]
    if data.get("by_store"):
        params["by_store"] = "on"
    return urlencode(params)


# --------------------------------------------------------------------------- P&L display


def period_label(value: date | None, period: str) -> str:
    if value is None:
        return "Whole period"
    if period == "month":
        return value.strftime("%b %Y")
    return value.strftime("%a %d %b %Y")


def formula_lines(row) -> list[dict]:
    """The 08 §10 formula as display lines for one `PnlRow`. `sign` is the operator shown before
    the amount; `total` marks a result line. The amounts are the service's, unchanged."""
    lines = [
        {"label": "Gross sales (without GST)", "sign": "", "amount": row.gross_sales},
        {"label": "Discounts (coupons)", "sign": MINUS, "amount": row.discounts},
        {"label": "Refunds", "sign": MINUS, "amount": row.refunds},
        {"label": "Net sales", "sign": "=", "amount": row.net_sales, "total": True},
    ]
    if row.missing_cost_sales:
        lines.append(
            {
                "label": "Sales with no cost price (left out of the margin)",
                "sign": MINUS,
                "amount": row.missing_cost_sales,
                "warn": True,
            }
        )
    lines += [
        {"label": "Cost of goods sold", "sign": MINUS, "amount": row.cogs},
        {
            "label": "Gross profit",
            "sign": "=",
            "amount": row.gross_profit,
            "total": True,
            "margin": row.gross_margin_pct,
        },
        {
            "label": "Customer fees (delivery, small cart, handling)",
            "sign": "+",
            "amount": row.customer_fees,
        },
        {"label": "Rider pay (without tips)", "sign": MINUS, "amount": row.rider_pay},
        {"label": "Payment gateway fees", "sign": MINUS, "amount": row.gateway_fees},
        {"label": "Stock losses (damage)", "sign": MINUS, "amount": row.stock_losses},
        {
            "label": "Net profit",
            "sign": "=",
            "amount": row.net_profit,
            "total": True,
            "final": True,
        },
    ]
    return lines


def warnings(row) -> list[dict]:
    """Plain-words notes on missing data (08 §10 "Missing data is shown, never hidden")."""
    notes = []
    if row.missing_cost_lines:
        lines = "line has" if row.missing_cost_lines == 1 else "lines have"
        notes.append(
            {
                "key": "missing-cost",
                "text": f"{row.missing_cost_lines} order {lines} no cost price.",
                "detail": "Their sales are left out of gross profit and margin until a cost is "
                "entered for those sizes.",
                "amount": row.missing_cost_sales,
                "costs_link": True,
            }
        )
    if row.missing_cost_damage_units:
        units = "unit has" if row.missing_cost_damage_units == 1 else "units have"
        notes.append(
            {
                "key": "missing-damage-cost",
                "text": f"{row.missing_cost_damage_units} damaged {units} no cost price.",
                "detail": "Stock losses are lower than real until a cost is entered.",
                "costs_link": True,
            }
        )
    if row.payments_missing_fee:
        payments = "payment" if row.payments_missing_fee == 1 else "payments"
        notes.append(
            {
                "key": "missing-fee",
                "text": f"{row.payments_missing_fee} {payments} missing fee.",
                "detail": "Razorpay's fee is not known for them yet, so gateway fees are lower "
                "than real.",
            }
        )
    return notes


def period_rows(report) -> list:
    """One row per period for the chart. Without a store split the report's rows already are;
    with one, the stores of a period are folded with the service's `PnlRow.add`."""
    if not report.by_store:
        return list(report.rows)
    from apps.reports.pnl import PnlRow

    folded: dict = {}
    for row in report.rows:
        target = folded.get(row.period)
        if target is None:
            target = folded[row.period] = PnlRow(period=row.period)
        target.add(row)
    return [folded[key] for key in sorted(folded, key=lambda value: value or date.min)]


def chart_spec(report) -> dict | None:
    """Spec read by ops.js (`data-ops-chart`): net sales and net profit per period (negative
    profit bars in red). None for the whole-period view or an empty range."""
    if report.period == "total":
        return None
    rows = period_rows(report)
    if not rows:
        return None
    fmt = "%b %Y" if report.period == "month" else "%d %b"
    return {
        "type": "bar",
        "money": True,
        "labels": [row.period.strftime(fmt) for row in rows],
        "datasets": [
            {"label": "Net sales", "data": [str(row.net_sales) for row in rows], "tone": "muted"},
            {
                "label": "Net profit",
                "data": [str(row.net_profit) for row in rows],
                "signed": True,
            },
        ],
        "rows": [(period_label(row.period, report.period), row.net_profit) for row in rows],
    }


# --------------------------------------------------------------------------- cost prices


class CostForm(forms.Form):
    """One new cost for a size. Validation of the amount and the date is the service's."""

    unit_cost = forms.CharField(label="Cost per unit (₹, without GST)", max_length=16)
    effective_from = forms.DateField(
        label="From date",
        required=False,
        help_text="Empty = from now. A past date also fills older orders that had no cost.",
    )
    note = forms.CharField(label="Note", required=False, max_length=MAX_NOTE)


class CostUploadForm(forms.Form):
    file = forms.FileField(label="CSV file")

    def clean_file(self):
        upload = self.cleaned_data["file"]
        if upload.size > MAX_UPLOAD_BYTES:
            raise forms.ValidationError("The file is larger than 1 MB.")
        return upload


def decode(content: bytes) -> str | None:
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None
