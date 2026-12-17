"""Ops Console "All orders" (`/ops/orders/`): every order (app and staff-made), store-scoped,
read only. Roles: `orders.view_order` (helpers.ORDER_VIEW_ROLES). Test ids P8-TC-OL-nn."""

from datetime import datetime, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts import roles
from apps.accounts.tests.factories import UserFactory
from apps.ops_console.dates import DISPLAY_TZ
from apps.ops_console.money import inr
from apps.ops_console.tests.helpers import (
    ANONYMOUS,
    NON_STAFF,
    ORDER_VIEW_ROLES,
    PRINCIPALS,
    STORE_SCOPED,
    expected_status,
    login_with_stores,
    staff_in_role,
)
from apps.orders.choices import OrderStatus, PaymentMethod, PaymentStatus
from apps.orders.tests.factories import OrderFactory
from apps.stores.services import grant_store_access
from apps.stores.tests.factories import DarkStoreFactory

pytestmark = pytest.mark.django_db

URL = "/ops/orders/"
ROWS = "/ops/orders/rows/"
HX = {"HTTP_HX_REQUEST": "true"}


@pytest.fixture
def stores():
    return DarkStoreFactory(code="OWN1"), DarkStoreFactory(code="OTH2")


def _order(store, number, **kwargs):
    return OrderFactory(store=store, order_number=number, **kwargs)


def _numbers(response) -> set[str]:
    html = response.content.decode()
    return {n for n in ("JV-A1", "JV-A2", "JV-B1", "JV-S1", "JV-X1") if n in html}


def test_url_names():
    assert reverse("ops:order-list") == URL
    assert reverse("ops:order-list-rows") == ROWS


@pytest.mark.parametrize("principal", PRINCIPALS)
def test_access_per_role(client, stores, principal):
    """P8-TC-OL-01: order view roles open the page and its rows; others 403 / login."""
    login_with_stores(client, principal, stores[0])
    allowed = ORDER_VIEW_ROLES
    assert client.get(URL).status_code == expected_status(principal, allowed)
    rows = client.get(ROWS, **HX)
    if principal in allowed:
        assert rows.status_code == 200
    elif principal in (NON_STAFF, ANONYMOUS):
        assert rows.status_code == 401  # HTMX: HX-Redirect to the login, never a 302
    else:
        assert rows.status_code == 403


@pytest.mark.parametrize("principal", sorted(STORE_SCOPED))
def test_store_scoped_roles_see_only_their_stores(client, stores, principal):
    """P8-TC-OL-02: no cross-store leak, also when the store filter names another store."""
    own, other = stores
    _order(own, "JV-A1")
    _order(other, "JV-B1")
    login_with_stores(client, principal, own)
    assert _numbers(client.get(URL)) == {"JV-A1"}
    forced = client.get(ROWS, {"store": str(other.pk)}, **HX)
    assert forced.status_code == 200
    assert "JV-B1" not in forced.content.decode()
    assert "JV-B1" not in client.get(ROWS, {"q": "JV-B1"}, **HX).content.decode()


def test_super_admin_sees_every_store_and_store_filter(client, stores):
    own, other = stores
    _order(own, "JV-A1")
    _order(other, "JV-B1")
    client.force_login(staff_in_role(roles.SUPER_ADMIN))
    page = client.get(URL)
    assert _numbers(page) == {"JV-A1", "JV-B1"}
    assert 'name="store"' in page.content.decode()
    assert _numbers(client.get(ROWS, {"store": str(other.pk)}, **HX)) == {"JV-B1"}
    assert _numbers(client.get(ROWS, {"store": "x"}, **HX)) == {"JV-A1", "JV-B1"}  # ignored


def test_single_store_user_has_no_store_filter(client, stores):
    login_with_stores(client, roles.STORE_MANAGER, stores[0])
    assert 'name="store"' not in client.get(URL).content.decode()


def test_columns_source_and_link(client, stores):
    """P8-TC-OL-03: source App vs Staff (created_by_staff), link to the order page, total."""
    own = stores[0]
    staff = staff_in_role(roles.OPS, name="Ravi Desk")
    app = _order(own, "JV-A1")
    _order(own, "JV-S1", created_by_staff=staff)
    client.force_login(staff_in_role(roles.SUPER_ADMIN))
    html = client.get(URL).content.decode()
    assert reverse("admin:orders_order_change", args=[app.pk]) in html
    assert inr(app.grand_total) in html
    assert f"{app.grand_total:.2f}" in html
    assert "Ravi Desk" in html
    assert ">App<" in html.replace("\n", "").replace(" ", "") or "App" in html
    assert _numbers(client.get(ROWS, {"source": "staff"}, **HX)) == {"JV-S1"}
    assert _numbers(client.get(ROWS, {"source": "app"}, **HX)) == {"JV-A1"}


