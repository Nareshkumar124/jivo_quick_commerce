"""Analytics services, retention task, funnel report (2026-12-24). Test ids P8-TC-funnel-nn."""

import json
from datetime import UTC, datetime, timedelta
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone
from freezegun import freeze_time

from apps.accounts.tests.factories import UserFactory
from apps.analytics import services, tasks
from apps.analytics.models import AppEvent
from apps.stores.tests.factories import DarkStoreFactory

NUL = chr(0)
LONE_SURROGATE = chr(0xD800)


def make(name, device="dev-0001", at=None, **fields):
    row = AppEvent.objects.create(name=name, device_id=device, **fields)
    if at is not None:
        AppEvent.objects.filter(pk=row.pk).update(created_at=at)
    return row


class TestCleanProps:
    def test_only_allowed_scalars(self):
        """P8-TC-funnel-05: unknown keys, nulls, lists and objects are dropped."""
        assert services.clean_props(
            {"product_id": 1, "x": 2, "screen": None, "step": [1], "reason": {"a": 1}}
        ) == {"product_id": 1}

    def test_not_a_dict(self):
        """P8-TC-funnel-05."""
        assert services.clean_props(None) == {}
        assert services.clean_props("text") == {}

    def test_numbers_and_booleans(self):
        """P8-TC-funnel-05: ints and finite floats kept, huge or non-finite dropped."""
        assert services.clean_props(
            {"quantity": 3, "amount": 249.5, "step": True, "order_id": 10**13}
        ) == {"quantity": 3, "amount": 249.5, "step": True}
        assert services.clean_props({"amount": float("nan")}) == {}
        assert services.clean_props({"amount": float("inf")}) == {}

    @pytest.mark.parametrize(
        "value",
        ["+919876543210", "98765-43210", "call 9876543210 now", "me@example.com", "   "],
    )
    def test_pii_looking_strings_dropped(self, value):
        """P8-TC-funnel-05: phone numbers and emails never stored."""
        assert services.clean_props({"reason": value}) == {}

    def test_short_numbers_kept(self):
        """P8-TC-funnel-05: an ordinary code or pincode-sized number is not a phone."""
        assert services.clean_props({"reason": "pincode 160022", "step": "2"}) == {
            "step": "2",
            "reason": "pincode 160022",
        }

    @pytest.mark.parametrize(
        "value", [f"a{NUL}b", NUL, f"bad {LONE_SURROGATE} text"], ids=["nul", "only-nul", "surr"]
    )
    def test_unstorable_text_dropped(self, value):
        """P8-TC-funnel-12: a NUL character or a lone surrogate (Postgres would refuse the
        row) drops that value; the other props stay."""
        assert services.clean_props({"query": value, "screen": "home"}) == {"screen": "home"}
        assert services.is_storable_text(value) is False
        assert services.is_storable_text("plain") is True

    def test_string_lengths(self):
        """P8-TC-funnel-05: query 60 characters, other strings 100."""
        props = services.clean_props({"query": "q" * 200, "screen": "s" * 200})
        assert len(props["query"]) == 60
        assert len(props["screen"]) == 100

    def test_at_most_1_kb(self):
        """P8-TC-funnel-05: the cleaned props fit in 1 KB (keys dropped from the end)."""
        raw = {key: chr(0x939) * 100 for key in services.ALLOWED_PROPS}  # 3 bytes per char
        props = services.clean_props(raw)
        size = len(json.dumps(props, separators=(",", ":"), ensure_ascii=False).encode())
        assert 0 < size <= services.MAX_PROPS_BYTES
        assert "screen" in props  # the first keys survive
        assert "reason" not in props


