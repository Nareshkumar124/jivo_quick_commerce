"""fix/throttle (2026-12-07): per-user scoped throttles on write endpoints that only had the
baseline. Each scope: the request over the limit gets 429 `RATE_LIMITED` in the standard error
envelope with `retry_after_seconds`; reads keep the baseline; rates are settings."""

from types import SimpleNamespace

import pytest

from apps.core import throttling
from apps.delivery import throttling as rider_throttling

pytestmark = pytest.mark.django_db

BASELINE = [throttling.BaselineAnonThrottle, throttling.BaselineUserThrottle]


def throttles_of(view_class, method: str = "GET") -> list[type]:
    view = view_class()
    view.request = SimpleNamespace(method=method)
    return [type(throttle) for throttle in view.get_throttles()]


def assert_rate_limited(response) -> None:
    assert response.status_code == 429
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "RATE_LIMITED"
    assert body["error"]["message"]
    assert body["error"]["details"]["retry_after_seconds"] >= 1
    assert response["Retry-After"]


CUSTOMER_CASES = [
    # (throttle class, scope, method, path, body)
    (throttling.CartWriteThrottle, "cart_write", "post", "/api/v1/cart/items/", {}),
    (throttling.CartWriteThrottle, "cart_write", "patch", "/api/v1/cart/items/999999/", {}),
    (throttling.CartWriteThrottle, "cart_write", "delete", "/api/v1/cart/items/999999/", None),
    (throttling.CartWriteThrottle, "cart_write", "patch", "/api/v1/cart/", {}),
    (throttling.CartWriteThrottle, "cart_write", "delete", "/api/v1/cart/", None),
    (throttling.OrderActionThrottle, "order_actions", "post", "/api/v1/orders/999999/cancel/", {}),
    (
        throttling.OrderActionThrottle,
        "order_actions",
        "post",
        "/api/v1/orders/999999/reorder/",
        {},
    ),
    (throttling.OrderActionThrottle, "order_actions", "post", "/api/v1/orders/999999/rating/", {}),
    (throttling.AccountWriteThrottle, "account_write", "patch", "/api/v1/me/", {}),
    (
        throttling.AccountWriteThrottle,
        "account_write",
        "post",
        "/api/v1/me/profile-prompt/skip/",
        {},
    ),
    (throttling.AccountWriteThrottle, "account_write", "post", "/api/v1/me/devices/", {}),
]


@pytest.mark.parametrize(("throttle", "scope", "method", "path", "body"), CUSTOMER_CASES)
def test_customer_write_scopes(
    user, make_auth_client, monkeypatch, throttle, scope, method, path, body
):
    monkeypatch.setattr(throttle, "THROTTLE_RATES", {scope: "1/min"})
    client = make_auth_client(user)
    first = getattr(client, method)(path, body, format="json")
    assert first.status_code != 429
    assert_rate_limited(getattr(client, method)(path, body, format="json"))
    # Per user: someone else is not affected.
    from apps.accounts.tests.factories import UserFactory

    other = make_auth_client(UserFactory())
    assert getattr(other, method)(path, body, format="json").status_code != 429


RIDER_TASK = "/api/v1/rider/tasks/999999"
RIDER_CASES = [
    (rider_throttling.RiderTaskActionThrottle, "rider_task_actions", "/api/v1/rider/shift/start/"),
    (rider_throttling.RiderTaskActionThrottle, "rider_task_actions", "/api/v1/rider/shift/end/"),
    (
        rider_throttling.RiderTaskActionThrottle,
        "rider_task_actions",
        "/api/v1/rider/offers/999999/accept/",
    ),
    (
        rider_throttling.RiderTaskActionThrottle,
        "rider_task_actions",
        "/api/v1/rider/offers/999999/reject/",
    ),
    (
        rider_throttling.RiderTaskActionThrottle,
        "rider_task_actions",
        f"{RIDER_TASK}/arrived-store/",
    ),
    (
        rider_throttling.RiderTaskActionThrottle,
        "rider_task_actions",
        f"{RIDER_TASK}/arrived-customer/",
    ),
    (rider_throttling.RiderTaskActionThrottle, "rider_task_actions", f"{RIDER_TASK}/deliver/"),
    (rider_throttling.RiderTaskActionThrottle, "rider_task_actions", f"{RIDER_TASK}/fail/"),
    (rider_throttling.RiderCodQrThrottle, "rider_cod_qr", f"{RIDER_TASK}/cod-qr/"),
]


@pytest.mark.parametrize(("throttle", "scope", "path"), RIDER_CASES)
def test_rider_action_scopes(user, make_auth_client, monkeypatch, throttle, scope, path):
    monkeypatch.setattr(throttle, "THROTTLE_RATES", {scope: "1/min"})
    client = make_auth_client(user, "rider")
    assert client.post(path, {}, format="json").status_code != 429
    assert_rate_limited(client.post(path, {}, format="json"))


def test_reads_keep_the_baseline():
    from apps.accounts.views import MeView
    from apps.cart.views import CartItemDetailView, CartView
    from apps.delivery import views as rider_views

    assert throttles_of(CartView, "GET") == BASELINE
    assert throttles_of(CartView, "PATCH") == [throttling.CartWriteThrottle]
    assert throttles_of(CartItemDetailView, "DELETE") == [throttling.CartWriteThrottle]
    assert throttles_of(MeView, "GET") == BASELINE
    assert throttles_of(MeView, "PATCH") == [throttling.AccountWriteThrottle]
    assert throttles_of(rider_views.CurrentTaskView) == BASELINE
    assert throttles_of(rider_views.DeliverView, "POST") == [
        rider_throttling.RiderTaskActionThrottle
    ]
    assert throttles_of(rider_views.CodQrView, "POST") == [rider_throttling.RiderCodQrThrottle]


def test_rates_are_settings(settings):
    rates = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
    assert rates["cart_write"] == "120/min"
    assert rates["order_actions"] == "30/hour"
    assert rates["account_write"] == "60/hour"
    assert rates["rider_task_actions"] == "30/min"
    assert rates["rider_cod_qr"] == "20/hour"
    # Generous: ops can set a 5 s upload interval (12/min), plus resends after lost responses.
    assert rates["rider_locations"] == "30/min"


def test_throttle_cache_is_redis(settings):
    """DRF throttles count in the default cache (`django.core.cache.cache`), which is Redis
    (never locmem) in every settings module."""
    from django.core.cache import cache, caches

    assert throttling.CartWriteThrottle().cache is cache
    assert "redis" in type(caches["default"]).__name__.lower()
    assert "redis" in settings.CACHES["default"]["BACKEND"].lower()
