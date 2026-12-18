"""Orders admin detail actions (`OrderAdmin.actions_detail`), as a mixin of `OrderAdmin`."""

from django.contrib import messages
from django.contrib.admin.utils import unquote
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import reverse
from unfold.decorators import action

from apps.ops_console import capabilities, once, order_actions
from apps.ops_console.dates import ist_when
from apps.ops_console.forms import EtaForm, ManualRefundForm, eta_input_value
from apps.ops_console.money import inr
from apps.ops_console.new_order import complete_message
from apps.ops_console.params import parse_ascii_id
from apps.orders import staff_payments
from apps.orders.admin.common import (
    ETA_CHANGEABLE,
    ETA_SHIFTS,
    NOT_PAID_YET,
)
from apps.orders.choices import (
    STAFF_DUE_STATUSES,
    Fulfilment,
    OrderStatus,
    StorePaymentMode,
)


def _payable(order_status: str, payment_status: str) -> bool:
    """Money still due on a pay-later order (any time before or after delivery, DL-88)."""
    return payment_status in STAFF_DUE_STATUSES and order_status not in staff_payments.NOT_BILLABLE


class OrderDetailActionsMixin:
    """The order page's detail actions: change delivery time, complete order, mark paid, issue
    refund. Each is a thin wrapper around a backend service (`ops_console.order_actions`)."""

    # ---------------------------------------------------------------- delivery time (08 §8)

    def has_change_delivery_time_permission(self, request, object_id=None) -> bool:
        """05 §3: whoever may accept (packing console, `orders.process_order`) may change the
        promised time, on an order of their stores, before rider pickup. The service re-checks
        the role, the scope and the state."""
        if not (
            self.has_view_permission(request)
            and capabilities.allowed(request.user, capabilities.PACKING)
            and order_actions.available(order_actions.SET_ETA)
        ):
            return False
        if object_id is None:
            return True
        order_id = parse_ascii_id(str(object_id))
        current = (
            self.get_queryset(request).filter(pk=order_id).values_list("status", flat=True).first()
            if order_id is not None
            else None
        )
        # An order outside the user's stores: the view answers 404 (IDOR rule), not 403.
        return current is None or current in ETA_CHANGEABLE

    @action(
        description="Change delivery time",
        url_path="delivery-time",
        permissions=["change_delivery_time"],
    )
    def change_delivery_time(self, request, object_id):
        if not self.has_change_delivery_time_permission(request):
            raise PermissionDenied
        # Scoped first: another store's order is a 404, never fetched and then checked.
        order = get_object_or_404(self.get_queryset(request), pk=unquote(object_id))
        back = reverse("admin:orders_order_change", args=[order.pk])
        current = order.eta_at or order_actions.default_eta_at()
        form = EtaForm(request.POST or None, initial={"eta_at": current})
        if request.method == "POST" and form.is_valid():
            eta_at = form.cleaned_data["eta_at"]
            shift = ETA_SHIFTS.get(request.POST.get("shift", ""))
            if shift is not None:
                # Quick buttons (-1 hour, +1 hour, +1 day): move the time, save nothing yet.
                data = form.data.copy()
                data["eta_at"] = eta_input_value(eta_at + shift)
                form = EtaForm(data)
            else:
                try:
                    order_actions.set_eta(
                        order, eta_at, actor=request.user, reason=form.cleaned_data["reason"]
                    )
                except order_actions.ActionRefused as refusal:
                    field = "eta_at" if "eta_at" in refusal.fields else None
                    if refusal.code == order_actions.INVALID and "reason" in refusal.fields:
                        field = "reason"
                    form.add_error(field, refusal.message)
                else:
                    self.message_user(
                        request,
                        f"Order {order.order_number}: promised delivery is now "
                        f"{ist_when(eta_at)} (IST). The customer is told.",
                        messages.SUCCESS,
                    )
                    return HttpResponseRedirect(back)
        context = {
            **self.admin_site.each_context(request),
            "opts": self.opts,
            "title": f"Delivery time {order.order_number}",
            "order": order,
            "form": form,
            "current": ist_when(order.eta_at) or "-",
            "changeable": order.status in ETA_CHANGEABLE,
            "back": back,
        }
        request.current_app = self.admin_site.name
        return TemplateResponse(request, "admin/orders/order/delivery_time.html", context)

    # ---------------------------------------------------------------- complete (08 T15)

    def has_complete_order_permission(self, request, object_id=None) -> bool:
        """Shown only on a PACKED no-rider order of the user's stores, for staff who may
        complete store sales; the service re-checks the role, the scope and the state."""
        if not (
            self.has_view_permission(request)
            and capabilities.allowed(request.user, capabilities.NEW_ORDER)
            and order_actions.available(order_actions.COMPLETE_SELF_ORDER)
        ):
            return False
        if object_id is None:
            return True
        order_id = parse_ascii_id(str(object_id))
        state = (
            self.get_queryset(request)
            .filter(pk=order_id)
            .values_list("fulfilment", "status")
            .first()
            if order_id is not None
            else None
        )
        # An order outside the user's stores: the view answers 404 (IDOR rule), not 403.
        return state is None or state == (Fulfilment.SELF, OrderStatus.PACKED)

    @action(description="Complete order", url_path="complete", permissions=["complete_order"])
    def complete_order(self, request, object_id):
        if not self.has_complete_order_permission(request):
            raise PermissionDenied
        # Scoped first: another store's order is a 404, never fetched and then checked.
        order = get_object_or_404(self.get_queryset(request), pk=unquote(object_id))
        back = reverse("admin:orders_order_change", args=[order.pk])
        error = ""
        modes = list(StorePaymentMode.choices)
        allowed_modes = set(StorePaymentMode.values)
        chosen = order.store_payment_mode or StorePaymentMode.CASH
        if order.pay_later:
            # 08 §2.2 pay later: hand over without money (stays "Payment pending").
            modes.append((NOT_PAID_YET, "Not paid yet (pay later)"))
            allowed_modes.add(NOT_PAID_YET)
            chosen = order.store_payment_mode or NOT_PAID_YET
        if request.method == "POST":
            chosen = request.POST.get("payment_mode", "")
            if chosen not in allowed_modes:
                error = "Choose how the customer paid: cash or UPI at the store."
            else:
                from apps.core.net import client_ip

                try:
                    done = order_actions.complete_self_order(
                        order, actor=request.user, payment_mode=chosen, ip=client_ip(request)
                    )
                except order_actions.ActionRefused as refusal:
                    error = refusal.message
                else:
                    self.message_user(request, complete_message(done), messages.SUCCESS)
                    return HttpResponseRedirect(back)
        context = {
            **self.admin_site.each_context(request),
            "opts": self.opts,
            "title": f"Complete {order.order_number}",
            "order": order,
            "grand_total": inr(order.grand_total),
            "modes": modes,
            "chosen": chosen,
            "error": error,
            "can_complete": order.fulfilment == Fulfilment.SELF
            and order.status == OrderStatus.PACKED,
            "back": back,
        }
        request.current_app = self.admin_site.name
        return TemplateResponse(request, "admin/orders/order/complete.html", context)

    # ---------------------------------------------------------------- no rider (08 §2.2)

    def has_switch_no_rider_permission(self, request, object_id=None) -> bool:
        """Shown on a cash (COD) rider order of the user's stores that a rider has not picked
        up yet (accepted, packing or packed), for staff who may make staff orders; the service
        (`store_ops.set_no_rider`) re-checks the role, the scope, the payment and the state."""
        if not (
            self.has_view_permission(request)
            and capabilities.allowed(request.user, capabilities.NEW_ORDER)
            and order_actions.available(order_actions.SET_NO_RIDER)
        ):
            return False
        if object_id is None:
            return True
        order_id = parse_ascii_id(str(object_id))
        order = (
            self.get_queryset(request)
            .filter(pk=order_id)
            .only("fulfilment", "payment_method", "status")
            .first()
            if order_id is not None
            else None
        )
        # An order outside the user's stores: the view answers 404 (IDOR rule), not 403.
        return order is None or (
            order.status != OrderStatus.PLACED and order_actions.no_rider_possible(order)
        )

    @action(
        description="Switch to no rider",
        url_path="no-rider",
        permissions=["switch_no_rider"],
    )
    def switch_no_rider(self, request, object_id):
        if not self.has_switch_no_rider_permission(request):
            raise PermissionDenied
        # Scoped first: another store's order is a 404, never fetched and then checked.
        order = get_object_or_404(self.get_queryset(request), pk=unquote(object_id))
        back = reverse("admin:orders_order_change", args=[order.pk])
        error = ""
        possible = order.status != OrderStatus.PLACED and order_actions.no_rider_possible(order)
        if request.method == "POST":
            try:
                order_actions.set_no_rider(order, actor=request.user)
            except order_actions.ActionRefused as refusal:
                error = refusal.message
            else:
                self.message_user(
                    request,
                    f"Order {order.order_number}: no rider, the store delivers it. "
                    "Complete it here once it is packed, delivered and paid.",
                    messages.SUCCESS,
                )
                return HttpResponseRedirect(back)
        context = {
            **self.admin_site.each_context(request),
            "opts": self.opts,
            "title": f"No rider {order.order_number}",
            "order": order,
            "grand_total": inr(order.grand_total),
            "error": error,
            "possible": possible,
            "back": back,
        }
        request.current_app = self.admin_site.name
        return TemplateResponse(request, "admin/orders/order/no_rider.html", context)

    # ---------------------------------------------------------------- mark paid (08 §2.2)

    def has_mark_paid_permission(self, request, object_id=None) -> bool:
        """Pay later: shown on an order of the user's stores with money still due ("Payment
        pending" or "Partly paid", not cancelled; any time since DL-88), for staff who may make
        staff orders; the service re-checks everything."""
        if not (
            self.has_view_permission(request)
            and capabilities.allowed(request.user, capabilities.NEW_ORDER)
            and order_actions.available(order_actions.MARK_STAFF_ORDER_PAID)
        ):
            return False
        if object_id is None:
            return True
        order_id = parse_ascii_id(str(object_id))
        state = (
            self.get_queryset(request)
            .filter(pk=order_id)
            .values_list("status", "payment_status", "pay_later")
            .first()
            if order_id is not None
            else None
        )
        # An order outside the user's stores: the view answers 404 (IDOR rule), not 403.
        if state is None:
            return True
        if request.method == "POST":
            # A repeat (double click) on an order already paid reaches the idempotent service.
            return state[2]
        return _payable(state[0], state[1])

    @action(description="Mark paid", url_path="mark-paid", permissions=["mark_paid"])
    def mark_paid(self, request, object_id):
        """08 §2.2 pay later: record how a delivered pay-later order was paid (Cash / UPI)
        through `orders.services.mark_staff_order_paid` (idempotent; audit `order.mark_paid`)."""
        if not self.has_view_permission(request) or not capabilities.allowed(
            request.user, capabilities.NEW_ORDER
        ):
            raise PermissionDenied
        # Scoped first: another store's order is a 404, never fetched and then checked.
        order = get_object_or_404(self.get_queryset(request), pk=unquote(object_id))
        back = reverse("admin:orders_order_change", args=[order.pk])
        error = ""
        chosen = StorePaymentMode.CASH
        if request.method == "POST":
            chosen = request.POST.get("mode", "")
            if chosen not in StorePaymentMode.values:
                error = "Choose how the customer paid: cash or UPI."
            else:
                from apps.core.net import client_ip

                try:
                    order_actions.mark_staff_order_paid(
                        order, actor=request.user, mode=chosen, ip=client_ip(request)
                    )
                except order_actions.ActionRefused as refusal:
                    error = refusal.message
                else:
                    self.message_user(
                        request,
                        f"Order {order.order_number} marked paid ({inr(order.grand_total)}).",
                        messages.SUCCESS,
                    )
                    return HttpResponseRedirect(back)
        context = {
            **self.admin_site.each_context(request),
            "opts": self.opts,
            "title": f"Mark {order.order_number} paid",
            "order": order,
            "grand_total": inr(order.grand_total),
            "modes": StorePaymentMode.choices,
            "chosen": chosen,
            "error": error,
            "can_mark": _payable(order.status, order.payment_status),
            "due": inr(staff_payments.amount_due(order)),
            "payments_url": reverse("ops:order-payments", args=[order.pk]),
            "back": back,
        }
        request.current_app = self.admin_site.name
        return TemplateResponse(
            request, "admin/orders/order/mark_paid.html", context, status=400 if error else 200
        )

    # ---------------------------------------------------------------- payments (DL-88)

    def has_record_payment_permission(self, request, object_id=None) -> bool:
        """The Ops Console payments page of a pay-later order (record, history, reversal). It
        scopes the order itself (another store's order is a 404 there). Finance opens it view
        only (capability `view_ledger`, owner decision 2026-12-11)."""
        if not (
            self.has_view_permission(request)
            and capabilities.allowed(request.user, capabilities.VIEW_LEDGER)
        ):
            return False
        if object_id is None:
            return True
        order_id = parse_ascii_id(str(object_id))
        return (
            order_id is not None
            and self.get_queryset(request).filter(pk=order_id, pay_later=True).exists()
        )

    @action(description="Payments", url_path="payments", permissions=["record_payment"])
    def record_payment(self, request, object_id):
        order = get_object_or_404(self.get_queryset(request), pk=unquote(object_id))
        return HttpResponseRedirect(reverse("ops:order-payments", args=[order.pk]))

    # ---------------------------------------------------------------- refund (BUG-0010)

    def has_issue_refund_permission(self, request, object_id=None) -> bool:
        return (
            self.has_view_permission(request)
            and capabilities.allowed(request.user, capabilities.ISSUE_REFUND)
            and order_actions.available(order_actions.MANUAL_REFUND)
        )

    @action(description="Issue refund", url_path="refund", permissions=["issue_refund"])
    def issue_refund(self, request, object_id):
        if not self.has_issue_refund_permission(request):
            raise PermissionDenied
        # Scoped first: another store's order is a 404, never fetched and then checked.
        order = get_object_or_404(self.get_queryset(request), pk=unquote(object_id))
        back = reverse("admin:orders_order_change", args=[order.pk])
        refundable = order_actions.refundable(order)
        form = ManualRefundForm(
            request.POST or None,
            refundable=refundable,
            initial={"once": once.new_token(once.MANUAL_REFUND)},
        )
        if request.method == "POST" and form.is_valid():
            if not once.consume(request.user, once.MANUAL_REFUND, form.cleaned_data["once"]):
                form.add_error(None, once.MSG_REUSED)
            else:
                amount = form.cleaned_data["amount"]
                try:
                    refund = order_actions.manual_refund(
                        order, amount, actor=request.user, note=form.cleaned_data["note"]
                    )
                except order_actions.ActionRefused as refusal:
                    form.add_error(
                        "amount" if refusal.code == order_actions.INVALID else None,
                        refusal.message,
                    )
                else:
                    self.message_user(
                        request,
                        f"Refund of {inr(refund.amount)} started for {order.order_number}. "
                        "The customer gets it in 5-7 working days.",
                        messages.SUCCESS,
                    )
                    return HttpResponseRedirect(back)
        if request.method == "POST":
            # A fresh token for the next attempt (a consumed or refused one cannot be reused).
            data = form.data.copy()
            data["once"] = once.new_token(once.MANUAL_REFUND)
            form.data = data
        context = {
            **self.admin_site.each_context(request),
            "opts": self.opts,
            "title": f"Refund {order.order_number}",
            "order": order,
            "form": form,
            "refundable": refundable,
            "refundable_display": inr(refundable),
            "grand_total": inr(order.grand_total),
            "amount_paid": inr(getattr(order, "amount_paid", None)),
            "amount_refunded": inr(order.amount_refunded),
            "is_online": order.payment_method == "ONLINE",
            "back": back,
        }
        request.current_app = self.admin_site.name
        return TemplateResponse(request, "admin/orders/order/refund.html", context)
