"""Saved customers and the customer ledger (Ops Console `/ops/customers/`; 08 §2.2, owner
decisions 2026-12-11, DL-88).

- `/ops/customers/`: the user's stores' saved customers with what they owe (billed, received,
  outstanding: `orders.ledger.customer_balances`, one query), search and a "has dues" filter.
- `/ops/customers/new/`, `/ops/customers/<id>/edit/`: add / change one
  (`orders.customer_book` through `order_actions`). The phone is the identity and never changes.
- `/ops/customers/<id>/ledger/`: `orders.ledger.customer_ledger` (entries with debit, credit and
  running balance; totals), a date filter, the orders with money due and a CSV download.

Access: reading (list, ledger, print, CSV) is capability `view_ledger` (the `new_order` roles:
Super Admin, Ops, Store Manager own stores; and Finance, view only: owner decision 2026-12-11);
add / edit is capability `new_order` (`orders.create_staff_order`), the same as the customer
book services, so Finance gets no write links and a crafted POST is a 403. Every lookup goes
through the services' store-scoped querysets, so another store's customer is a 404. Roles with
limited PII (05 §3) see masked phones and cannot search by phone digits.
"""

import csv
from datetime import date

from django import forms
from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.html import format_html
from unfold.widgets import (
    UnfoldAdminSelectWidget,
    UnfoldAdminTextareaWidget,
    UnfoldAdminTextInputWidget,
)

from apps.core.export_formats import escape_formula
from apps.core.net import client_ip
from apps.ops_console import capabilities, order_actions
from apps.ops_console.access import ops_view
from apps.ops_console.dates import DISPLAY_TZ
from apps.ops_console.money import inr
from apps.ops_console.params import parse_ascii_id
from apps.ops_console.pii import address_lines, can_view_full_phone, mask_phone
from apps.ops_console.scoping import visible_stores
from apps.ops_console.tables import Column, DataTable, Filter
from apps.ops_console.views import ops_context

CAPABILITY = capabilities.NEW_ORDER  # add / edit
VIEW = capabilities.VIEW_LEDGER  # list, ledger, CSV
PER_PAGE = 50
DUES = "dues"
CREDIT = "credit"
SETTLED = "settled"
DUES_CHOICES = [(DUES, "Has dues"), (CREDIT, "Money to give back"), (SETTLED, "Nothing due")]
ACTIVE_CHOICES = [("yes", "Active"), ("no", "Switched off")]


def when(moment) -> str:
    """ "08 Dec 2026, 14:30" in IST (the ledger spans years)."""
    from django.utils import timezone

    return timezone.localtime(moment, DISPLAY_TZ).strftime("%d %b %Y, %H:%M") if moment else "-"


def _method_label(method: str) -> str:
    from apps.orders.choices import StaffPaymentMethod

    return StaffPaymentMethod(method).label if method in StaffPaymentMethod.values else method


CSV_HEADER = (
    "Date (IST)",
    "Entry",
    "Order",
    "Method",
    "Reference",
    "Note",
    "Debit",
    "Credit",
    "Balance",
)
KIND_LABELS = {
    "ORDER": "Order",
    "ORDER_CANCELLED": "Order cancelled / not delivered",
    "PAYMENT": "Payment received",
    "REVERSAL": "Payment reversed",
    "REFUND": "Money given back",
}


# --------------------------------------------------------------------------- list


def _phone(row, full: bool) -> str:
    return row.user.phone if full else mask_phone(row.user.phone)


def _name(row) -> str:
    return format_html(
        '<a class="font-semibold text-primary-600 dark:text-primary-500" href="{}"'
        ' data-testid="customer-{}">{}</a>{}',
        reverse("ops:customer-ledger", args=[row.pk]),
        row.pk,
        row.name,
        "" if row.is_active else format_html(' <span class="ops-text-subtle text-xs">(off)</span>'),
    )


def _outstanding(row) -> str:
    cell = format_html(
        '<span class="font-semibold" data-testid="outstanding-{}">{}</span>',
        row.pk,
        inr(row.outstanding),
    )
    if row.settlement_orders:
        cell = format_html(
            '{}<span class="block text-xs text-red-600 dark:text-red-400">Needs settlement</span>',
            cell,
        )
    return cell


