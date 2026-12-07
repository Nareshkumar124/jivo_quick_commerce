"""Promised delivery time (08 §8, 2026-12-07; default 24 hours), the panel part.

- Packing console: "Accept" opens the "Delivery by" dialog (IST, pre-filled with the order's
  promise); the accept posts `eta_at`, a time left as shown accepts without changing it. "Edit"
  on a ticket before pickup calls `orders.store_ops.set_eta`; its refusals reach the dialog.
- Live board and the order page show the promise as an IST date and time.
- Django admin order page: "Change delivery time" detail action (quick buttons move the time,
  nothing saved until "Save").
- 05 §3: whoever may accept (packing console, `orders.process_order`) may change the time; other
  roles get 403, another store's order is a 404.
"""

import json
from datetime import UTC, datetime, timedelta
from urllib.parse import unquote

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.accounts import roles
from apps.core.models import AuditLog
from apps.ops_console.dates import DISPLAY_TZ, ist_when
from apps.ops_console.forms import eta_input_value
from apps.ops_console.tests.helpers import (
    ANONYMOUS,
    NON_STAFF,
    PACKING_ROLES,
    PRINCIPALS,
    STAFF_PRINCIPALS,
    login_with_stores,
)
from apps.ops_console.tests.orders_support import (  # noqa: F401 - fixture
    fake_services,
    make_order,
)
from apps.orders.choices import OrderStatus
from apps.stores.tests.factories import DarkStoreFactory

pytestmark = pytest.mark.django_db

HX = {"HTTP_HX_REQUEST": "true"}
PAST_MESSAGE = "Pick a delivery time in the future."
STATE_MESSAGE = "The delivery time can be changed only before the rider picks up the order."


@pytest.fixture
def shop():
    own = DarkStoreFactory(code="GGN-01", name="Jivo Sector 14")
    other = DarkStoreFactory(code="NOI-18", name="Jivo Noida 18")
    return {
        "own": own,
        "other": other,
        "placed": make_order(own, order_number="JV-ETA-0001"),
        "accepted": make_order(
            own, OrderStatus.ACCEPTED, order_number="JV-ETA-0002", pickup_code="K7Q2"
        ),
        "other_order": make_order(other, OrderStatus.ACCEPTED, order_number="JV-ETA-0009"),
    }


def minute(moment):
    return moment.replace(second=0, microsecond=0)


def later(hours: float = 3):
    """A future time with whole minutes, as the dialog sends it."""
    return minute(timezone.now() + timedelta(hours=hours))


def accept_url(store, order) -> str:
    return reverse("ops:packing-step", args=[store.code, order.pk, "accept"])


def eta_url(store, order) -> str:
    return reverse("ops:packing-eta", args=[store.code, order.pk])


def admin_eta_url(order) -> str:
    return reverse("admin:orders_order_change_delivery_time", args=[order.pk])


def eta_changes(order):
    return AuditLog.objects.filter(action="order.eta_changed", object_id=str(order.pk))


# --------------------------------------------------------------------------- display


def test_ist_formatting_has_date_and_time():
    moment = datetime(2026, 12, 7, 20, 0, tzinfo=UTC)  # 01:30 IST next day
    assert ist_when(moment) == "Tue 8 Dec, 01:30"
    assert eta_input_value(moment) == "2026-12-08T01:30"
    assert ist_when(None) == ""


def test_console_accept_opens_the_dialog_with_the_promise(client, shop, fake_services):  # noqa: F811
    login_with_stores(client, roles.STORE_STAFF, shop["own"])
    html = client.get(reverse("ops:packing", args=[shop["own"].code])).content.decode()
    placed = shop["placed"]
    assert 'data-testid="eta-dialog"' in html
    assert f'data-url="{accept_url(shop["own"], placed)}"' in html
    assert f'data-eta="{eta_input_value(placed.eta_at)}"' in html
    assert 'data-mode="accept"' in html
    for quick in ("eta-minus-hour", "eta-plus-hour", "eta-plus-day"):
        assert f'data-testid="{quick}"' in html
    # The promise as an IST date and time; "Edit" only after accept (Accept covers PLACED).
    assert f"Promised delivery: <strong>{ist_when(placed.eta_at)}</strong>" in html
    assert eta_url(shop["own"], shop["accepted"]) in html
    assert eta_url(shop["own"], placed) not in html


