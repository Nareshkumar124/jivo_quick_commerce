"""Payments on staff "pay later" orders (08 §2.2, owner decisions 2026-12-11, DL-88).

- `/ops/orders/<id>/payments/`: the order's money (bill, received, due), its payment history and
  the "Record payment" form (amount prefilled with what is due, method, reference, date, note).
  POST records one payment through `orders.staff_payments.record_staff_payment`.
- `/ops/orders/<id>/payments/<payment id>/reverse/`: a recorded payment was a mistake (REVERSAL).
- `/ops/orders/<id>/payments/refund/`: money handed back on an order that needs settlement.
  Both only for `orders.reverse_payment` (Super Admin, Store Manager); the service re-checks.

Nothing here computes money: due, received and "needs settlement" come from the service
helpers (`staff_payments.with_dues`), and every write goes through `order_actions`.
Access: GET (the page and history) is capability `view_ledger` (the `new_order` roles and
Finance, view only: owner decision 2026-12-11); recording a payment (POST) is capability
`new_order` (`orders.create_staff_order`), and a crafted POST without it is a 403. The order is
looked up inside the user's stores first, so another store's order (or its payment) is a 404.
"""

from django import forms
from django.contrib import messages
from django.db.models import F
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from unfold.widgets import UnfoldAdminTextInputWidget

from apps.core.net import client_ip
from apps.ops_console import capabilities, new_order, order_actions
from apps.ops_console.access import ops_view
from apps.ops_console.dates import local_today
from apps.ops_console.pii import can_view_full_phone, customer_label
from apps.ops_console.scoping import scope_to_stores
from apps.ops_console.views import ops_context
from apps.orders.choices import StaffPaymentMethod
from apps.orders.models import Order, OrderPayment, StaffCustomer

# Service error keys -> form fields.
FIELD_FOR_KEY = {"paid_at": "paid_on"}


def _text(label: str, max_length: int, **attrs) -> forms.CharField:
    return forms.CharField(
        label=label,
        required=False,
        max_length=max_length,
        widget=UnfoldAdminTextInputWidget(attrs={"autocomplete": "off", **attrs}),
    )


class PaymentForm(forms.Form):
    """Shape checks only; the service is the authority (amount <= due, date, method)."""

    amount = forms.CharField(
        label="Amount (₹)",
        max_length=20,
        widget=UnfoldAdminTextInputWidget(attrs={"inputmode": "decimal", "autocomplete": "off"}),
    )
    method = forms.ChoiceField(
        label="Paid by",
        choices=StaffPaymentMethod.choices,
        initial=StaffPaymentMethod.CASH,
        widget=forms.RadioSelect,
    )
    reference = _text("Reference (UTR, UPI ref or cheque no.)", 64)
    paid_on = forms.DateField(
        label="Paid on",
        required=False,
        widget=UnfoldAdminTextInputWidget(attrs={"type": "date"}),
    )
    note = _text("Note", 250)
    token = forms.CharField(widget=forms.HiddenInput)

    def clean_token(self) -> str:
        token = self.cleaned_data["token"]
        if not new_order.TOKEN_RE.match(token):
            raise forms.ValidationError("Reload the page and try again.")
        return token

    def add_service_errors(self, refusal) -> None:
        if not refusal.fields:
            self.add_error(None, refusal.message)
            return
        for key, texts in refusal.fields.items():
            name = FIELD_FOR_KEY.get(key, key)
            for text in texts:
                self.add_error(name if name in self.fields else None, text)


class RefundForm(PaymentForm):
    reason = forms.CharField(
        label="Reason", max_length=250, widget=UnfoldAdminTextInputWidget(attrs={"required": True})
    )
    note = None


# --------------------------------------------------------------------------- selectors


def scoped_orders(user):
    """The user's stores' orders with `billable_total`, `amount_due`, `needs_settlement`."""
    from apps.orders.staff_payments import with_dues

    return with_dues(scope_to_stores(Order.objects.all(), user))


def order_for(user, order_id: int) -> Order:
    return get_object_or_404(scoped_orders(user).select_related("store", "user"), pk=order_id)


def payment_rows(order) -> list[OrderPayment]:
    return list(
        OrderPayment.objects.filter(order=order)
        .select_related("recorded_by")
        .annotate(reversal_id=F("reversed_by__id"))
        .order_by("paid_at", "id")
    )


def saved_customer_for(user, order) -> StaffCustomer | None:
    """The store's saved entry for the order's customer (for the ledger link), if any."""
    if not capabilities.allowed(user, capabilities.VIEW_LEDGER):
        return None
    from apps.orders import customer_book

    return (
        customer_book.saved_customers(user, store=order.store_id, include_inactive=True)
        .filter(user_id=order.user_id)
        .first()
    )


def payments_url(order) -> str:
    return reverse("ops:order-payments", args=[order.pk])


def _back(request, order) -> str:
    target = request.POST.get("next") or request.GET.get("next") or ""
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return payments_url(order)


# --------------------------------------------------------------------------- views


