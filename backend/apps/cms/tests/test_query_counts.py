"""09 §1 (T-perf): `GET /config/app/` reads at most 2 queries when the cache is cold (the config
row and its version policies) and none when warm, however many version policies exist."""

import pytest
from django.core.cache import cache

from apps.cms.models import AppConfig
from apps.cms.services import CACHE_KEY

pytestmark = pytest.mark.django_db

HEADERS = {"X-App-Name": "customer", "X-App-Version": "1.0.0", "X-Platform": "android"}


def test_config_is_constant(api_client, django_assert_max_num_queries):
    AppConfig.load()
    cache.delete(CACHE_KEY)
    with django_assert_max_num_queries(2):
        assert api_client.get("/api/v1/config/app/", headers=HEADERS).status_code == 200
    with django_assert_max_num_queries(0):
        assert api_client.get("/api/v1/config/app/", headers=HEADERS).status_code == 200