def test_console_offers_the_default_promise_without_one(client, shop, fake_services):  # noqa: F811
    from apps.ops_console import order_actions

    shop["placed"].eta_at = None
    shop["placed"].save(update_fields=["eta_at"])
    login_with_stores(client, roles.STORE_STAFF, shop["own"])
    html = client.get(reverse("ops:packing", args=[shop["own"].code])).content.decode()
    default = order_actions.default_eta_at()
    assert default is not None
    # Within the same minute or the next (the page and the test read the clock apart).
    values = {eta_input_value(default), eta_input_value(default - timedelta(minutes=1))}
    assert any(f'data-eta="{value}"' in html for value in values)


def test_board_card_shows_the_promise_as_date_and_time(client, shop):
    login_with_stores(client, roles.OPS)
    html = client.get(reverse("ops:live-board")).content.decode()
    accepted = shop["accepted"]
    assert f"Delivery by <strong>{ist_when(accepted.eta_at)}</strong>" in html


# --------------------------------------------------------------------------- accept


def test_accept_with_a_custom_time(client, shop):
    login_with_stores(client, roles.STORE_STAFF, shop["own"])
    order = shop["placed"]
    when = later(26)
    response = client.post(accept_url(shop["own"], order), {"eta_at": eta_input_value(when)}, **HX)
    assert response.status_code == 204, unquote(response.get("X-Ops-Message", ""))
    order.refresh_from_db()
    assert order.status == OrderStatus.ACCEPTED
    assert order.eta_at == when
    assert eta_changes(order).count() == 1


def test_accept_keeping_the_shown_time_changes_nothing(client, shop, fake_services):  # noqa: F811
    staff = login_with_stores(client, roles.STORE_STAFF, shop["own"])
    order = shop["placed"]
    shown = eta_input_value(order.eta_at)  # what the dialog was filled with
    response = client.post(accept_url(shop["own"], order), {"eta_at": shown}, **HX)
    assert response.status_code == 204
    assert fake_services.calls == [("accept_order", order.pk, (), {"by": staff})]


def test_accept_default_without_the_field(client, shop):
    login_with_stores(client, roles.STORE_STAFF, shop["own"])
    order = shop["placed"]
    before = order.eta_at
    response = client.post(accept_url(shop["own"], order), **HX)
    assert response.status_code == 204
    order.refresh_from_db()
    assert order.status == OrderStatus.ACCEPTED
    assert order.eta_at == before
    assert not eta_changes(order).exists()


def test_accept_with_a_past_time_is_refused_and_accepts_nothing(client, shop):
    login_with_stores(client, roles.STORE_STAFF, shop["own"])
    order = shop["placed"]
    past = eta_input_value(timezone.now() - timedelta(hours=1))
    response = client.post(accept_url(shop["own"], order), {"eta_at": past}, **HX)
    assert response.status_code == 400
    assert unquote(response["X-Ops-Message"]) == PAST_MESSAGE
    order.refresh_from_db()
    assert order.status == OrderStatus.PLACED


def test_accept_with_a_bad_time_is_400(client, shop, fake_services):  # noqa: F811
    login_with_stores(client, roles.STORE_STAFF, shop["own"])
    response = client.post(accept_url(shop["own"], shop["placed"]), {"eta_at": "soon"}, **HX)
    assert response.status_code == 400
    assert "Enter a date and time" in unquote(response["X-Ops-Message"])
    assert fake_services.calls == []


