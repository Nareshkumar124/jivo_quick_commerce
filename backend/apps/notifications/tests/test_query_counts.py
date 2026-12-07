"""09 §1 (T-perf): the inbox costs the same number of queries with 1 or 8 entries."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.cms.services import get_app_config
from apps.notifications.tests.test_inbox_api import LIST, entry

pytestmark = pytest.mark.django_db


def queries(call) -> int:
    with CaptureQueriesContext(connection) as ctx:
        call()
    return len(ctx)


def test_inbox_does_not_grow(user, auth_client, django_assert_max_num_queries):
    get_app_config()  # the app-guard config is cached separately

    def get_list():
        response = auth_client.get(LIST)
        assert response.status_code == 200, response.content
        return response.json()

    entry(user)
    get_list()
    one = queries(get_list)
    for n in range(7):
        entry(user, read=n % 2 == 0)
    with django_assert_max_num_queries(one):
        body = get_list()
    assert body["count"] == 8
    assert body["unread_count"] == 4
