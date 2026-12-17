"""Packing console tickets: delivery address (the order page's full/limited PII rule), the
"Open in Google Maps" link (full-PII roles only), remarks, and "Store pickup" for SELF orders."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts import roles
from apps.ops_console import packing
from apps.ops_console.tests.helpers import login_with_stores
from apps.ops_console.tests.orders_support import make_order
from apps.orders.choices import Fulfilment
from apps.stores.tests.factories import DarkStoreFactory

pytestmark = pytest.mark.django_db

HX = {"HTTP_HX_REQUEST": "true"}
MAP = "https://www.google.com/maps/search/?api=1&amp;query=28.450000,77.050000"


@pytest.fixture
def store():
    return DarkStoreFactory(code="GGN-01")


def queues(client, store) -> str:
    response = client.get(reverse("ops:packing-queues", args=[store.code]), **HX)
    assert response.status_code == 200
    return response.content.decode()


@pytest.mark.parametrize("role", [roles.SUPER_ADMIN, roles.OPS])
def test_full_role_sees_full_address_and_map_link(client, store, role):
    make_order(store, order_number="JV-ADDR-0001", instructions={"note": "Ring twice"})
    login_with_stores(client, role, store)
    html = queues(client, store)
    assert 'data-testid="address-JV-ADDR-0001"' in html
    assert "Flat 402" in html
    assert "Sunshine Apartments" in html
    assert "+919876543210" in html
    assert MAP in html
    assert 'target="_blank" rel="noopener noreferrer"' in html
    assert "Ring twice" in html


@pytest.mark.parametrize("role", [roles.STORE_MANAGER, roles.STORE_STAFF])
def test_limited_role_sees_limited_address_and_no_map_link(client, store, role):
    make_order(store, order_number="JV-ADDR-0002", instructions={"note": "Gate code 4411"})
    login_with_stores(client, role, store)
    html = queues(client, store)
    assert 'data-testid="address-JV-ADDR-0002"' in html
    assert "Sector 14, Gurugram" in html
    assert "XXXXXX3210" in html
    for hidden in ("Flat 402", "Sunshine Apartments", "+919876543210", "google.com/maps"):
        assert hidden not in html, hidden
    assert 'data-testid="map-JV-ADDR-0002"' not in html
    assert "Gate code 4411" not in html  # a customer's note is hidden for limited roles


def test_staff_remarks_shown_to_limited_role(client, store):
    from apps.accounts.tests.factories import UserFactory

    make_order(
        store,
        order_number="JV-ADDR-0003",
        instructions={"note": "Deliver after 6 pm"},
        created_by_staff=UserFactory(is_staff=True),
    )
    login_with_stores(client, roles.STORE_STAFF, store)
    assert "Remarks: Deliver after 6 pm" in queues(client, store)


def test_self_order_shows_store_pickup(client, store):
    make_order(store, order_number="JV-ADDR-0004", fulfilment=Fulfilment.SELF)
    login_with_stores(client, roles.OPS, store)
    html = queues(client, store)
    assert 'data-testid="store-pickup-JV-ADDR-0004"' in html
    assert 'data-testid="address-JV-ADDR-0004"' not in html
    assert 'data-testid="map-JV-ADDR-0004"' not in html


def test_no_location_no_link():
    order = make_order(DarkStoreFactory(), order_number="JV-ADDR-0005")
    order.delivery_location = None
    order.address_snapshot = {"area": "Sector 14"}
    assert packing.map_url(order) == ""
    order.address_snapshot = {"lat": 28.45, "lng": 77.05}
    assert packing.map_url(order).endswith("query=28.450000,77.050000")


def test_no_location_hides_link_on_screen(client, store, monkeypatch):
    make_order(store, order_number="JV-ADDR-0006")
    monkeypatch.setattr(packing, "map_url", lambda order: "")
    login_with_stores(client, roles.OPS, store)
    html = queues(client, store)
    assert 'data-testid="address-JV-ADDR-0006"' in html
    assert 'data-testid="map-JV-ADDR-0006"' not in html


def test_address_adds_no_queries(client, store):
    make_order(store, order_number="JV-ADDR-0007")
    login_with_stores(client, roles.OPS, store)
    url = reverse("ops:packing-queues", args=[store.code])
    client.get(url, **HX)
    with CaptureQueriesContext(connection) as few:
        client.get(url, **HX)
    for index in range(6):
        make_order(store, order_number=f"JV-ADDR-01{index:02d}")
    with CaptureQueriesContext(connection) as many:
        client.get(url, **HX)
    assert len(many) == len(few)
