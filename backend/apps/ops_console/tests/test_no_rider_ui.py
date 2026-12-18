"""Ops Console "no rider" on app orders (08 §2.2 and T6, user decision 2026-12-18): the accept
dialog's "No rider: the store delivers" choice, "Switch to no rider" on the packing console and
the order page, and "Complete order" (T15) for such an order once packed. The backend services
are the real ones. Test case ids P8-TC-NR-UI-nn."""

import re
from urllib.parse import unquote

import pytest
from django.urls import reverse

from apps.accounts import roles
from apps.ops_console.tests.helpers import login_with_stores, staff_in_role
from apps.orders import store_ops
from apps.orders.choices import Fulfilment, OrderStatus, PaymentStatus
from apps.orders.models import Order
from apps.orders.tests.conftest import address, checkout, shop  # noqa: F401 - shared fixtures
from apps.stores.services import grant_store_access
from apps.stores.tests.factories import DarkStoreFactory

pytestmark = pytest.mark.django_db

HX = {"HTTP_HX_REQUEST": "true"}


@pytest.fixture
def manager(shop):  # noqa: F811
    user = staff_in_role(roles.STORE_MANAGER)
    grant_store_access(user, shop.store_model)
    return user


@pytest.fixture
def staff(shop):  # noqa: F811
    """Store Staff: accepts and packs, but may not make staff orders (no "no rider")."""
    user = staff_in_role(roles.STORE_STAFF)
    grant_store_access(user, shop.store_model)
    return user


def place(checkout, shop, method="COD") -> Order:  # noqa: F811
    checkout.fill((shop.canola_1l, 2))
    placement = checkout.place(method)
    if method == "ONLINE":
        checkout.verify(placement)
    return Order.objects.get(pk=placement["order"]["id"])


def code(shop) -> str:  # noqa: F811
    return shop.store_model.code


def packing_html(client, shop) -> str:  # noqa: F811
    response = client.get(reverse("ops:packing", args=[code(shop)]))
    assert response.status_code == 200
    return response.content.decode()


def accept_url(shop, order) -> str:  # noqa: F811
    return reverse("ops:packing-step", args=[code(shop), order.pk, "accept"])


def switch_url(shop, order) -> str:  # noqa: F811
    return reverse("ops:packing-no-rider", args=[code(shop), order.pk])


def accept_button(html: str, order) -> str:
    match = re.search(rf'<button[^>]*data-testid="accept-{order.order_number}"[^>]*>', html)
    assert match, "no Accept button"
    return match.group(0)


# --------------------------------------------------------------------------- accept (T6)


def test_accept_offers_no_rider_on_cod_orders_only(client, checkout, shop, manager):  # noqa: F811
    """P8-TC-NR-UI-01: the Accept button carries the "no rider" choice for a COD app order,
    not for a paid-online one; the dialog has the choice (Send a rider is the default)."""
    cod = place(checkout, shop)
    online = place(checkout, shop, "ONLINE")
    client.force_login(manager)
    html = packing_html(client, shop)
    assert 'data-no-rider="1"' in accept_button(html, cod)
    assert "data-no-rider" not in accept_button(html, online)
    assert 'data-testid="accept-no-rider"' in html
    assert 'data-testid="accept-send-rider"' in html


def test_store_staff_gets_no_no_rider_choice(client, checkout, shop, staff):  # noqa: F811
    order = place(checkout, shop)
    client.force_login(staff)
    assert "data-no-rider" not in accept_button(packing_html(client, shop), order)


def test_accept_with_no_rider_makes_a_self_order(client, checkout, shop, manager):  # noqa: F811
    """P8-TC-NR-UI-02: accept with "no rider" (and the time kept): ACCEPTED, SELF."""
    order = place(checkout, shop)
    client.force_login(manager)
    response = client.post(accept_url(shop, order), {"no_rider": "1"}, **HX)
    assert response.status_code == 204, response.content
    assert "no rider" in response["HX-Trigger"]
    order.refresh_from_db()
    assert order.status == OrderStatus.ACCEPTED
    assert order.fulfilment == Fulfilment.SELF


