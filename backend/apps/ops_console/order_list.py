"""All orders (Ops Console `/ops/orders/`): every order, app and staff-made, newest first, with
search, filters and server-side pagination (`tables.DataTable`).

Read only. Access: `orders.view_order` (05 §3 order view roles, the same as the admin order
list). The queryset is scoped to the requester's stores first (`scope_to_stores`), so another
store's order never appears. Store Manager and Store Staff see masked phones, and they cannot
search by phone or email (a search would reveal the hidden digits).
"""

from datetime import timedelta

from django.db.models import Q
from django.shortcuts import render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.text import Truncator

from apps.ops_console import capabilities, status
from apps.ops_console.access import ops_view
from apps.ops_console.dates import DISPLAY_TZ, local_day_start
from apps.ops_console.money import inr
from apps.ops_console.params import parse_ascii_id
from apps.ops_console.pii import (
    can_view_full_phone,
    customer_label,
    person_label,
    visible_order_note,
)
from apps.ops_console.scoping import scope_to_stores, visible_stores
from apps.ops_console.tables import Column, DataTable, DateFilter, Filter
from apps.ops_console.views import ops_context
from apps.orders.choices import Fulfilment, OrderStatus, PaymentMethod, PaymentStatus
from apps.orders.models import Order
from apps.orders.staff_payments import with_dues

PERMISSION = "orders.view_order"
PER_PAGE = 50
REMARKS_PREVIEW = 60  # characters of the remarks shown under the order number
APP = "app"
STAFF = "staff"
SOURCE_CHOICES = [(APP, "App"), (STAFF, "Staff")]


def _badge(kind: str, code: str) -> str:
    return render_to_string(
        "ops/components/status_badge.html", {"badge": status.badge_for(kind, code)}
    )


def _order_link(order, *, full: bool = False) -> str:
    link = format_html(
        '<a class="font-semibold text-primary-600 dark:text-primary-500" href="{}">{}</a>',
        reverse("admin:orders_order_change", args=[order.pk]),
        order.order_number,
    )
    note = visible_order_note(order, full=full)
    if not note:
        return link
    # The remarks (staff remarks or the customer's note), cut short; the full text on hover.
    return format_html(
        '{}<span class="block ops-text-secondary text-xs whitespace-normal"'
        ' title="{}" data-testid="remarks-{}">{}</span>',
        link,
        note,
        order.order_number,
        Truncator(" ".join(note.split())).chars(REMARKS_PREVIEW),
    )


def _when(order) -> str:
    moment = order.placed_at or order.created_at
    return timezone.localtime(moment, DISPLAY_TZ).strftime("%d %b %Y, %H:%M") if moment else "-"


def _source(order) -> str:
    if order.created_by_staff_id is None:
        if order.fulfilment == Fulfilment.SELF:
            # 08 §2.2 "no rider" on an app order: the store delivers it.
            return format_html(
                'App<span class="block text-xs ops-text-secondary" data-testid="no-rider-{}">'
                "No rider</span>",
                order.order_number,
            )
        return "App"
    return format_html(
        'Staff<span class="block text-xs ops-text-secondary">{}</span>',
        person_label(order.created_by_staff, full=False),
    )


def _payment(order, *, can_mark: bool = False, can_view: bool = False) -> str:
    cell = format_html(
        '<span class="block text-xs ops-text-secondary">{}</span>{}',
        PaymentMethod(order.payment_method).label
        if order.payment_method in PaymentMethod.values
        else order.payment_method,
        _badge(status.ORDER_PAYMENT, order.payment_status),
    )
    if order.needs_settlement:
        cell = format_html(
            '{}<span class="block text-red-600 text-xs dark:text-red-400"'
            ' data-testid="needs-settlement-{}">Needs settlement</span>',
            cell,
            order.order_number,
        )
    if can_view and not can_mark and order.pay_later:
        # Finance (view only, owner decision 2026-12-11): the payment history, no recording.
        cell = format_html(
            '{}<a class="block font-semibold mt-1 text-primary-600 text-xs dark:text-primary-500"'
            ' href="{}" data-testid="payments-{}">Payments</a>',
            cell,
            reverse("ops:order-payments", args=[order.pk]),
            order.order_number,
        )
    if can_mark and order.pay_later and (order.amount_due > 0 or order.needs_settlement):
        # 08 §2.2 pay later (DL-88): the order's payments page (record / history; POST + CSRF
        # there; the service re-checks the scope and the amount due).
        cell = format_html(
            '{}<a class="block font-semibold mt-1 text-primary-600 text-xs dark:text-primary-500"'
            ' href="{}" data-testid="record-payment-{}">Record payment</a>',
            cell,
            reverse("ops:order-payments", args=[order.pk]),
            order.order_number,
        )
    return cell


