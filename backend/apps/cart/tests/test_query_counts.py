"""09 §1 (T-perf): `GET /cart/` (with an address set) costs the same number of queries with 1
plain line as with 4 (the tiered-lines case is in test_price_tiers.py)."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.cms.services import get_app_config

pytestmark = pytest.mark.django_db

CART = "/api/v1/cart/"


def queries(call) -> int:
    with CaptureQueriesContext(connection) as ctx:
        call()
    return len(ctx)


def test_cart_does_not_grow(auth_client, shop, address, django_assert_max_num_queries):
    get_app_config()  # the app-guard config is cached separately
    headers = shop.headers()

    def add(variant, quantity=1):
        response = auth_client.post(
            f"{CART}items/", {"variant_id": variant.pk, "quantity": quantity}, headers=headers
        )
        assert response.status_code == 200, response.content

    def get_cart():
        response = auth_client.get(CART, headers=headers)
        assert response.status_code == 200, response.content
        return response.json()

    add(shop.canola_1l)
    assert auth_client.patch(CART, {"address_id": address.pk}, headers=headers).status_code == 200
    get_cart()
    one = queries(get_cart)
    for variant in (shop.canola_5l, shop.chia, shop.flax):
        add(variant)
    with django_assert_max_num_queries(one):
        assert len(get_cart()["items"]) == 4