def _page(request, order, *, form=None, refund_form=None, status=200):
    user = request.user
    from apps.orders.staff_payments import can_reverse_payment

    can_reverse = can_reverse_payment(user)
    can_record = capabilities.allowed(user, capabilities.NEW_ORDER)
    if form is None and can_record and order.pay_later and order.amount_due > 0:
        form = PaymentForm(
            initial={
                "amount": order.amount_due,
                "method": StaffPaymentMethod.CASH,
                "paid_on": local_today(),
                "token": new_order.new_token(),
            }
        )
    if refund_form is None and can_reverse and order.needs_settlement:
        excess = order.amount_received - order.billable_total
        refund_form = RefundForm(
            initial={
                "amount": excess,
                "method": StaffPaymentMethod.CASH,
                "paid_on": local_today(),
                "token": new_order.new_token(),
            }
        )
    saved = saved_customer_for(user, order)
    nxt = request.GET.get("next") or request.POST.get("next") or ""
    context = ops_context(
        request,
        title=f"Payments: {order.order_number}",
        order=order,
        customer=customer_label(order.user, full=can_view_full_phone(user)),
        payments=payment_rows(order),
        form=form,
        refund_form=refund_form if can_reverse and order.needs_settlement else None,
        can_reverse=can_reverse,
        can_record=can_record,
        saved=saved,
        next=nxt,
        order_url=reverse("admin:orders_order_change", args=[order.pk]),
    )
    response = render(request, "ops/orders/payments.html", context)
    response.status_code = status
    return response


@ops_view(capability=capabilities.VIEW_LEDGER)
def order_payments(request, order_id: int):
    """GET: the payments page. POST: record a payment (re-render with inline errors); a
    view-only role (Finance) gets a 403."""
    order = order_for(request.user, order_id)
    if request.method != "POST":
        return _page(request, order)
    if not capabilities.allowed(request.user, capabilities.NEW_ORDER):
        return _refused_403(request)
    form = PaymentForm(request.POST)
    if not form.is_valid():
        return _page(request, order, form=form, status=400)
    data = form.cleaned_data
    try:
        record = order_actions.record_payment(
            order,
            actor=request.user,
            ip=client_ip(request),
            amount=data["amount"].strip().replace(",", ""),
            method=data["method"],
            reference=data.get("reference") or "",
            note=data.get("note") or "",
            paid_at=data.get("paid_on"),
            client_token=data["token"],
        )
    except order_actions.ActionUnavailable:
        form.add_error(None, order_actions.MSG_UNAVAILABLE)
        return _page(request, order, form=form, status=501)
    except order_actions.ActionRefused as refusal:
        if refusal.status == 404:
            raise Http404 from refusal
        if refusal.status == 403:
            return _refused_403(request)
        form.add_service_errors(refusal)
        order = order_for(request.user, order_id)
        return _page(request, order, form=form, status=refusal.status)
    if record.created:
        messages.success(request, f"Payment recorded on {order.order_number}.")
    else:
        messages.info(request, "This payment was already recorded from this form.")
    return redirect(_back(request, order))


def _refused_403(request):
    from apps.ops_console.access import forbidden

    return forbidden(request, "Your role cannot do this.")


@ops_view(capability=capabilities.NEW_ORDER)
@require_POST
def payment_reverse(request, order_id: int, payment_id: int):
    """A recorded payment was a mistake: a REVERSAL (Super Admin, Store Manager)."""
    order = order_for(request.user, order_id)
    get_object_or_404(OrderPayment.objects.filter(order=order), pk=payment_id)
    reason = (request.POST.get("reason") or "").strip()
    try:
        order_actions.reverse_payment(
            payment_id, actor=request.user, reason=reason, ip=client_ip(request)
        )
    except order_actions.ActionRefused as refusal:
        if refusal.status == 403:
            return _refused_403(request)
        if refusal.status == 404:
            raise Http404 from refusal
        messages.error(request, refusal.message)
        return redirect(payments_url(order))
    messages.success(request, "Payment reversed.")
    return redirect(_back(request, order))


@ops_view(capability=capabilities.NEW_ORDER)
@require_POST
def payment_refund(request, order_id: int):
    """Money handed back on an order that needs settlement (Super Admin, Store Manager)."""
    order = order_for(request.user, order_id)
    form = RefundForm(request.POST)
    if not form.is_valid():
        return _page(request, order, refund_form=form, status=400)
    data = form.cleaned_data
    try:
        order_actions.refund_payment(
            order,
            actor=request.user,
            ip=client_ip(request),
            amount=data["amount"].strip().replace(",", ""),
            method=data["method"],
            reason=data["reason"],
            reference=data.get("reference") or "",
            paid_at=data.get("paid_on"),
            client_token=data["token"],
        )
    except order_actions.ActionRefused as refusal:
        if refusal.status == 403:
            return _refused_403(request)
        if refusal.status == 404:
            raise Http404 from refusal
        form.add_service_errors(refusal)
        return _page(request, order, refund_form=form, status=refusal.status)
    messages.success(request, f"Refund recorded on {order.order_number}.")
    return redirect(_back(request, order))
