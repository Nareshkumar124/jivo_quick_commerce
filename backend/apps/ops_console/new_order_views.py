"""Ops Console manual orders (08 §2.2 T2s / T15; 05 §1.6, §3 "Manual orders").

- `/ops/orders/new/`: the "New order" form. GET renders it; POST places the order through
  `orders.services.place_staff_order` (via `order_actions`) and redirects to the order page.
  A refusal renders the form again with the service's messages next to the fields.
- HTMX partials of the form: product search, the lines + live bill (from
  `orders.services.staff_order_bill`; nothing saved), the customer's saved addresses and the free
  riders of the store. Phones travel in POST bodies, never in URLs (server logs).
- `/ops/orders/<id>/complete/`: "Complete order" (T15) for a PACKED no-rider order, from the
  packing console. The order is looked up inside the user's stores first (another store's order
  is a 404).

Access: capability `new_order` (`orders.create_staff_order`: Super Admin, Ops, Store Manager
own stores). The services re-check the role and the store scope.
"""

from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from unfold.widgets import UnfoldAdminSelectWidget

from apps.core.net import client_ip
from apps.ops_console import capabilities, new_order, order_actions, responses
from apps.ops_console.access import ops_view
from apps.ops_console.scoping import scope_to_stores
from apps.ops_console.views import ops_context
from apps.orders.models import Order
from apps.orders.services import can_set_custom_price

TITLE = "New order"
PAYMENT_MODES = frozenset({new_order.CASH, new_order.UPI})


def _store(request, source) -> object | None:
    return new_order.store_for(request.user, source.get("store"))


def _bill(request, store, lines: list[dict], fulfilment: str, remove_offer: bool = False) -> dict:
    """The lines + bill partial's context: the service's `CartState`, or its refusal.

    A refused custom price (no permission, above MRP, not a number) must not hide the lines, or
    staff could not fix it: the bill is shown at the normal prices, the typed price stays in its
    input and the service's message sits on that line (or above the lines).

    `remove_offer` (08 §2.2): the "Remove offer" checkbox; the bill then has no free cartons."""
    context = {
        "remove_offer": remove_offer,
        "lines": lines,
        "state": None,
        "bill_error": "",
        "store": store,
        "can_price": can_set_custom_price(request.user),
        "priced_lines": [],
        "price_refused": False,
    }
    if store is None:
        context["bill_error"] = "Choose a store first."
        return context
    if fulfilment not in (new_order.SELF, new_order.RIDER):
        fulfilment = new_order.SELF
    context["fulfilment"] = fulfilment
    typed = {line["variant_id"]: line["unit_price"] for line in lines if "unit_price" in line}
    price_error = ""
    try:
        state = order_actions.staff_order_bill(
            store.pk, lines, actor=request.user, fulfilment=fulfilment, remove_offer=remove_offer
        )
    except order_actions.ActionUnavailable:
        context["bill_error"] = order_actions.MSG_UNAVAILABLE
        return context
    except order_actions.ActionRefused as refusal:
        if not typed:
            context["bill_error"] = refusal.message
            return context
        price_error = refusal.message
        plain = [{k: v for k, v in line.items() if k != "unit_price"} for line in lines]
        try:
            state = order_actions.staff_order_bill(
                store.pk,
                plain,
                actor=request.user,
                fulfilment=fulfilment,
                remove_offer=remove_offer,
            )
        except order_actions.ActionRefused as again:
            context["bill_error"] = again.message
            return context
        context["price_refused"] = True
    context["state"] = state
    placed = False
    for line in state.lines:
        name = f"{line.variant.product.name} {line.variant.name}"
        error = ""
        if price_error and line.variant.pk in typed and name in price_error:
            error, placed = price_error, True
        context["priced_lines"].append(
            {
                "line": line,
                "value": typed.get(line.variant.pk, line.billed_price),
                "error": error,
            }
        )
    if price_error and not placed:
        context["bill_error"] = price_error
    return context


def _customer(request, phone: str, selected: str, *, store=None, saved_id=None) -> dict:
    """The customer partial's context: the picked saved customer (DL-88), else who the typed
    phone belongs to; and their saved addresses (a saved customer's default is preselected)."""
    saved = new_order.lookup_saved(request.user, store, saved_id) if saved_id else None
    if saved is not None:
        if not selected and saved.default_address_id is not None:
            selected = str(saved.default_address_id)
        return {
            "lookup": saved,
            "phone_typed": True,
            "selected": selected,
            "new_value": new_order.NEW_ADDRESS,
            "saved_id": saved.saved.pk,
        }
    return {
        "lookup": new_order.lookup_customer(request.user, phone),
        "phone_typed": bool((phone or "").strip()),
        "selected": selected,
        "new_value": new_order.NEW_ADDRESS,
        "saved_id": "",
    }


def _riders(request, store, selected) -> dict:
    """The rider partial's context: the select of free riders (unfold's select styling)."""
    riders = new_order.free_riders(request.user, store)
    choices = [("", "No rider now: dispatch finds one")] + [
        (str(row.rider.pk), row.label) for row in riders
    ]
    widget = UnfoldAdminSelectWidget(choices=choices)
    return {
        "store": store,
        "riders": riders,
        "rider_select": widget.render(
            "rider", str(selected or ""), attrs={"id": "id_rider", "data-testid": "rider"}
        ),
        "can_dispatch": capabilities.allowed(request.user, capabilities.DISPATCH),
    }