def _actions(row, *, can_edit: bool) -> str:
    if not can_edit:
        return format_html(
            '<a class="text-primary-600 dark:text-primary-500" href="{}">Ledger</a>',
            reverse("ops:customer-ledger", args=[row.pk]),
        )
    return format_html(
        '<a class="text-primary-600 dark:text-primary-500" href="{}">Ledger</a> · '
        '<a class="text-primary-600 dark:text-primary-500" href="{}"'
        ' data-testid="edit-{}">Edit</a>',
        reverse("ops:customer-ledger", args=[row.pk]),
        reverse("ops:customer-edit", args=[row.pk]),
        row.pk,
    )


def _dues_filter(queryset, value):
    if value == DUES:
        return queryset.filter(outstanding__gt=0)
    if value == CREDIT:
        return queryset.filter(outstanding__lt=0)
    if value == SETTLED:
        return queryset.filter(outstanding=0)
    return queryset


def _store_filter(queryset, value):
    store_id = parse_ascii_id(value)
    return queryset.filter(store_id=store_id) if store_id is not None else queryset.none()


def customers_table(request) -> dict:
    from apps.orders.ledger import customer_balances

    user = request.user
    full = can_view_full_phone(user)
    can_edit = capabilities.allowed(user, CAPABILITY)
    queryset = customer_balances(user, include_inactive=True)
    filters = [
        Filter("dues", "Dues", DUES_CHOICES, _dues_filter),
        Filter("active", "Status", ACTIVE_CHOICES, lambda qs, v: qs.filter(is_active=v == "yes")),
    ]
    stores = list(visible_stores(user).only("pk", "code", "name").order_by("code"))
    if len(stores) > 1:
        choices = [(str(store.pk), f"{store.code} {store.name}") for store in stores]
        filters.append(Filter("store", "Store", choices, _store_filter))
    search_fields = ["name", "business_name"]
    if full:
        search_fields.append("user__phone")
    return DataTable(
        request,
        queryset,
        table_id="customer-list",
        url=reverse("ops:customer-list-rows"),
        columns=[
            Column("Customer", _name),
            Column("Business", lambda r: r.business_name or "-"),
            Column("Mobile", lambda r: _phone(r, full), css="whitespace-nowrap"),
            Column("Store", lambda r: r.store.code, css="whitespace-nowrap"),
            Column("Pay-later orders", lambda r: r.pay_later_orders, css="text-right"),
            Column("Billed", lambda r: inr(r.total_billed), css="text-right whitespace-nowrap"),
            Column("Received", lambda r: inr(r.total_received), css="text-right whitespace-nowrap"),
            Column("Outstanding", _outstanding, css="text-right whitespace-nowrap"),
            Column("", lambda r: _actions(r, can_edit=can_edit), css="whitespace-nowrap"),
        ],
        search_fields=search_fields,
        search_placeholder="Name, business or mobile" if full else "Name or business",
        filters=filters,
        per_page=PER_PAGE,
        empty_title="No saved customers",
        empty_message="Try another search or clear the filters.",
    ).context()


@ops_view(capability=VIEW)
def customer_list(request):
    context = ops_context(
        request,
        title="Customers and dues",
        table=customers_table(request),
        can_edit=capabilities.allowed(request.user, CAPABILITY),
    )
    return render(request, "ops/customers/list.html", context)


@ops_view(capability=VIEW)
def customer_list_rows(request):
    return render(
        request, "ops/components/data_table_results.html", {"table": customers_table(request)}
    )


# --------------------------------------------------------------------------- add / edit


def _text(label, *, required=False, max_length=120, **attrs) -> forms.CharField:
    return forms.CharField(
        label=label,
        required=required,
        max_length=max_length,
        widget=UnfoldAdminTextInputWidget(attrs={"autocomplete": "off", **attrs}),
    )