def test_dialog_time_is_read_as_ist(client, shop, fake_services):  # noqa: F811
    staff = login_with_stores(client, roles.STORE_STAFF, shop["own"])
    order = shop["placed"]
    response = client.post(accept_url(shop["own"], order), {"eta_at": "2030-01-02T09:15"}, **HX)
    assert response.status_code == 204
    ((name, order_id, _args, kwargs),) = fake_services.calls
    assert (name, order_id, kwargs["by"]) == ("accept_order", order.pk, staff)
    assert kwargs["eta_at"] == datetime(2030, 1, 2, 9, 15, tzinfo=DISPLAY_TZ)


# --------------------------------------------------------------------------- edit


@pytest.mark.parametrize("status", [OrderStatus.ACCEPTED, OrderStatus.PACKING, OrderStatus.PACKED])
def test_edit_before_pickup(client, shop, status):
    login_with_stores(client, roles.STORE_MANAGER, shop["own"])
    order = make_order(shop["own"], status, pickup_code="AB12")
    when = later(30)
    data = {"eta_at": eta_input_value(when), "reason": "Truck late"}
    response = client.post(eta_url(shop["own"], order), data, **HX)
    assert response.status_code == 204, unquote(response.get("X-Ops-Message", ""))
    trigger = json.loads(response["HX-Trigger"])
    assert trigger["ops:refresh"] is True
    assert ist_when(when) in trigger["ops:toast"]["message"]
    order.refresh_from_db()
    assert order.eta_at == when
    entry = eta_changes(order).get()
    assert "Truck late" not in json.dumps(entry.changes)  # free text: length only


@pytest.mark.parametrize("status", [OrderStatus.OUT_FOR_DELIVERY, OrderStatus.DELIVERED])
def test_edit_after_pickup_is_refused(client, shop, status):
    login_with_stores(client, roles.STORE_MANAGER, shop["own"])
    order = make_order(shop["own"], status, pickup_code="AB12")
    before = order.eta_at
    response = client.post(eta_url(shop["own"], order), {"eta_at": eta_input_value(later())}, **HX)
    assert response.status_code == 409
    assert unquote(response["X-Ops-Message"]) == STATE_MESSAGE
    order.refresh_from_db()
    assert order.eta_at == before


def test_edit_past_time_message_reaches_the_dialog(client, shop):
    login_with_stores(client, roles.STORE_STAFF, shop["own"])
    order = shop["accepted"]
    past = eta_input_value(timezone.now() - timedelta(minutes=5))
    response = client.post(eta_url(shop["own"], order), {"eta_at": past}, **HX)
    assert response.status_code == 400
    assert unquote(response["X-Ops-Message"]) == PAST_MESSAGE


@pytest.mark.parametrize("principal", PRINCIPALS)
def test_edit_role_matrix(client, shop, principal):
    """05 §3: the packing-console roles (who may accept) may change the time."""
    login_with_stores(client, principal, shop["own"])
    order = shop["accepted"]
    when = later()
    response = client.post(eta_url(shop["own"], order), {"eta_at": eta_input_value(when)}, **HX)
    if principal in PACKING_ROLES:
        expected = 204
    elif principal in (NON_STAFF, ANONYMOUS):
        expected = 401
    else:
        expected = 403
    assert response.status_code == expected, principal
    order.refresh_from_db()
    assert (order.eta_at == when) is (expected == 204), principal


def test_other_store_order_is_404(client, shop):
    login_with_stores(client, roles.STORE_MANAGER, shop["own"])
    order = shop["other_order"]
    before = order.eta_at
    data = {"eta_at": eta_input_value(later())}
    assert client.post(eta_url(shop["own"], order), data, **HX).status_code == 404
    assert client.post(eta_url(shop["other"], order), data, **HX).status_code == 404
    assert client.post(accept_url(shop["own"], order), data, **HX).status_code == 404
    order.refresh_from_db()
    assert order.eta_at == before


def test_edit_needs_post_and_csrf(shop):
    strict = Client(enforce_csrf_checks=True)
    login_with_stores(strict, roles.STORE_STAFF, shop["own"])
    url = eta_url(shop["own"], shop["accepted"])
    assert strict.get(url).status_code == 405
    assert strict.post(url, {"eta_at": eta_input_value(later())}, **HX).status_code == 403


