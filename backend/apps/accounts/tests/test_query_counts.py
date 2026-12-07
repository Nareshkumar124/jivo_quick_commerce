"""09 §1 (T-perf): `GET /addresses/` costs the same number of queries with 1 or 6 addresses."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.cart.tests.conftest import make_address
from apps.cms.services import get_app_config

pytestmark = pytest.mark.django_db


def queries(call) -> int:
    with CaptureQueriesContext(connection) as ctx:
        call()
    return len(ctx)


def test_addresses_do_not_grow(user, auth_client, django_assert_max_num_queries):
    get_app_config()  # the app-guard config is cached separately

    def get_list():
        response = auth_client.get("/api/v1/addresses/")
        assert response.status_code == 200, response.content
        return response.json()

    make_address(user, house="1")
    get_list()
    one = queries(get_list)
    for n in range(5):
        make_address(user, house=f"more {n}")
    with django_assert_max_num_queries(one):
        assert get_list()["count"] == 6
