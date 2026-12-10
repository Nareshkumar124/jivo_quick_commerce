"""Query budgets for the big Ops Console lists (code audit, step 2; agent rule 9).

Each test measures the page with one row, then adds 20+ rows and asserts the page stays within
the one-row count (`django_assert_max_num_queries`): no N+1 on any list. The layout context is
also checked: built once per request, and skipped for HTMX partial requests.
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts import roles
from apps.catalog.tests.factories import VariantFactory
from apps.delivery.models import Rider
from apps.delivery.tests.factories import active_rider
from apps.inventory.tests.factories import stock
from apps.ops_console import views
from apps.ops_console.tests.helpers import HAS_CASH_54, staff_in_role
from apps.ops_console.tests.orders_support import make_order
from apps.ops_console.tests.test_dispatch import make_task, online
from apps.orders.choices import OrderStatus, PaymentMethod, PaymentStatus
from apps.orders.models import OrderItem
from apps.orders.tests.factories import OrderFactory
from apps.promotions.choices import DiscountType
from apps.promotions.models import Coupon
from apps.stores.models import DeliveryPincode
from apps.stores.tests.factories import DarkStoreFactory

pytestmark = pytest.mark.django_db

HX = {"HTTP_HX_REQUEST": "true"}
ROWS = 21


@pytest.fixture
def store():
    return DarkStoreFactory(code="QB-01", name="Budget Store")


def _count(client, url, headers) -> int:
    with CaptureQueriesContext(connection) as queries:
        response = client.get(url, **headers)
    assert response.status_code == 200, response.status_code
    return len(queries)


def assert_flat(client, url, add_rows, budget_check, headers=None):
    """One row first (warm caches, then measure), then `ROWS` more: same budget."""
    headers = headers or {}
    add_rows(1)
    client.get(url, **headers)
    baseline = _count(client, url, headers)
    add_rows(ROWS)
    with budget_check(baseline):
        response = client.get(url, **headers)
    assert response.status_code == 200
    return response


# --------------------------------------------------------------------------- orders


def test_all_orders_list(client, store, django_assert_max_num_queries):
    client.force_login(staff_in_role(roles.OPS))
    creator = staff_in_role(roles.OPS)

    def add(n):
        for _ in range(n):
            OrderFactory(store=store, created_by_staff=creator)

    assert_flat(client, reverse("ops:order-list"), add, django_assert_max_num_queries)


def test_live_board_columns(client, store, django_assert_max_num_queries):
    client.force_login(staff_in_role(roles.OPS))
    statuses = (OrderStatus.PLACED, OrderStatus.PACKING, OrderStatus.PACKED)

    def add(n):
        for index in range(n):
            make_order(store, statuses[index % 3], lines=2)

    response = assert_flat(
        client, reverse("ops:live-board-columns"), add, django_assert_max_num_queries, HX
    )
    assert response.context["board"].total == ROWS + 1


# --------------------------------------------------------------------------- dispatch, cash


def test_dispatch_board(client, store, django_assert_max_num_queries):
    client.force_login(staff_in_role(roles.OPS))

    def add(n):
        for _ in range(n):
            make_task(make_order(store, OrderStatus.ACCEPTED))
            online(active_rider(preferred_store=store))

    assert_flat(client, reverse("ops:dispatch-board"), add, django_assert_max_num_queries, HX)


@pytest.mark.skipif(not HAS_CASH_54, reason="needs the slice 5.4 cash service")
def test_rider_cash_list(client, store, django_assert_max_num_queries):
    client.force_login(staff_in_role(roles.OPS))

    def add(n):
        for _ in range(n):
            rider = active_rider(preferred_store=store)
            Rider.objects.filter(pk=rider.pk).update(cash_in_hand=Decimal("150.00"))

    assert_flat(client, reverse("ops:cash-riders"), add, django_assert_max_num_queries, HX)


# --------------------------------------------------------------------------- store management


def test_prices_list(client, store, django_assert_max_num_queries):
    client.force_login(staff_in_role(roles.SUPER_ADMIN))

    def add(n):
        for _ in range(n):
            stock(store, VariantFactory(), 3)

    assert_flat(client, reverse("ops:prices"), add, django_assert_max_num_queries)


def test_offers_list(client, store, django_assert_max_num_queries):
    client.force_login(staff_in_role(roles.SUPER_ADMIN))
    made = []

    def add(n):
        for _ in range(n):
            made.append(1)
            Coupon.objects.create(
                code=f"QB{len(made):04d}",
                title="Flat off",
                discount_type=DiscountType.FLAT,
                value=Decimal("10.00"),
                min_order_value=Decimal("99.00"),
            )

    assert_flat(client, reverse("ops:offers"), add, django_assert_max_num_queries)


def test_delivery_pincodes_list(client, store, django_assert_max_num_queries):
    client.force_login(staff_in_role(roles.SUPER_ADMIN))
    made = []

    def add(n):
        for _ in range(n):
            made.append(1)
            DeliveryPincode.objects.create(store=store, pincode=f"{140000 + len(made)}")

    assert_flat(client, reverse("ops:delivery"), add, django_assert_max_num_queries)


# --------------------------------------------------------------------------- profit


def _delivered_with_line(store):
    variant = VariantFactory(selling_price=Decimal("100.00"), mrp=Decimal("120.00"))
    now = timezone.now()
    order = OrderFactory(
        store=store,
        status=OrderStatus.DELIVERED,
        delivered_at=now,
        placed_at=now - timedelta(minutes=30),
        payment_method=PaymentMethod.COD,
        payment_status=PaymentStatus.PAID,
        mrp_total=Decimal("100.00"),
        item_total=Decimal("100.00"),
        product_discount=Decimal("0.00"),
        grand_total=Decimal("100.00"),
        amount_paid=Decimal("100.00"),
    )
    OrderItem.objects.create(
        order=order,
        variant=variant,
        product=variant.product,
        product_name=variant.product.name,
        variant_name=variant.name,
        sku=variant.sku,
        gst_rate=Decimal("5.00"),
        mrp=Decimal("100.00"),
        selling_price=Decimal("100.00"),
        quantity=1,
        quantity_unavailable=0,
        line_total=Decimal("100.00"),
        unit_cost=Decimal("60.00"),
    )


@pytest.mark.parametrize("url_name", ["ops:profit", "ops:profit-margins", "ops:costs"])
def test_profit_pages(client, store, url_name, django_assert_max_num_queries):
    client.force_login(staff_in_role(roles.SUPER_ADMIN))

    def add(n):
        for _ in range(n):
            _delivered_with_line(store)

    assert_flat(client, reverse(url_name), add, django_assert_max_num_queries)


# --------------------------------------------------------------------------- layout context


def test_layout_built_once_per_request(rf, monkeypatch):
    calls = []
    monkeypatch.setattr(views, "_layout", lambda request: calls.append(1) or {"ops_nav": []})
    request = rf.get("/ops/")
    first = views.ops_context(request, title="A")
    second = views.ops_context(request, title="B")
    assert calls == [1]
    assert first["title"] == "A"
    assert second["title"] == "B"


def test_htmx_partial_skips_the_layout(client, store):
    client.force_login(staff_in_role(roles.OPS))
    url = reverse("ops:order-list")
    full = client.get(url)
    assert full.context.get("ops_nav")
    partial = client.get(url, **HX)
    assert partial.status_code == 200
    assert "ops_nav" not in partial.context
    restore = client.get(url, HTTP_HX_HISTORY_RESTORE_REQUEST="true", **HX)
    assert restore.context["ops_nav"]
