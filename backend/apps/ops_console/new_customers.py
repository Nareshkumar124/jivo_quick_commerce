"""New customers (user request 2026-12-18): `/ops/customers/new-customers/`.

Customers who signed up (account created, `User.created_at`) between two IST dates, both days
included (default: today), as a page with a count and a table, and as an Excel download.

- **Customer** = the `Customer` proxy (non-staff accounts), without superusers, riders (any
  `Rider` profile) and anonymised accounts (they hold no personal data any more). Walk-in
  customers that staff created for a manual order are customers too, as in the admin's
  Customers list. Blocked or deletion-requested accounts are listed with their status.
- **Access**: `accounts.view_customer`, the 05 §3 "Customers (PII)" roles (Super Admin, Ops,
  Support, superusers), the same as the admin Customers list and the dashboard sign-ups table:
  this screen shows phones and emails in full. Every other role gets 403 and no sidebar link.
- **Orders**: counted only at the viewer's stores (`stores_for`; every store for these global
  roles). "Orders placed" = orders that reached PLACED (`placed_at` set); "Delivered order value"
  adds up the stored `Order.grand_total` of DELIVERED orders. Nothing is recomputed.
- Read only: nothing here writes.
"""

import io
from datetime import date, datetime, timedelta
from decimal import Decimal

from django import forms
from django.core.paginator import Paginator
from django.db.models import Count, Min, OuterRef, Q, Subquery, Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from unfold.widgets import UnfoldAdminTextInputWidget

from apps.ops_console.access import is_htmx, ops_view
from apps.ops_console.dates import DISPLAY_TZ, local_day_start, local_today
from apps.ops_console.pii import display_phone
from apps.ops_console.report_filters import max_range_days
from apps.ops_console.views import VIEW_CUSTOMERS, ops_context

FILTER_KEYS = ("date_from", "date_to")
PER_PAGE = 50
# Bigger downloads would belong in a backend Celery export (agent rule 9): refuse and ask for a
# shorter range instead of building them in the request.
MAX_EXPORT_ROWS = 10_000
XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# (header, minimum width). Order matters: `_values` returns cells in this order.
COLUMNS = (
    ("S.No", 6),
    ("Name", 18),
    ("Phone", 16),
    ("Email", 18),
    ("Signed up (IST)", 18),
    ("Status", 12),
    ("Area", 14),
    ("City", 12),
    ("Pincode", 9),
    ("Orders placed", 9),
    ("First order (IST)", 14),
    ("Delivered order value", 14),
)
MAX_WIDTH = 45
DATETIME_FORMAT = "dd-mmm-yyyy hh:mm"
DATE_FORMAT = "dd-mmm-yyyy"
AMOUNT_FORMAT = '"₹"#,##0.00'
HEADER_FILL = "DCE6F1"


class NewCustomersFilter(forms.Form):
    """IST sign-up dates, both included. Default: today."""

    date_from = forms.DateField(
        label="From (IST)", widget=UnfoldAdminTextInputWidget(attrs={"type": "date"})
    )
    date_to = forms.DateField(
        label="To (IST)", widget=UnfoldAdminTextInputWidget(attrs={"type": "date"})
    )

    def __init__(self, data=None, **kwargs):
        if not data or not any(key in data for key in FILTER_KEYS):
            today = local_today().isoformat()
            data = {"date_from": today, "date_to": today}
        super().__init__(data, **kwargs)

    def clean(self):
        data = super().clean()
        start, end = data.get("date_from"), data.get("date_to")
        if start and end:
            if start > end:
                self.add_error("date_to", "The 'To' date is before the 'From' date.")
            elif (end - start).days + 1 > max_range_days():
                self.add_error(
                    "date_to", f"Choose at most {max_range_days()} days, then try again."
                )
        return data


def first_error(form) -> str:
    errors = [error for field_errors in form.errors.values() for error in field_errors]
    return errors[0] if errors else "Choose valid dates."


