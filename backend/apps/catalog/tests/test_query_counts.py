"""09 §1 (T-perf): the product list, a category's products, search and the category tree cost
the same number of queries with 5 more products (2 variants and images each) on sale."""

from decimal import Decimal
from unittest import mock

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.catalog.tests.factories import (
    CategoryFactory,
    ProductFactory,
    ProductImageFactory,
    VariantFactory,
)
from apps.cms.services import get_app_config
from apps.inventory.tests.factories import stock

pytestmark = pytest.mark.django_db

PATHS = (
    "/api/v1/products/",
    "/api/v1/products/?category=edible-oils",
    "/api/v1/products/?category=edible-oils&sort=price_asc",
    "/api/v1/products/?collection=bestsellers",
    "/api/v1/search/?q=oil",
    "/api/v1/categories/",
    "/api/v1/home/",
)


def _bypass_cache(kind, store_id, parts, build):
    return build()


def queries(call) -> int:
    with CaptureQueriesContext(connection) as ctx:
        call()
    return len(ctx)


def test_catalog_lists_do_not_grow(store_client, world, django_assert_max_num_queries):
    get_app_config()  # the app-guard config is cached separately

    def get(path):
        def call():
            response = store_client.get(path)
            assert response.status_code == 200, response.content
            return response.json()

        return call

    with mock.patch("apps.catalog.views.cached", side_effect=_bypass_cache):
        for path in PATHS:
            get(path)()  # warm the store snapshot (cached separately)
        before = {path: queries(get(path)) for path in PATHS}
        for n in range(5):
            category = CategoryFactory(parent=world.oils, slug=f"perf-oil-{n}")
            product = ProductFactory(name=f"Jivo Perf Oil {n}", category=category)
            for size in ("1 L", "5 L"):
                variant = VariantFactory(
                    product=product,
                    name=size,
                    mrp=Decimal("300.00"),
                    selling_price=Decimal("250.00"),
                )
                stock(world.store, variant, 5)
                world.bestsellers.items.create(variant=variant, sort_order=10 + n)
                ProductImageFactory(product=product, variant=variant)
            ProductImageFactory(product=product)
        for path in PATHS:
            with django_assert_max_num_queries(before[path]):
                get(path)()
