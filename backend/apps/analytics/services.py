"""App usage events (customer funnel, 2026-12-24): store a batch, purge old rows, the funnel.

Rules (06 §2.7a, 09 §3):
- Unknown event names are skipped and counted, never an error (older and newer apps send
  different sets).
- `props` keeps only `ALLOWED_PROPS` with scalar values; strings are trimmed (`query` to 60
  characters, others to 100) and a string that looks like a phone number or an email is
  dropped. The cleaned props are at most `MAX_PROPS_BYTES` of JSON (keys dropped from the end).
- The user is attached only from a valid access token; the store only from a valid
  `X-Store-Id`. Neither is ever an error: the event is stored without them.
"""

import json
import logging
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.analytics.choices import ALLOWED_PROPS, FUNNEL_STEPS, EventName
from apps.analytics.models import AppEvent

logger = logging.getLogger(__name__)

MAX_BATCH = 50
MAX_PROPS_BYTES = 1024
MAX_QUERY_CHARS = 60
MAX_STRING_CHARS = 100
_MAX_INT = 10**12
_EVENT_NAMES = frozenset(EventName.values)
# Ten or more digits (spaces, dashes, dots, brackets and + allowed between them): a phone
# number, an Aadhaar-like id or a card number. Something@something: an email.
_PHONE_RE = re.compile(r"(?:\d[\s\-.()+]*){10,}")
_EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+")


@dataclass(frozen=True, slots=True)
class RecordResult:
    accepted: int
    skipped: int


def is_storable_text(value: str) -> bool:
    """False for text Postgres cannot store: a NUL character (JSONB and text refuse it) or a
    lone UTF-16 surrogate (not encodable as UTF-8)."""
    if "\x00" in value:
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _clean_value(key: str, value):
    """A safe scalar for `key`, or None to drop it."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value if -_MAX_INT < value < _MAX_INT else None
    if isinstance(value, float):
        return value if math.isfinite(value) and abs(value) < _MAX_INT else None
    if isinstance(value, str):
        if not is_storable_text(value):
            return None
        text = " ".join(value.split())
        if not text or _PHONE_RE.search(text) or _EMAIL_RE.search(text):
            return None
        return text[: MAX_QUERY_CHARS if key == "query" else MAX_STRING_CHARS]
    return None  # lists, objects, null


def _size(props: dict) -> int:
    return len(json.dumps(props, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def clean_props(raw) -> dict:
    """Only whitelisted keys with safe scalar values, at most MAX_PROPS_BYTES of JSON."""
    if not isinstance(raw, dict):
        return {}
    props = {}
    for key in ALLOWED_PROPS:  # fixed order, so the size cut is predictable
        if key in raw:
            value = _clean_value(key, raw[key])
            if value is not None:
                props[key] = value
    while props and _size(props) > MAX_PROPS_BYTES:
        props.popitem()
    return props


def resolve_user_id(token_user_id: str | None) -> int | None:
    """The id of an active, not deleted user from a validated token's user id, else None."""
    if not token_user_id or not str(token_user_id).isdigit():
        return None
    from apps.accounts.models import User

    return (
        User.objects.filter(pk=int(token_user_id), is_active=True, deleted_at__isnull=True)
        .values_list("pk", flat=True)
        .first()
    )


def resolve_store_id(store_id: int | None) -> int | None:
    """`store_id` when such a store exists, else None (a deactivated store is still recorded:
    the event happened)."""
    if store_id is None:
        return None
    from apps.stores.models import DarkStore

    return DarkStore.objects.filter(pk=store_id).values_list("pk", flat=True).first()


def _app_version(client_info) -> str:
    if client_info is None or client_info.app_version is None:
        return ""
    if client_info.build_number is not None:
        return f"{client_info.app_version}+{client_info.build_number}"
    return client_info.app_version