# --------------------------------------------------------------------------- admin order page


def test_admin_order_page_shows_the_promise_and_the_action(client, shop):
    login_with_stores(client, roles.STORE_STAFF, shop["own"])
    order = shop["accepted"]
    html = client.get(reverse("admin:orders_order_change", args=[order.pk])).content.decode()
    assert "Promised delivery (IST)" in html
    assert ist_when(order.eta_at) in html
    assert admin_eta_url(order) in html


@pytest.mark.parametrize("principal", sorted(STAFF_PRINCIPALS))
def test_admin_action_role_matrix(client, shop, principal):
    login_with_stores(client, principal, shop["own"])
    order = shop["accepted"]
    when = later(5)
    response = client.post(admin_eta_url(order), {"eta_at": eta_input_value(when)})
    order.refresh_from_db()
    if principal in PACKING_ROLES:
        assert response.status_code == 302, principal
        assert response["Location"] == reverse("admin:orders_order_change", args=[order.pk])
        assert order.eta_at == when
    else:
        assert response.status_code == 403, principal
        assert order.eta_at != when


def test_admin_action_hidden_without_the_role(client, shop):
    login_with_stores(client, roles.SUPPORT, shop["own"])
    order = shop["accepted"]
    html = client.get(reverse("admin:orders_order_change", args=[order.pk])).content.decode()
    assert "Promised delivery (IST)" in html
    assert admin_eta_url(order) not in html


def test_admin_action_refused_after_pickup(client, shop):
    """After pickup the action is hidden and its URL refused (unfold checks the permission
    with the order id); a race inside the form gets the service's message instead."""
    login_with_stores(client, roles.STORE_MANAGER, shop["own"])
    order = make_order(shop["own"], OrderStatus.OUT_FOR_DELIVERY, pickup_code="AB12")
    before = order.eta_at
    html = client.get(reverse("admin:orders_order_change", args=[order.pk])).content.decode()
    assert admin_eta_url(order) not in html
    assert client.get(admin_eta_url(order)).status_code == 403
    response = client.post(admin_eta_url(order), {"eta_at": eta_input_value(later())})
    assert response.status_code == 403
    order.refresh_from_db()
    assert order.eta_at == before


def test_admin_other_store_is_404(client, shop):
    login_with_stores(client, roles.STORE_MANAGER, shop["own"])
    order = shop["other_order"]
    assert client.get(admin_eta_url(order)).status_code == 404
    response = client.post(admin_eta_url(order), {"eta_at": eta_input_value(later())})
    assert response.status_code == 404


def test_admin_past_time_error_shown(client, shop):
    login_with_stores(client, roles.STORE_MANAGER, shop["own"])
    order = shop["accepted"]
    before = order.eta_at
    past = eta_input_value(timezone.now() - timedelta(hours=2))
    response = client.post(admin_eta_url(order), {"eta_at": past})
    assert response.status_code == 200
    assert PAST_MESSAGE in response.content.decode()
    order.refresh_from_db()
    assert order.eta_at == before


def test_admin_quick_buttons_move_the_time_without_saving(client, shop):
    login_with_stores(client, roles.STORE_MANAGER, shop["own"])
    order = shop["accepted"]
    before = order.eta_at
    start = later(4)
    response = client.post(
        admin_eta_url(order), {"eta_at": eta_input_value(start), "shift": "1440"}
    )
    assert response.status_code == 200
    assert f'value="{eta_input_value(start + timedelta(days=1))}"' in response.content.decode()
    order.refresh_from_db()
    assert order.eta_at == before
    assert not eta_changes(order).exists()


def test_admin_get_prefills_the_current_promise(client, shop):
    login_with_stores(client, roles.STORE_STAFF, shop["own"])
    order = shop["accepted"]
    html = client.get(admin_eta_url(order)).content.decode()
    assert f'value="{eta_input_value(order.eta_at)}"' in html
    assert ist_when(order.eta_at) in html
