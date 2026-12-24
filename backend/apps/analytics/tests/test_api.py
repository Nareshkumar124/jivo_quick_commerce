"""`POST /api/v1/events/` (customer funnel, 2026-12-24). Test ids P8-TC-funnel-nn."""

import json
import uuid

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.accounts.tests.factories import UserFactory
from apps.analytics import throttling
from apps.analytics.models import AppEvent
from apps.stores.tests.factories import DarkStoreFactory

URL = "/api/v1/events/"
APP_HEADERS = {
    "HTTP_X_APP_NAME": "customer",
    "HTTP_X_APP_VERSION": "1.1.2+22",
    "HTTP_X_PLATFORM": "android",
}

pytestmark = pytest.mark.django_db
NUL = chr(0)
DEVICE = "3f6c2a1e-9b4d-4c1a-8f2e-7d5b6a9c0e11"


def post_raw(client, events):
    """JSON with \\u escapes (as a phone would send them): lone surrogates survive."""
    body = json.dumps({"events": events}, ensure_ascii=True)
    return client.post(URL, body, content_type="application/json", **APP_HEADERS)


def device() -> str:
    return str(uuid.uuid4())


def event(name="app_open", device_id=None, **extra) -> dict:
    return {"name": name, "device_id": device_id or "3f6c2a1e-9b4d-4c1a-8f2e-7d5b6a9c0e11", **extra}


def post(client, events, **headers):
    return client.post(URL, {"events": events}, format="json", **{**APP_HEADERS, **headers})


class TestAnonymous:
    def test_anonymous_batch_is_stored(self, api_client):
        """P8-TC-funnel-01: no token -> 202, events stored without a user, with the app
        headers, the session id and the device clock."""
        response = post(
            api_client,
            [
                event("app_open", session_id="s-1", client_ts="2026-12-24T10:15:00Z"),
                event("home_view", session_id="s-1"),
            ],
        )
        assert response.status_code == 202, response.content
        assert response.json() == {"accepted": 2, "skipped": 0}
        rows = list(AppEvent.objects.order_by("id"))
        assert [r.name for r in rows] == ["app_open", "home_view"]
        first = rows[0]
        assert first.user_id is None
        assert first.store_id is None
        assert first.device_id == "3f6c2a1e-9b4d-4c1a-8f2e-7d5b6a9c0e11"
        assert first.session_id == "s-1"
        assert first.app_name == "customer"
        assert first.app_version == "1.1.2+22"
        assert first.platform == "android"
        assert first.client_ts.isoformat() == "2026-12-24T10:15:00+00:00"
        assert first.created_at is not None
        assert rows[1].client_ts is None

    def test_without_app_headers(self, api_client):
        """P8-TC-funnel-01: the X-App-* headers are optional (stored blank)."""
        response = api_client.post(URL, {"events": [event(session_id=None)]}, format="json")
        assert response.status_code == 202
        row = AppEvent.objects.get()
        assert (row.app_name, row.app_version, row.platform, row.session_id) == ("", "", "", "")

    def test_does_not_require_the_store_header(self, api_client):
        """P8-TC-funnel-07: no X-Store-Id is fine."""
        assert post(api_client, [event()]).status_code == 202


class TestUser:
    def test_valid_token_attaches_the_user(self, make_auth_client):
        """P8-TC-funnel-02: a valid access token links the events to the user."""
        user = UserFactory()
        response = post(make_auth_client(user), [event("add_to_cart"), event("cart_view")])
        assert response.status_code == 202
        assert set(AppEvent.objects.values_list("user_id", flat=True)) == {user.pk}

    def test_invalid_token_is_stored_anonymously(self, api_client):
        """P8-TC-funnel-03: a bad or expired token never gets 401; the batch is anonymous."""
        api_client.credentials(HTTP_AUTHORIZATION="Bearer not-a-token")
        response = post(api_client, [event()])
        assert response.status_code == 202
        assert AppEvent.objects.get().user_id is None

    def test_deleted_user_is_not_attached(self, make_auth_client):
        """P8-TC-funnel-03: an account in its deletion grace period is not linked."""
        user = UserFactory()
        client = make_auth_client(user)
        user.deleted_at = timezone.now()
        user.save(update_fields=["deleted_at"])
        assert post(client, [event()]).status_code == 202
        assert AppEvent.objects.get().user_id is None

    def test_rider_token_also_works(self, make_auth_client):
        """P8-TC-funnel-02: the token's app does not matter (no 403 from app checks)."""
        user = UserFactory()
        response = post(make_auth_client(user, app="rider"), [event()], HTTP_X_APP_NAME="rider")
        assert response.status_code == 202
        row = AppEvent.objects.get()
        assert (row.user_id, row.app_name) == (user.pk, "rider")