@pytest.mark.django_db
class TestResolve:
    def test_user(self):
        """P8-TC-funnel-02: only an active, not deleted user is attached."""
        user = UserFactory()
        assert services.resolve_user_id(str(user.pk)) == user.pk
        assert services.resolve_user_id(None) is None
        assert services.resolve_user_id("abc") is None
        assert services.resolve_user_id("987654321") is None
        user.is_active = False
        user.save(update_fields=["is_active"])
        assert services.resolve_user_id(str(user.pk)) is None

    def test_store(self):
        """P8-TC-funnel-07."""
        store = DarkStoreFactory()
        assert services.resolve_store_id(store.pk) == store.pk
        assert services.resolve_store_id(None) is None
        assert services.resolve_store_id(987654321) is None


@pytest.mark.django_db
class TestRetention:
    def test_purge_task_deletes_only_old_events(self, settings):
        """P8-TC-funnel-09: the daily task deletes events older than 180 days."""
        settings.APP_EVENT_RETENTION_DAYS = 180
        now = timezone.now()
        old = make("app_open", at=now - timedelta(days=181))
        older = make("home_view", at=now - timedelta(days=400))
        kept = make("app_open", at=now - timedelta(days=179))
        assert tasks.purge_old_events() == 2
        assert list(AppEvent.objects.values_list("pk", flat=True)) == [kept.pk]
        assert not AppEvent.objects.filter(pk__in=[old.pk, older.pk]).exists()
        assert tasks.purge_old_events() == 0  # idempotent

    def test_purge_in_batches(self):
        """P8-TC-funnel-09: batches loop until nothing is left."""
        at = timezone.now() - timedelta(days=365)
        for i in range(5):
            make("app_open", device=f"dev-{i:04d}", at=at)
        assert services.purge_old_events(batch_size=2) == 5
        assert not AppEvent.objects.exists()

    def test_registered_in_beat(self, settings):
        """P8-TC-funnel-09: scheduled daily, on the slow queue."""
        entries = list(settings.CELERY_BEAT_SCHEDULE.values())
        assert any(e["task"] == "analytics.purge_old_events" for e in entries)
        assert "analytics.purge_old_events" in settings.CELERY_SLOW_TASKS


@pytest.mark.django_db
def test_anonymisation_unlinks_events():
    """P8-TC-funnel-11: an anonymised account's events stay, without the user link."""
    from apps.accounts.services.auth import anonymise_user

    user = UserFactory()
    make("app_open", user=user)
    user.deleted_at = timezone.now() - timedelta(days=60)
    user.save(update_fields=["deleted_at"])
    assert anonymise_user(user.pk) is True
    row = AppEvent.objects.get()
    assert row.user_id is None


# IST day 2026-12-23 runs from 2026-12-22T18:30Z to 2026-12-23T18:30Z.
NOW = datetime(2026, 12, 24, 6, 0, tzinfo=UTC)  # 11:30 IST on 24 Dec
DAY1 = datetime(2026, 12, 22, 19, 0, tzinfo=UTC)  # 00:30 IST on 23 Dec
DAY2 = datetime(2026, 12, 24, 4, 0, tzinfo=UTC)  # 09:30 IST on 24 Dec


@pytest.fixture
def funnel_data(db):
    store = DarkStoreFactory(code="CHD01")
    other = DarkStoreFactory(code="CHD02")
    # Day 1: two devices open, one reaches the cart; the same device twice counts once.
    make("app_open", "dev-a", DAY1, store=store)
    make("app_open", "dev-a", DAY1, store=store)
    make("app_open", "dev-b", DAY1, store=other)
    make("home_view", "dev-a", DAY1, store=store)
    make("add_to_cart", "dev-a", DAY1, store=store)
    make("cart_view", "dev-a", DAY1, store=store)
    # Day 2: dev-a comes back and orders; one order failure before.
    make("app_open", "dev-a", DAY2, store=store)
    make("place_order_tap", "dev-a", DAY2, store=store)
    make("order_failed", "dev-a", DAY2, store=store, props={"error_code": "OUT_OF_STOCK"})
    make("order_failed", "dev-a", DAY2, store=store, props={"error_code": "OUT_OF_STOCK"})
    make("order_failed", "dev-c", DAY2, props={})
    make("order_placed", "dev-a", DAY2, store=store)
    make("serviceability_fail", "dev-d", DAY2)
    make("serviceability_fail", "dev-d", DAY2)
    make("serviceability_fail", "dev-e", DAY2)
    # Outside the window (and noise that is not a funnel step).
    make("app_open", "dev-z", NOW - timedelta(days=30))
    make("search", "dev-a", DAY2, props={"query": "oil"})
    return store