def _received(order) -> str:
    return inr(order.amount_received) if order.pay_later else "-"


def _due(order) -> str:
    return inr(order.amount_due) if order.pay_later else "-"


def _source_filter(queryset, value):
    if value == APP:
        return queryset.filter(created_by_staff__isnull=True)
    if value == STAFF:
        return queryset.filter(created_by_staff__isnull=False)
    return queryset


def _date_from(queryset, day):
    start = local_day_start(day)
    return queryset.filter(
        Q(placed_at__gte=start) | Q(placed_at__isnull=True, created_at__gte=start)
    )


def _date_to(queryset, day):
    end = local_day_start(day + timedelta(days=1))
    return queryset.filter(Q(placed_at__lt=end) | Q(placed_at__isnull=True, created_at__lt=end))


def _store_filter(queryset, value):
    store_id = parse_ascii_id(value)
    return queryset.filter(store_id=store_id) if store_id is not None else queryset.none()


def orders_table(request) -> dict:
    user = request.user
    full = can_view_full_phone(user)
    can_mark = capabilities.allowed(user, capabilities.NEW_ORDER)
    can_view = capabilities.allowed(user, capabilities.VIEW_LEDGER)
    queryset = (
        with_dues(scope_to_stores(Order.objects.all(), user))
        .select_related("user", "store", "created_by_staff")
        .order_by("-created_at", "-id")
    )
    filters = [
        Filter(
            "payment_status",
            "Payment status",
            PaymentStatus.choices,
            lambda qs, value: qs.filter(payment_status=value),
        ),
        Filter("source", "Source", SOURCE_CHOICES, _source_filter),
        Filter(
            "status",
            "Order status",
            [(code, status.badge_for(status.ORDER, code).label) for code in OrderStatus.values],
            lambda qs, value: qs.filter(status=value),
        ),
        DateFilter("date_from", "From (IST)", _date_from),
        DateFilter("date_to", "To (IST)", _date_to),
    ]
    stores = list(visible_stores(user).only("pk", "code", "name").order_by("code"))
    if len(stores) > 1:
        filters.append(
            Filter(
                "store",
                "Store",
                [(str(store.pk), f"{store.code} {store.name}") for store in stores],
                _store_filter,
            )
        )
    search_fields = ["order_number", "user__name"]
    if full:
        search_fields += ["user__phone", "user__email"]
    return DataTable(
        request,
        queryset,
        table_id="order-list",
        url=reverse("ops:order-list-rows"),
        columns=[
            Column("Order", lambda o: _order_link(o, full=full), css="whitespace-nowrap"),
            Column("Customer", lambda o: customer_label(o.user, full=full)),
            Column("Date (IST)", _when, css="whitespace-nowrap"),
            Column("Source", _source),
            Column("Store", lambda o: o.store.code, css="whitespace-nowrap"),
            Column("Payment", lambda o: _payment(o, can_mark=can_mark, can_view=can_view)),
            Column("Status", lambda o: _badge(status.ORDER, o.status)),
            Column("Total", lambda o: inr(o.grand_total), css="text-right whitespace-nowrap"),
            Column("Received", _received, css="text-right whitespace-nowrap"),
            Column("Due", _due, css="text-right whitespace-nowrap"),
        ],
        search_fields=search_fields,
        search_placeholder=(
            "Order number, customer name, phone or email" if full else "Order number or name"
        ),
        filters=filters,
        per_page=PER_PAGE,
        empty_title="No orders found",
        empty_message="Try another search or clear the filters.",
    ).context()


@ops_view(PERMISSION)
def order_list(request):
    return render(
        request,
        "ops/orders/list.html",
        ops_context(request, title="All orders", table=orders_table(request)),
    )


@ops_view(PERMISSION)
def order_list_rows(request):
    return render(
        request, "ops/components/data_table_results.html", {"table": orders_table(request)}
    )