class TestNamesAndProps:
    def test_unknown_names_are_skipped_and_counted(self, api_client):
        """P8-TC-funnel-04: unknown names are skipped (counted), the rest stored."""
        response = post(
            api_client, [event("app_open"), event("made_up"), event("APP_OPEN"), event("search")]
        )
        assert response.status_code == 202
        assert response.json() == {"accepted": 2, "skipped": 2}
        assert sorted(AppEvent.objects.values_list("name", flat=True)) == ["app_open", "search"]

    def test_only_unknown_names(self, api_client):
        """P8-TC-funnel-04: a batch of only unknown names stores nothing, still 202."""
        response = post(api_client, [event("nope")])
        assert response.status_code == 202
        assert response.json() == {"accepted": 0, "skipped": 1}
        assert not AppEvent.objects.exists()

    def test_props_are_filtered(self, api_client):
        """P8-TC-funnel-05: only whitelisted keys, query cut to 60, PII-looking strings and
        nested values dropped."""
        props = {
            "product_id": 12,
            "variant_id": 34,
            "quantity": 2,
            "query": "  jivo   canola oil " + "x" * 100,
            "screen": "home",
            "phone": "+919876543210",
            "name": "Asha",
            "address": "12 MG Road",
            "reason": "call me on 98765 43210",
            "error_code": "a@b.co",
            "step": {"nested": True},
            "amount": "249.00",
        }
        assert post(api_client, [event("search", props=props)]).status_code == 202
        stored = AppEvent.objects.get().props
        assert set(stored) == {"product_id", "variant_id", "quantity", "query", "screen", "amount"}
        assert stored["query"].startswith("jivo canola oil x")
        assert len(stored["query"]) == 60
        assert stored["amount"] == "249.00"

    def test_nul_in_props_is_dropped_not_500(self, api_client):
        """P8-TC-funnel-12: a NUL character or lone surrogate in a props string never loses the
        batch (was a 500 from Postgres JSONB): the value is dropped, the event stored."""
        response = post_raw(
            api_client,
            [
                event("search", props={"query": f"a{NUL}b", "screen": "search"}),
                event("search", props={"reason": "x" + chr(0xD800) + "y"}),
            ],
        )
        assert response.status_code == 202, response.content
        assert response.json() == {"accepted": 2, "skipped": 0}
        assert sorted(AppEvent.objects.values_list("props", flat=True), key=len) == [
            {},
            {"screen": "search"},
        ]

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("session_id", f"s{NUL}"),
            ("session_id", "s" + chr(0xD800)),
            ("name", f"app_open{NUL}"),
            ("device_id", f"{DEVICE}{NUL}"),
            ("device_id", f"{DEVICE}\nmore"),
        ],
        ids=["session-nul", "session-surrogate", "name-nul", "device-nul", "device-newline"],
    )
    def test_nul_in_fields_is_400(self, api_client, field, value):
        """P8-TC-funnel-12: NUL, a lone surrogate or a trailing newline in name, device_id or
        session_id is a 400 VALIDATION_ERROR, never a 500."""
        response = post_raw(api_client, [event(**{field: value})])
        assert response.status_code == 400, response.content
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"
        assert not AppEvent.objects.exists()

    def test_device_id_trailing_newline_is_stripped(self, api_client):
        """P8-TC-funnel-12: surrounding whitespace is trimmed, never stored."""
        assert post_raw(api_client, [event(device_id=f"{DEVICE}\n")]).status_code == 202
        assert AppEvent.objects.get().device_id == DEVICE

    def test_props_must_be_an_object(self, api_client):
        """P8-TC-funnel-06: props that is not an object is a 400."""
        response = post(api_client, [event(props=["a"])])
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"


class TestShape:
    @pytest.mark.parametrize(
        "body",
        [
            {},
            {"events": []},
            {"events": "app_open"},
            {"events": [{"name": "app_open"}]},  # no device_id
            {"events": [{"device_id": "3f6c2a1e-9b4d-4c1a-8f2e-7d5b6a9c0e11"}]},  # no name
            {"events": [event(device_id="short")]},
            {"events": [event(device_id="has spaces in it")]},
            {"events": [event(device_id="x" * 65)]},
            {"events": [event(client_ts="yesterday")]},
            {"events": [event(session_id="s" * 65)]},
        ],
    )
    def test_bad_shape_is_400(self, api_client, body):
        """P8-TC-funnel-06: a malformed body is 400 VALIDATION_ERROR (envelope), nothing stored."""
        response = api_client.post(URL, body, format="json", **APP_HEADERS)
        assert response.status_code == 400, response.content
        error = response.json()["error"]
        assert error["code"] == "VALIDATION_ERROR"
        assert "events" in error["details"]
        assert not AppEvent.objects.exists()

    def test_batch_of_50_is_accepted(self, api_client):
        """P8-TC-funnel-06: 50 events (the maximum) in one INSERT."""
        post(api_client, [event(device_id=device())])  # warms the cached app config
        with CaptureQueriesContext(connection) as queries:
            response = post(api_client, [event("screen_view") for _ in range(50)])
        assert response.status_code == 202
        assert response.json()["accepted"] == 50
        inserts = [q for q in queries.captured_queries if q["sql"].startswith("INSERT")]
        assert len(inserts) == 1

    def test_batch_of_51_is_refused(self, api_client):
        """P8-TC-funnel-06: more than 50 events is a 400."""
        response = post(api_client, [event() for _ in range(51)])
        assert response.status_code == 400
        assert not AppEvent.objects.exists()

    def test_invalid_json_is_400(self, api_client):
        """P8-TC-funnel-06: a body that is not JSON is a 400 in the error envelope."""
        response = api_client.post(URL, "{not json", content_type="application/json")
        assert response.status_code == 400
        assert "error" in response.json()

    def test_query_count_with_token_and_store(self, make_auth_client):
        """P8-TC-funnel-02: user check, store check and one INSERT; no per-event queries."""
        store = DarkStoreFactory()
        client = make_auth_client(UserFactory())
        post(client, [event()])  # warms the cached app config
        with CaptureQueriesContext(connection) as queries:
            response = post(client, [event() for _ in range(10)], HTTP_X_STORE_ID=str(store.pk))
        assert response.status_code == 202
        assert len(queries.captured_queries) <= 3