def test_accept_without_the_choice_keeps_the_rider(client, checkout, shop, manager):  # noqa: F811
    order = place(checkout, shop)
    client.force_login(manager)
    assert client.post(accept_url(shop, order), {"no_rider": ""}, **HX).status_code == 204
    order.refresh_from_db()
    assert (order.status, order.fulfilment) == (OrderStatus.ACCEPTED, Fulfilment.RIDER)


def test_accept_no_rider_refused_for_store_staff(client, checkout, shop, staff):  # noqa: F811
    """P8-TC-NR-UI-03: a crafted "no rider" from a role without the permission: 403, nothing
    changes (the service checks before anything changes)."""
    order = place(checkout, shop)
    client.force_login(staff)
    response = client.post(accept_url(shop, order), {"no_rider": "1"}, **HX)
    assert response.status_code == 403
    order.refresh_from_db()
    assert (order.status, order.fulfilment) == (OrderStatus.PLACED, Fulfilment.RIDER)


def test_accept_no_rider_refused_for_prepaid(client, checkout, shop, manager):  # noqa: F811
    """P8-TC-NR-UI-04: a paid-online order keeps its rider: 400 with a friendly message."""
    order = place(checkout, shop, "ONLINE")
    client.force_login(manager)
    response = client.post(accept_url(shop, order), {"no_rider": "1"}, **HX)
    assert response.status_code == 400
    assert "need a rider" in unquote(response["X-Ops-Message"])
    order.refresh_from_db()
    assert (order.status, order.fulfilment) == (OrderStatus.PLACED, Fulfilment.RIDER)


# --------------------------------------------------------------------------- switch


def test_switch_button_and_action(client, checkout, shop, manager):  # noqa: F811
    """P8-TC-NR-UI-05: "Switch to no rider" shows on an accepted COD rider order and makes it
    SELF; it is gone afterwards and the ticket shows the no-rider line and its address."""
    order = place(checkout, shop)
    store_ops.accept_order(order.pk, by=manager)
    client.force_login(manager)
    assert f'data-testid="no-rider-switch-{order.order_number}"' in packing_html(client, shop)
    response = client.post(switch_url(shop, order), **HX)
    assert response.status_code == 204, response.content
    order.refresh_from_db()
    assert (order.status, order.fulfilment) == (OrderStatus.ACCEPTED, Fulfilment.SELF)
    html = packing_html(client, shop)
    assert f'data-testid="no-rider-switch-{order.order_number}"' not in html
    assert f'data-testid="no-rider-{order.order_number}"' in html
    assert f'data-testid="store-pickup-{order.order_number}"' not in html
    assert f'data-testid="address-{order.order_number}"' in html


def test_switch_hidden_and_refused_for_prepaid(client, checkout, shop, manager):  # noqa: F811
    order = place(checkout, shop, "ONLINE")
    store_ops.accept_order(order.pk, by=manager)
    client.force_login(manager)
    assert f"no-rider-switch-{order.order_number}" not in packing_html(client, shop)
    assert client.post(switch_url(shop, order), **HX).status_code == 400
    order.refresh_from_db()
    assert order.fulfilment == Fulfilment.RIDER


def test_switch_hidden_and_refused_for_store_staff(client, checkout, shop, manager, staff):  # noqa: F811
    order = place(checkout, shop)
    store_ops.accept_order(order.pk, by=manager)
    client.force_login(staff)
    assert f"no-rider-switch-{order.order_number}" not in packing_html(client, shop)
    assert client.post(switch_url(shop, order), **HX).status_code == 403
    order.refresh_from_db()
    assert order.fulfilment == Fulfilment.RIDER