def filter_query(form) -> str:
    from django.utils.http import urlencode

    if not form.is_valid():
        return ""
    data = form.cleaned_data
    return urlencode(
        {"date_from": data["date_from"].isoformat(), "date_to": data["date_to"].isoformat()}
    )


# --------------------------------------------------------------------------- selector


def new_customers(user, start: date, end: date):
    """Customers who signed up from IST midnight of `start` to the end of IST day `end`, oldest
    first, with their address area / city / pincode (default address, else the oldest live
    one) and their orders at `user`'s stores. Read only."""
    from apps.accounts.models import Address, Customer
    from apps.orders.choices import OrderStatus
    from apps.stores.services import stores_for

    stores = stores_for(user)
    placed = Q(orders__placed_at__isnull=False, orders__store__in=stores)
    delivered = placed & Q(orders__status=OrderStatus.DELIVERED)
    address = Address.objects.filter(user=OuterRef("pk"), is_deleted=False).order_by(
        "-is_default", "pk"
    )
    return (
        Customer.objects.filter(
            created_at__gte=local_day_start(start),
            created_at__lt=local_day_start(end + timedelta(days=1)),
            is_superuser=False,
            rider_profile__isnull=True,
            anonymised_at__isnull=True,
        )
        .annotate(
            orders_placed=Count("orders", filter=placed),
            first_order_at=Min("orders__placed_at", filter=placed),
            delivered_value=Sum("orders__grand_total", filter=delivered),
            address_area=Subquery(address.values("area")[:1]),
            address_city=Subquery(address.values("city")[:1]),
            address_pincode=Subquery(address.values("pincode")[:1]),
        )
        .only(
            "id", "name", "phone", "email", "is_active", "deleted_at", "anonymised_at", "created_at"
        )
        .order_by("created_at", "pk")
    )


def status_label(customer) -> str:
    from apps.ops_console import status

    return status.BADGES[status.CUSTOMER][status.customer_status(customer)].label


def ist(moment: datetime | None) -> datetime | None:
    """An aware time as a naive IST datetime (Excel has no time zones)."""
    if moment is None:
        return None
    return timezone.localtime(moment, DISPLAY_TZ).replace(tzinfo=None)


# --------------------------------------------------------------------------- Excel


def file_name(start: date, end: date) -> str:
    return f"new_customers_{start.isoformat()}_to_{end.isoformat()}.xlsx"


def title(start: date, end: date) -> str:
    return f"New customers: {start:%d-%b-%Y} to {end:%d-%b-%Y}"


def _values(number: int, customer, *, phone: str) -> list:
    from apps.core.export_formats import escape_formula

    first = ist(customer.first_order_at)
    text = lambda value: escape_formula(value or "")  # noqa: E731
    return [
        number,
        text(customer.name),
        phone or "",
        text(customer.email),
        ist(customer.created_at),
        status_label(customer),
        text(customer.address_area),
        text(customer.address_city),
        text(customer.address_pincode),
        customer.orders_placed,
        first.date() if first else None,
        customer.delivered_value,
    ]