class TestStore:
    def test_valid_store_header_is_recorded(self, api_client):
        """P8-TC-funnel-07: a valid X-Store-Id links the events to the store."""
        store = DarkStoreFactory()
        assert post(api_client, [event()], HTTP_X_STORE_ID=str(store.pk)).status_code == 202
        assert AppEvent.objects.get().store_id == store.pk

    @pytest.mark.parametrize("value", ["abc", "0", "999999999", ""])
    def test_bad_store_header_is_ignored(self, api_client, value):
        """P8-TC-funnel-07: a malformed or unknown store id is ignored, never an error."""
        assert post(api_client, [event()], HTTP_X_STORE_ID=value).status_code == 202
        assert AppEvent.objects.get().store_id is None


class TestThrottle:
    def test_per_device_limit(self, api_client, monkeypatch):
        """P8-TC-funnel-08: per device: the third batch in a minute from one device is 429;
        another device behind the same IP is still accepted."""
        monkeypatch.setattr(throttling.AppEventThrottle, "THROTTLE_RATES", {"app_events": "2/min"})
        one = device()
        assert post(api_client, [event(device_id=one)]).status_code == 202
        assert post(api_client, [event(device_id=one)]).status_code == 202
        response = post(api_client, [event(device_id=one)])
        assert response.status_code == 429
        assert response.json()["error"]["code"] == "RATE_LIMITED"
        assert post(api_client, [event(device_id=device())]).status_code == 202

    def test_per_user_limit(self, make_auth_client, monkeypatch):
        """P8-TC-funnel-08: with a token the limit is per user, whatever the device id."""
        monkeypatch.setattr(throttling.AppEventThrottle, "THROTTLE_RATES", {"app_events": "1/min"})
        client = make_auth_client(UserFactory())
        assert post(client, [event(device_id=device())]).status_code == 202
        assert post(client, [event(device_id=device())]).status_code == 429

    def test_ip_ceiling(self, api_client, monkeypatch):
        """P8-TC-funnel-08: rotating device ids still hits the per-IP ceiling."""
        monkeypatch.setattr(
            throttling.AppEventIpThrottle, "THROTTLE_RATES", {"app_events_ip": "2/min"}
        )
        assert post(api_client, [event(device_id=device())]).status_code == 202
        assert post(api_client, [event(device_id=device())]).status_code == 202
        assert post(api_client, [event(device_id=device())]).status_code == 429

    def test_fails_open_when_the_cache_is_down(self, api_client, monkeypatch):
        """P8-TC-funnel-08: a cache error never refuses events."""

        class DownCache:
            def get(self, *args, **kwargs):
                raise ConnectionError("redis down")

            set = get

        monkeypatch.setattr(throttling.AppEventIpThrottle, "cache", DownCache())
        monkeypatch.setattr(throttling.AppEventThrottle, "cache", DownCache())
        assert post(api_client, [event()]).status_code == 202

    def test_device_key_falls_back_to_ip_for_a_bad_body(self):
        """P8-TC-funnel-08: no usable device id in the body -> no device key."""

        class Req:
            data = {"events": "nope"}

        assert throttling._batch_device_id(Req()) is None
        Req.data = {"events": [{"device_id": "bad id"}]}
        assert throttling._batch_device_id(Req()) is None
        Req.data = {"events": [{"device_id": "3f6c2a1e-9b4d\n"}]}  # trailing newline
        assert throttling._batch_device_id(Req()) is None
        Req.data = {"events": [{"device_id": "3f6c2a1e-9b4d"}]}
        assert throttling._batch_device_id(Req()) == "3f6c2a1e-9b4d"