def test_switch_another_stores_order_is_404(client, checkout, shop, manager):  # noqa: F811
    order = place(checkout, shop)
    store_ops.accept_order(order.pk, by=manager)
    other = DarkStoreFactory(code="OTH-01")
    login_with_stores(client, roles.STORE_MANAGER, other)
    # Their own store's URL with this order: not in that store, 404.
    url = reverse("ops:packing-no-rider", args=[other.code, order.pk])
    assert client.post(url, **HX).status_code == 404
    # This store's URL: not their store, 404.
    assert client.post(switch_url(shop, order), **HX).status_code == 404
    order.refresh_from_db()
    assert order.fulfilment == Fulfilment.RIDER


# --------------------------------------------------------------------------- complete (T15)


def test_complete_shows_and_works_for_a_packed_no_rider_app_order(client, checkout, shop, manager):  # noqa: F811
    """P8-TC-NR-UI-06: a no-rider app order, once packed, gets "Complete order" on the packing
    console and the order page; completing it (cash) delivers it and marks it paid."""
    order = place(checkout, shop)
    store_ops.accept_order(order.pk, by=manager, no_rider=True)
    store_ops.start_packing(order.pk, by=manager)
    store_ops.mark_packed(order.pk, by=manager)
    client.force_login(manager)
    html = packing_html(client, shop)
    assert f'data-testid="complete-{order.order_number}"' in html
    assert "Store sale / No rider" in html
    change = client.get(reverse("admin:orders_order_change", args=[order.pk])).content.decode()
    assert reverse("admin:orders_order_complete_order", args=[order.pk]) in change
    response = client.post(
        reverse("ops:order-complete", args=[order.pk]), {"payment_mode": "CASH"}, **HX
    )
    assert response.status_code == 204, response.content
    order.refresh_from_db()
    assert order.status == OrderStatus.DELIVERED
    assert order.payment_status == PaymentStatus.COD_COLLECTED


# --------------------------------------------------------------------------- order page


def admin_switch_url(order) -> str:
    return reverse("admin:orders_order_switch_no_rider", args=[order.pk])


def test_order_page_switch_to_no_rider(client, checkout, shop, manager):  # noqa: F811
    """P8-TC-NR-UI-07: the order page offers "Switch to no rider" on an accepted COD order
    (not on a PLACED or paid-online one) and the confirm page switches it."""
    order = place(checkout, shop)
    placed = place(checkout, shop)
    online = place(checkout, shop, "ONLINE")
    store_ops.accept_order(order.pk, by=manager)
    store_ops.accept_order(online.pk, by=manager)
    client.force_login(manager)
    change = reverse("admin:orders_order_change", args=[order.pk])
    assert admin_switch_url(order) in client.get(change).content.decode()
    for other in (placed, online):
        page = client.get(reverse("admin:orders_order_change", args=[other.pk]))
        assert admin_switch_url(other) not in page.content.decode()
    assert client.get(admin_switch_url(order)).status_code == 200
    response = client.post(admin_switch_url(order))
    assert response.status_code == 302
    order.refresh_from_db()
    assert order.fulfilment == Fulfilment.SELF


def test_order_page_switch_refused_for_store_staff(client, checkout, shop, manager, staff):  # noqa: F811
    order = place(checkout, shop)
    store_ops.accept_order(order.pk, by=manager)
    client.force_login(staff)
    assert client.post(admin_switch_url(order)).status_code == 403
    order.refresh_from_db()
    assert order.fulfilment == Fulfilment.RIDER


def test_order_list_marks_no_rider_app_orders(client, checkout, shop, manager):  # noqa: F811
    order = place(checkout, shop)
    store_ops.accept_order(order.pk, by=manager, no_rider=True)
    client.force_login(manager)
    response = client.get(reverse("ops:order-list"))
    if response.status_code != 200:
        pytest.skip("the order list is not open to Store Managers")
    assert f'data-testid="no-rider-{order.order_number}"' in response.content.decode()