def test_payment_and_order_status_filters(client, stores):
    own = stores[0]
    _order(own, "JV-A1", status=OrderStatus.DELIVERED, payment_status=PaymentStatus.PAID)
    _order(
        own,
        "JV-A2",
        status=OrderStatus.PLACED,
        payment_method=PaymentMethod.COD,
        payment_status=PaymentStatus.COD_PENDING,
    )
    client.force_login(staff_in_role(roles.OPS))
    assert _numbers(client.get(ROWS, {"payment_status": "PAID"}, **HX)) == {"JV-A1"}
    assert _numbers(client.get(ROWS, {"payment_status": "COD_PENDING"}, **HX)) == {"JV-A2"}
    assert _numbers(client.get(ROWS, {"status": "PLACED"}, **HX)) == {"JV-A2"}
    assert _numbers(client.get(ROWS, {"status": "NOPE"}, **HX)) == {"JV-A1", "JV-A2"}


def test_payment_status_filter_lists_every_choice(client, stores):
    client.force_login(staff_in_role(roles.OPS))
    html = client.get(URL).content.decode()
    for code, label in PaymentStatus.choices:
        assert f'value="{code}"' in html
        assert label in html


def test_date_filters_use_ist_days(client, stores):
    """P8-TC-OL-04: 9 Dec 23:30 IST is 9 Dec (18:00 UTC), not 10 Dec."""
    own = stores[0]
    late = datetime(2026, 12, 9, 23, 30, tzinfo=DISPLAY_TZ)
    _order(own, "JV-A1", placed_at=late)
    _order(own, "JV-A2", placed_at=late + timedelta(hours=1))  # 10 Dec 00:30 IST
    client.force_login(staff_in_role(roles.OPS))
    day9 = {"date_from": "2026-12-09", "date_to": "2026-12-09"}
    assert _numbers(client.get(ROWS, day9, **HX)) == {"JV-A1"}
    assert _numbers(client.get(ROWS, {"date_from": "2026-12-10"}, **HX)) == {"JV-A2"}
    assert _numbers(client.get(ROWS, {"date_to": "bad"}, **HX)) == {"JV-A1", "JV-A2"}


def test_search_full_pii_role(client, stores):
    own = stores[0]
    customer = UserFactory(name="Asha Verma", phone="+919811122233", email="asha@example.com")
    _order(own, "JV-A1", user=customer)
    _order(own, "JV-A2")
    client.force_login(staff_in_role(roles.OPS))
    for term in ("JV-A1", "asha verma", "9811122233", "asha@example"):
        assert _numbers(client.get(ROWS, {"q": term}, **HX)) == {"JV-A1"}, term
    assert "+919811122233" in client.get(URL).content.decode()


def test_limited_role_phone_masked_and_not_searchable(client, stores):
    own = stores[0]
    customer = UserFactory(name="Asha Verma", phone="+919811122233", email="asha@example.com")
    _order(own, "JV-A1", user=customer)
    login_with_stores(client, roles.STORE_MANAGER, own)
    html = client.get(URL).content.decode()
    assert "+919811122233" not in html
    assert "XXXXXX2233" in html
    assert _numbers(client.get(ROWS, {"q": "Asha"}, **HX)) == {"JV-A1"}
    assert _numbers(client.get(ROWS, {"q": "98111"}, **HX)) == set()
    assert _numbers(client.get(ROWS, {"q": "asha@example"}, **HX)) == set()


def test_newest_first_and_pagination_keeps_filters(client, stores):
    own = stores[0]
    for index in range(52):
        _order(own, f"JV-P{index:03d}", payment_status=PaymentStatus.PAID)
    client.force_login(staff_in_role(roles.OPS))
    first = client.get(ROWS, {"payment_status": "PAID"}, **HX).content.decode()
    assert "JV-P051" in first
    assert "JV-P000" not in first
    assert "50 of 52" in first
    assert "payment_status=PAID" in first
    assert "page=2" in first
    second = client.get(ROWS, {"payment_status": "PAID", "page": "2"}, **HX).content.decode()
    assert "JV-P000" in second
    assert "JV-P051" not in second


def _query_count(client, store, rows: int) -> int:
    for _ in range(rows):
        OrderFactory(store=store, created_by_staff=staff_in_role(roles.OPS))
    with CaptureQueriesContext(connection) as queries:
        response = client.get(ROWS, **HX)
    assert response.status_code == 200
    return len(queries)


def test_queries_do_not_grow_with_rows(client, stores):
    """P8-TC-OL-05: select_related, no N+1."""
    user = staff_in_role(roles.STORE_MANAGER)
    grant_store_access(user, stores[0])
    grant_store_access(user, stores[1])
    client.force_login(user)
    few = _query_count(client, stores[0], 2)
    many = _query_count(client, stores[0], 20)
    assert few == many


def test_customer_note_shown_like_remarks_only_to_full_roles(client, stores):
    """P8-TC-OL-RM-01: a customer's note (same field as staff remarks) shows under the order
    number for full-PII roles; limited roles (Store Manager) never see a customer's free text."""
    own = stores[0]
    _order(own, "JV-A1", instructions={"chips": [], "note": "Gate code 4455"})
    _order(own, "JV-A2", instructions={"chips": [], "note": ""})
    client.force_login(staff_in_role(roles.OPS))
    html = client.get(URL).content.decode()
    assert 'data-testid="remarks-JV-A1"' in html
    assert "Gate code 4455" in html
    assert 'data-testid="remarks-JV-A2"' not in html
    login_with_stores(client, roles.STORE_MANAGER, own)
    html = client.get(URL).content.decode()
    assert "Gate code 4455" not in html
    assert 'data-testid="remarks-JV-A1"' not in html