def _page(request, form, *, store, lines, line_errors=(), status=200) -> HttpResponse:
    fulfilment = form["fulfilment"].value() or new_order.SELF
    data = form.data if form.is_bound else {}
    context = ops_context(
        request,
        title=TITLE,
        form=form,
        line_errors=list(line_errors),
        customer=_customer(
            request,
            data.get("customer_phone", ""),
            data.get("address", ""),
            store=store,
            saved_id=data.get("saved_customer"),
        ),
        rider_panel=_riders(request, store, data.get("rider", "")),
        **_bill(request, store, lines, fulfilment, new_order.wants_no_offer(data)),
    )
    response = render(request, "ops/orders/new.html", context)
    response.status_code = status
    return response


@ops_view(capability=capabilities.NEW_ORDER)
def new_order_page(request):
    user = request.user
    if request.method != "POST":
        form = new_order.NewOrderForm(user=user, initial={"token": new_order.new_token()})
        store = form.stores[0] if len(form.stores) == 1 else None
        return _page(request, form, store=store, lines=[])

    store = _store(request, request.POST)
    form = new_order.NewOrderForm(request.POST, user=user)
    lines = new_order.parse_lines(request.POST)
    if not form.is_valid():
        return _page(request, form, store=store, lines=lines, status=400)
    try:
        placement = order_actions.place_staff_order(
            form.cleaned_data["store"],
            actor=user,
            ip=client_ip(request),
            **form.service_kwargs(lines),
        )
    except order_actions.ActionUnavailable:
        form.add_error(None, order_actions.MSG_UNAVAILABLE)
        return _page(request, form, store=store, lines=lines, status=501)
    except order_actions.ActionRefused as refusal:
        line_errors = form.add_service_errors(refusal.fields, refusal.message)
        return _page(
            request, form, store=store, lines=lines, line_errors=line_errors, status=refusal.status
        )
    order = placement.order
    if placement.created:
        messages.success(
            request,
            f"Order {order.order_number} placed. Accept and pack it in the packing console.",
        )
    else:
        messages.info(request, f"Order {order.order_number} was already placed from this form.")
    return redirect("admin:orders_order_change", order.pk)


@ops_view(capability=capabilities.NEW_ORDER)
@require_POST
def new_order_bill(request):
    """HTMX: the lines and the live bill for the posted form (`add` / `minus`: + / - one unit
    of a variant). Nothing is saved or reserved."""
    store = _store(request, request.POST)
    lines = new_order.parse_lines(
        request.POST, add=request.POST.get("add"), minus=request.POST.get("minus")
    )
    fulfilment = request.POST.get("fulfilment") or new_order.SELF
    remove_offer = new_order.wants_no_offer(request.POST)
    context = {"request": request, **_bill(request, store, lines, fulfilment, remove_offer)}
    return render(request, "ops/partials/new_order_lines.html", context)


@ops_view(capability=capabilities.NEW_ORDER)
def new_order_products(request):
    """HTMX: the chosen store's products matching `q` (name, size or SKU)."""
    store = _store(request, request.GET)
    hits = new_order.search_products(store, request.GET.get("q", "")) if store else []
    context = {"request": request, "store": store, "hits": hits, "q": request.GET.get("q", "")}
    return render(request, "ops/partials/new_order_products.html", context)


@ops_view(capability=capabilities.NEW_ORDER)
@require_POST
def new_order_customer(request):
    """HTMX: who the typed phone belongs to and their saved addresses (rider orders)."""
    context = {
        "request": request,
        **_customer(
            request,
            request.POST.get("customer_phone", ""),
            request.POST.get("address", ""),
            store=_store(request, request.POST),
            saved_id=request.POST.get("saved_customer"),
        ),
    }
    return render(request, "ops/partials/new_order_customer.html", context)


@ops_view(capability=capabilities.NEW_ORDER)
@require_POST
def new_order_saved_customers(request):
    """HTMX: the chosen store's saved customers matching `q` (name, business or phone). POST,
    so a typed phone never lands in a URL (server logs)."""
    store = _store(request, request.POST)
    query = request.POST.get("saved_q", "")
    context = {
        "request": request,
        "store": store,
        "hits": new_order.search_saved(request.user, store, query),
        "typed": bool(query.strip()),
    }
    return render(request, "ops/partials/new_order_saved_hits.html", context)


@ops_view(capability=capabilities.NEW_ORDER)
def new_order_riders(request):
    """HTMX: the rider select for the chosen store."""
    store = _store(request, request.GET)
    context = {"request": request, **_riders(request, store, request.GET.get("rider", ""))}
    return render(request, "ops/partials/new_order_riders.html", context)


@ops_view(capability=capabilities.NEW_ORDER)
@require_POST
def order_complete(request, order_id: int):
    """T15 "Complete order" from the packing console (HTMX: 204 + toast; else a redirect)."""
    order = get_object_or_404(scope_to_stores(Order.objects.all(), request.user), pk=order_id)
    mode = request.POST.get("payment_mode", "")
    if mode and mode not in PAYMENT_MODES:
        raise Http404  # a crafted value; the service would refuse it too
    back = reverse("admin:orders_order_change", args=[order.pk])
    return responses.run(
        request,
        back,
        lambda: order_actions.complete_self_order(
            order, actor=request.user, payment_mode=mode, ip=client_ip(request)
        ),
        new_order.complete_message,
    )