@pytest.mark.django_db
class TestFunnelReport:
    def test_service_counts_distinct_devices_per_ist_day(self, funnel_data):
        """P8-TC-funnel-10: distinct devices per step per IST day, plus totals."""
        report = services.funnel_report(2, now=NOW)
        d1, d2 = report.days
        assert (d1.isoformat(), d2.isoformat()) == ("2026-12-23", "2026-12-24")
        assert report.by_day[d1] == {
            "app_open": 2,
            "home_view": 1,
            "add_to_cart": 1,
            "cart_view": 1,
        }
        assert report.by_day[d2] == {"app_open": 1, "place_order_tap": 1, "order_placed": 1}
        assert report.totals["app_open"] == 2  # dev-a both days counts once
        assert report.order_failed_by_code == {"OUT_OF_STOCK": 2, "(none)": 1}
        assert (report.serviceability_fail_events, report.serviceability_fail_devices) == (3, 2)

    def test_store_filter(self, funnel_data):
        """P8-TC-funnel-10: --store keeps only that store's events."""
        report = services.funnel_report(2, store_code="CHD02", now=NOW)
        assert report.totals == {"app_open": 1}
        assert report.order_failed_by_code == {}

    @freeze_time(NOW)
    def test_command_output(self, funnel_data):
        """P8-TC-funnel-10: the command prints the table, failures and not-served counts."""
        out = StringIO()
        call_command("funnel_report", "--days", "2", stdout=out)
        text = out.getvalue()
        lines = text.splitlines()
        assert lines[0] == "Funnel, last 2 IST day(s), all stores (distinct devices per step)"
        assert lines[1].split() == [
            "day",
            "open",
            "home",
            "product",
            "add",
            "cart",
            "checkout",
            "address",
            "place",
            "ordered",
        ]
        day1 = next(line for line in lines if line.startswith("2026-12-23"))
        assert day1.split()[1:] == ["2", "1", "0", "1", "1", "0", "0", "0", "0"]
        day2 = next(line for line in lines if line.startswith("2026-12-24"))
        assert day2.split()[1:] == ["1", "0", "0", "0", "0", "0", "0", "1", "1"]
        total = next(line for line in lines if line.startswith("total"))
        assert total.split()[1:] == ["2", "1", "0", "1", "1", "0", "0", "1", "1"]
        assert "Conversion app_open -> order_placed: 50.0%" in text
        assert "OUT_OF_STOCK" in text
        assert "(none)" in text
        assert "serviceability_fail: 3 event(s), 2 device(s)" in text

    @freeze_time(NOW)
    def test_command_with_store_and_empty(self, funnel_data):
        """P8-TC-funnel-10: a store with no events prints zeros and no conversion line."""
        DarkStoreFactory(code="EMPTY1")
        out = StringIO()
        call_command("funnel_report", "--days", "1", "--store", "EMPTY1", stdout=out)
        text = out.getvalue()
        assert "store EMPTY1" in text
        assert "Conversion" not in text
        assert "  (none)" in text

    def test_command_rejects_bad_arguments(self, db):
        """P8-TC-funnel-10."""
        with pytest.raises(CommandError):
            call_command("funnel_report", "--days", "0", stdout=StringIO())
        with pytest.raises(CommandError):
            call_command("funnel_report", "--store", "NOPE", stdout=StringIO())