def to_xlsx(customers, *, start: date, end: date, phone) -> bytes:
    """The rows as a formatted workbook: title row, bold filled header (frozen, filterable),
    IST dates as real Excel dates, amounts as ₹ numbers, phone and pincode as text, a totals
    row. `phone(customer)` returns the phone as the viewer may see it."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "New customers"
    last_col = get_column_letter(len(COLUMNS))
    sheet["A1"] = title(start, end)
    sheet["A1"].font = Font(bold=True, size=14)
    sheet.merge_cells(f"A1:{last_col}1")
    sheet.row_dimensions[1].height = 22

    widths = [max(minimum, len(header) + 2) for header, minimum in COLUMNS]
    fill = PatternFill("solid", start_color=HEADER_FILL, end_color=HEADER_FILL)
    for col, (header, _minimum) in enumerate(COLUMNS, start=1):
        cell = sheet.cell(row=2, column=col, value=header)
        cell.font = Font(bold=True)
        cell.fill = fill
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    sheet.freeze_panes = "A3"

    row = 2
    orders_total = 0
    value_total = Decimal("0")
    for number, customer in enumerate(customers, start=1):
        row += 1
        values = _values(number, customer, phone=phone(customer))
        for col, value in enumerate(values, start=1):
            cell = sheet.cell(row=row, column=col, value=value)
            header = COLUMNS[col - 1][0]
            if header in ("Phone", "Pincode"):
                cell.number_format = "@"
            elif header == "Signed up (IST)":
                cell.number_format = DATETIME_FORMAT
            elif header == "First order (IST)":
                cell.number_format = DATE_FORMAT
            elif header == "Delivered order value":
                cell.number_format = AMOUNT_FORMAT
            if isinstance(value, str):
                widths[col - 1] = max(widths[col - 1], min(len(value) + 2, MAX_WIDTH))
        orders_total += customer.orders_placed
        value_total += customer.delivered_value or Decimal("0")
    count = row - 2
    if count:
        sheet.auto_filter.ref = f"A2:{last_col}{row}"

    total_row = row + 1
    bold = Font(bold=True)
    top = Border(top=Side(style="thin"))
    totals = {
        1: "Total",
        2: f"{count} customer{'' if count == 1 else 's'}",
        10: orders_total,
        12: value_total,
    }
    for col in range(1, len(COLUMNS) + 1):
        cell = sheet.cell(row=total_row, column=col, value=totals.get(col))
        cell.font = bold
        cell.border = top
    sheet.cell(row=total_row, column=12).number_format = AMOUNT_FORMAT

    for col, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(col)].width = width
    sheet.print_title_rows = "2:2"

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


# --------------------------------------------------------------------------- views

REGION = "new-customers-region"


def _page_response(request, context: dict):
    if is_htmx(request) and request.headers.get("HX-Target") == REGION:
        return render(request, "ops/customers/new_customers_results.html", context)
    return render(
        request,
        "ops/customers/new_customers.html",
        ops_context(request, title="New customers", **context),
    )


@ops_view(VIEW_CUSTOMERS)
def new_customers_page(request):
    """The page and its HTMX results region; `?export=xlsx` downloads the same rows."""
    user = request.user
    form = NewCustomersFilter(request.GET)
    context = {"form": form, "rows": None, "export_query": filter_query(form), "region": REGION}
    if not form.is_valid():
        context["filter_error"] = first_error(form)
        return _page_response(request, context)
    start, end = form.cleaned_data["date_from"], form.cleaned_data["date_to"]
    customers = new_customers(user, start, end)
    if request.GET.get("export") == "xlsx":
        items = list(customers[: MAX_EXPORT_ROWS + 1])
        if len(items) <= MAX_EXPORT_ROWS:
            body = to_xlsx(
                items, start=start, end=end, phone=lambda c: display_phone(user, c.phone)
            )
            response = HttpResponse(body, content_type=XLSX_TYPE)
            response["Content-Disposition"] = f'attachment; filename="{file_name(start, end)}"'
            response["X-Content-Type-Options"] = "nosniff"
            return response
        context["filter_error"] = (
            f"More than {MAX_EXPORT_ROWS:,} customers in this period: choose fewer days, "
            "then download again."
        )
        return _page_response(request, context)
    page = Paginator(customers, PER_PAGE).get_page(request.GET.get("page"))
    context.update(
        rows=page,
        title_text=title(start, end),
        items=[
            {
                "customer": customer,
                "phone": display_phone(user, customer.phone),
                "status": status_label(customer),
                "signed_up": ist(customer.created_at),
                "first_order": ist(customer.first_order_at),
            }
            for customer in page.object_list
        ],
    )
    return _page_response(request, context)