class CustomerForm(forms.Form):
    """Shape only; `orders.customer_book` cleans and checks (GSTIN, email, duplicates)."""

    store = forms.TypedChoiceField(label="Store", coerce=int, widget=UnfoldAdminSelectWidget)
    phone = _text("Mobile", required=True, max_length=20, inputmode="tel")
    name = _text("Name", required=True)
    business_name = _text("Business name")
    gstin = _text("GSTIN", max_length=20)
    email = _text("Email", max_length=254, inputmode="email")
    notes = forms.CharField(
        label="Notes",
        required=False,
        max_length=1000,
        widget=UnfoldAdminTextareaWidget(attrs={"rows": 3}),
    )
    default_address = forms.TypedChoiceField(
        label="Default delivery address",
        required=False,
        coerce=int,
        empty_value=None,
        widget=UnfoldAdminSelectWidget,
    )
    is_active = forms.BooleanField(label="Active (offered on new orders)", required=False)

    def __init__(self, *args, user, customer=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.customer = customer
        if customer is None:
            stores = list(visible_stores(user).filter(is_active=True).order_by("code"))
            self.fields["store"].choices = [(s.pk, f"{s.code} {s.name}") for s in stores]
            if len(stores) == 1:
                self.fields["store"].initial = stores[0].pk
            for name in ("default_address", "is_active"):
                del self.fields[name]
        else:
            del self.fields["store"]
            del self.fields["phone"]
            self.fields["default_address"].choices = [("", "None"), *self._addresses(user)]

    def _addresses(self, user) -> list[tuple[int, str]]:
        from apps.accounts.services.addresses import live_addresses
        from apps.ops_console.new_order import _snapshot

        full = can_view_full_phone(user)
        rows = live_addresses(self.customer.user).order_by("-is_default", "-pk")[:20]
        return [(a.pk, ", ".join(address_lines(_snapshot(a), full=full))) for a in rows]

    def add_service_errors(self, refusal) -> None:
        if not refusal.fields:
            self.add_error(None, refusal.message)
            return
        for key, texts in refusal.fields.items():
            for text in texts:
                self.add_error(key if key in self.fields else None, text)


def _duplicate_id(refusal) -> int | None:
    """The saved entry a DUPLICATE refusal points at (to link to it)."""
    from apps.orders.customer_book import DUPLICATE

    error = refusal.__cause__
    for item in getattr(error, "error_dict", {}).get("phone", []):
        if getattr(item, "code", None) == DUPLICATE:
            return (item.params or {}).get("id")
    return None


def _form_page(request, form, *, customer=None, duplicate_id=None, status=200):
    title = f"Edit {customer.name}" if customer else "Add customer"
    context = ops_context(
        request, title=title, form=form, customer=customer, duplicate_id=duplicate_id
    )
    response = render(request, "ops/customers/form.html", context)
    response.status_code = status
    return response


@ops_view(capability=CAPABILITY)
def customer_new(request):
    user = request.user
    if request.method != "POST":
        return _form_page(request, CustomerForm(user=user))
    form = CustomerForm(request.POST, user=user)
    if not form.is_valid():
        return _form_page(request, form, status=400)
    data = form.cleaned_data
    try:
        customer = order_actions.create_saved_customer(
            data["store"],
            actor=user,
            ip=client_ip(request),
            phone=data["phone"],
            name=data["name"],
            business_name=data.get("business_name") or "",
            gstin=data.get("gstin") or "",
            email=data.get("email") or "",
            notes=data.get("notes") or "",
        )
    except order_actions.ActionRefused as refusal:
        form.add_service_errors(refusal)
        return _form_page(request, form, duplicate_id=_duplicate_id(refusal), status=400)
    messages.success(request, f"Customer {customer.name} saved.")
    return redirect("ops:customer-ledger", customer.pk)


def _saved_or_404(user, customer_id: int):
    from django.core.exceptions import ValidationError

    from apps.orders.customer_book import get_saved_customer

    try:
        return get_saved_customer(user, customer_id)
    except ValidationError:
        raise Http404 from None


@ops_view(capability=CAPABILITY)
def customer_edit(request, customer_id: int):
    user = request.user
    customer = _saved_or_404(user, customer_id)
    if request.method != "POST":
        initial = {
            "name": customer.name,
            "business_name": customer.business_name,
            "gstin": customer.gstin,
            "email": customer.email,
            "notes": customer.notes,
            "default_address": customer.default_address_id,
            "is_active": customer.is_active,
        }
        form = CustomerForm(user=user, customer=customer, initial=initial)
        return _form_page(request, form, customer=customer)
    form = CustomerForm(request.POST, user=user, customer=customer)
    if not form.is_valid():
        return _form_page(request, form, customer=customer, status=400)
    data = form.cleaned_data
    try:
        order_actions.update_saved_customer(
            customer.pk,
            actor=user,
            ip=client_ip(request),
            name=data["name"],
            business_name=data.get("business_name") or "",
            gstin=data.get("gstin") or "",
            email=data.get("email") or "",
            notes=data.get("notes") or "",
            default_address_id=data.get("default_address"),
            is_active=bool(data.get("is_active")),
        )
    except order_actions.ActionRefused as refusal:
        if refusal.status == 404:
            raise Http404 from refusal
        form.add_service_errors(refusal)
        return _form_page(request, form, customer=customer, status=400)
    messages.success(request, "Customer details saved.")
    return redirect("ops:customer-ledger", customer.pk)


# --------------------------------------------------------------------------- ledger


class LedgerFilter(forms.Form):
    date_from = forms.DateField(
        label="From (IST)",
        required=False,
        widget=UnfoldAdminTextInputWidget(attrs={"type": "date"}),
    )
    date_to = forms.DateField(
        label="To (IST)", required=False, widget=UnfoldAdminTextInputWidget(attrs={"type": "date"})
    )


def _dates(request) -> tuple[LedgerFilter, date | None, date | None]:
    form = LedgerFilter(request.GET or None)
    if not form.is_bound or not form.is_valid():
        return form, None, None
    return form, form.cleaned_data.get("date_from"), form.cleaned_data.get("date_to")


def _ledger(request, customer_id: int):
    from django.core.exceptions import ValidationError

    from apps.orders.ledger import customer_ledger

    form, date_from, date_to = _dates(request)
    try:
        ledger = customer_ledger(request.user, customer_id, date_from=date_from, date_to=date_to)
    except ValidationError:
        raise Http404 from None
    return form, ledger


def due_orders(user, customer) -> list:
    """The customer's pay-later orders at the store with money still due (from the service's
    `with_dues`), oldest first."""
    from apps.ops_console.order_payments import scoped_orders

    return list(
        scoped_orders(user)
        .filter(
            user_id=customer.user_id,
            store_id=customer.store_id,
            pay_later=True,
            placed_at__isnull=False,
            amount_due__gt=0,
        )
        .only("id", "order_number", "status", "grand_total", "amount_received", "placed_at")
        .order_by("placed_at", "id")
    )


@ops_view(capability=VIEW)
def customer_ledger(request, customer_id: int):
    form, ledger = _ledger(request, customer_id)
    customer = ledger.customer
    full = can_view_full_phone(request.user)
    dues = due_orders(request.user, customer)
    due_by_order = {order.pk: order.amount_due for order in dues}
    context = ops_context(
        request,
        title=f"Ledger: {customer.name}",
        customer=customer,
        phone=customer.user.phone if full else mask_phone(customer.user.phone),
        ledger=ledger,
        entries=[
            (e, KIND_LABELS.get(e.kind, e.kind), when(e.at), _method_label(e.method))
            for e in ledger.entries
        ],
        due_by_order=due_by_order,
        dues=dues,
        filter_form=form,
        query=request.GET.urlencode(),
        here=request.get_full_path(),
        can_edit=capabilities.allowed(request.user, CAPABILITY),
    )
    return render(request, "ops/customers/ledger.html", context)


@ops_view(capability=VIEW)
def customer_ledger_csv(request, customer_id: int):
    """The ledger as CSV (same entries and dates as the page; cells formula-escaped)."""
    _form, ledger = _ledger(request, customer_id)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="ledger-customer-{ledger.customer.pk}.csv"'
    )
    response.write("﻿")  # Excel reads UTF-8 (₹, names) with a BOM
    writer = csv.writer(response)
    writer.writerow(["Customer", escape_formula(ledger.customer.name)])
    writer.writerow(["Opening balance", ledger.opening_balance])
    writer.writerow(CSV_HEADER)
    for entry in ledger.entries:
        writer.writerow(
            [
                when(entry.at),
                KIND_LABELS.get(entry.kind, entry.kind),
                entry.order_number,
                _method_label(entry.method),
                escape_formula(entry.reference),
                escape_formula(entry.note),
                entry.debit or "",
                entry.credit or "",
                entry.balance,
            ]
        )
    writer.writerow(["Closing balance", ledger.closing_balance])
    writer.writerow(["Total billed", ledger.total_billed])
    writer.writerow(["Total received", ledger.total_received])
    writer.writerow(["Outstanding", ledger.outstanding])
    return response