def record_events(
    events: list[dict], *, user_id: int | None, store_id: int | None, client_info=None
) -> RecordResult:
    """Store a validated batch in one INSERT. Unknown names are skipped (counted)."""
    app_name = (client_info.app_name or "") if client_info else ""
    platform = (client_info.platform or "") if client_info else ""
    app_version = _app_version(client_info)
    rows = []
    skipped = 0
    for event in events:
        if event["name"] not in _EVENT_NAMES:
            skipped += 1
            continue
        rows.append(
            AppEvent(
                user_id=user_id,
                device_id=event["device_id"],
                session_id=event.get("session_id") or "",
                name=event["name"],
                props=clean_props(event.get("props")),
                store_id=store_id,
                app_name=app_name,
                app_version=app_version,
                platform=platform,
                client_ts=event.get("client_ts"),
            )
        )
    if rows:
        AppEvent.objects.bulk_create(rows)
    if skipped:
        logger.info("analytics: skipped %s event(s) with unknown names", skipped)
    return RecordResult(accepted=len(rows), skipped=skipped)


def purge_old_events(now=None, batch_size: int = 5000) -> int:
    """Delete events older than APP_EVENT_RETENTION_DAYS, in batches."""
    cutoff = (now or timezone.now()) - timedelta(days=settings.APP_EVENT_RETENTION_DAYS)
    total = 0
    while True:
        ids = list(
            AppEvent.objects.filter(created_at__lt=cutoff).values_list("pk", flat=True)[:batch_size]
        )
        if not ids:
            return total
        deleted, _ = AppEvent.objects.filter(pk__in=ids).delete()
        total += deleted


def unlink_user(user_id: int) -> int:
    """Account anonymisation (DPDP): the user's events stay, without the user link."""
    return AppEvent.objects.filter(user_id=user_id).update(user=None)


# --------------------------------------------------------------------------- funnel report

IST = ZoneInfo("Asia/Kolkata")


@dataclass
class FunnelReport:
    days: list[date]
    steps: tuple[str, ...]
    by_day: dict[date, dict[str, int]]  # day -> step -> distinct devices
    totals: dict[str, int]  # step -> distinct devices over the whole period
    order_failed_by_code: dict[str, int]  # error_code -> order_failed events
    serviceability_fail_events: int
    serviceability_fail_devices: int


def funnel_report(days: int, *, store_code: str | None = None, now=None) -> FunnelReport:
    """Distinct devices per funnel step per IST day for the last `days` IST days (today
    included), plus order failures by error code and not-served locations."""
    now = now or timezone.now()
    today = now.astimezone(IST).date()
    first = today - timedelta(days=days - 1)
    start = datetime.combine(first, datetime.min.time(), tzinfo=IST)
    events = AppEvent.objects.filter(created_at__gte=start)
    if store_code:
        events = events.filter(store__code=store_code)

    steps = tuple(str(step) for step in FUNNEL_STEPS)
    funnel = events.filter(name__in=steps)
    by_day: dict[date, dict[str, int]] = defaultdict(dict)
    rows = (
        funnel.annotate(day=TruncDate("created_at", tzinfo=IST))
        .values("day", "name")
        .annotate(devices=Count("device_id", distinct=True))
        .order_by()
    )
    for row in rows:
        by_day[row["day"]][row["name"]] = row["devices"]
    totals = {
        row["name"]: row["devices"]
        for row in funnel.values("name")
        .annotate(devices=Count("device_id", distinct=True))
        .order_by()
    }

    failed: Counter = Counter()
    for row in (
        events.filter(name=EventName.ORDER_FAILED)
        .values("props__error_code")
        .annotate(n=Count("id"))
        .order_by()
    ):
        code = row["props__error_code"]
        failed[str(code) if code not in (None, "") else "(none)"] += row["n"]

    not_served = events.filter(name=EventName.SERVICEABILITY_FAIL).aggregate(
        n=Count("id"), devices=Count("device_id", distinct=True)
    )
    return FunnelReport(
        days=[first + timedelta(days=i) for i in range(days)],
        steps=steps,
        by_day=dict(by_day),
        totals=totals,
        order_failed_by_code=dict(failed.most_common()),
        serviceability_fail_events=not_served["n"],
        serviceability_fail_devices=not_served["devices"],
    )
