"""09 §1 (T-perf): the customer's order list and order detail cost the same number of queries
with 1 order of 1 line as with 5 orders of 3 lines (no N+1 on the remote ~10 ms/query DB)."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.cms.services import get_app_config
from apps.orders.models import Order

pytestmark = pytest.mark.django_db

ORDERS = "/api/v1/orders/"


def queries(call) -> int:
    with CaptureQueriesContext(connection) as ctx:
        call()
    return len(ctx)


def place(checkout, *lines) -> Order:
    checkout.fill(*lines)
    return Order.objects.get(pk=checkout.place("COD")["order"]["id"])


def deliver(order: Order) -> None:
    Order.objects.filter(pk=order.pk).update(status="DELIVERED", delivered_at=timezone.now())


def test_order_list_and_detail_do_not_grow(checkout, shop, django_assert_max_num_queries):
    get_app_config()  # the app-guard config is cached separately
    first = place(checkout, (shop.chia, 1))
    deliver(first)

    def get_list():
        response = checkout.client.get(ORDERS)
        assert response.status_code == 200
        return response.json()

    def get_detail(order):
        response = checkout.client.get(f"{ORDERS}{order.pk}/")
        assert response.status_code == 200
        return response.json()

    get_list()
    list_one = queries(get_list)
    detail_one = queries(lambda: get_detail(first))

    orders = [
        place(checkout, (shop.canola_1l, 1), (shop.chia, 1), (shop.flax, 1)) for _ in range(4)
    ]
    for order in orders[:2]:
        deliver(order)

    with django_assert_max_num_queries(list_one):
        body = get_list()
    assert body["count"] == 5
    assert {o["line_count"] for o in body["results"]} == {1, 3}
    with django_assert_max_num_queries(detail_one):
        assert len(get_detail(orders[0])["items"]) == 3
    with django_assert_max_num_queries(detail_one):
        assert len(get_detail(orders[-1])["items"]) == 3
