"""Cached app configuration, read on every app request by the force-update/maintenance guard.

The cache is best-effort (09 §2: Redis holds only cache, broker and ephemeral data). If Redis is
unreachable, the snapshot is read from the database on every request and the API keeps working.
"""

import logging
from dataclasses import dataclass, field

import redis
from django.core.cache import cache
from django.db import transaction

from apps.accounts.choices import AppName, LoginMethod, LoginMethodSetting
from apps.cms.models import (
    DEFAULT_DELIVERY_PROMISE_MINUTES,
    HOME_TEXT_FIELDS,
    SINGLETON_ID,
    AppConfig,
)
from apps.core import audit

logger = logging.getLogger(__name__)

CACHE_KEY = "cms:app-config:v5"  # v5: delivery promise (2026-12-07)
CACHE_SECONDS = 60


def parse_version(version: str | None) -> tuple[int, ...] | None:
    """`"1.4"` -> `(1, 4, 0, 0)`: padded so versions of different lengths compare correctly."""
    if not version:
        return None
    parts = [int(part) for part in version.split(".")]
    return tuple(parts + [0] * (4 - len(parts)))


@dataclass(frozen=True)
class VersionPolicy:
    min_supported_version: str
    latest_version: str
    store_url: str


@dataclass(frozen=True)
class ConfigSnapshot:
    maintenance: bool
    maintenance_message: str
    support_phone: str
    support_email: str
    terms_url: str
    privacy_url: str
    refund_url: str
    terms_version: str
    rider_location_active_interval_seconds: int
    rider_location_idle_interval_seconds: int
    rider_location_active_sample_seconds: int = 5
    rider_location_idle_sample_seconds: int = 30
    rider_location_max_batch: int = 50
    customer_login_methods: str = LoginMethodSetting.PHONE
    rider_login_methods: str = LoginMethodSetting.PHONE
    feature_flags: dict = field(default_factory=dict)
    home_texts: dict = field(default_factory=dict)
    delivery_promise_minutes: int = DEFAULT_DELIVERY_PROMISE_MINUTES
    versions: dict[tuple[str, str], VersionPolicy] = field(default_factory=dict)

    def version_policy(self, app: str | None, platform: str | None) -> VersionPolicy | None:
        if not app or not platform:
            return None
        return self.versions.get((app, platform))


def _build_snapshot() -> ConfigSnapshot:
    config = AppConfig.load()
    return ConfigSnapshot(
        maintenance=config.maintenance,
        maintenance_message=config.maintenance_message,
        support_phone=config.support_phone,
        support_email=config.support_email,
        terms_url=config.terms_url,
        privacy_url=config.privacy_url,
        refund_url=config.refund_url,
        terms_version=config.terms_version,
        rider_location_active_interval_seconds=config.rider_location_active_interval_seconds,
        rider_location_idle_interval_seconds=config.rider_location_idle_interval_seconds,
        rider_location_active_sample_seconds=config.rider_location_active_sample_seconds,
        rider_location_idle_sample_seconds=config.rider_location_idle_sample_seconds,
        rider_location_max_batch=config.rider_location_max_batch,
        customer_login_methods=config.customer_login_methods,
        rider_login_methods=config.rider_login_methods,
        feature_flags={str(k): bool(v) for k, v in (config.feature_flags or {}).items()},
        home_texts={name: (getattr(config, name) or "").strip() for name in HOME_TEXT_FIELDS},
        delivery_promise_minutes=config.delivery_promise_minutes,
        versions={
            (row.app, row.platform): VersionPolicy(
                row.min_supported_version, row.latest_version, row.store_url
            )
            for row in config.versions.all()
        },
    )


def rider_location_settings(config: ConfigSnapshot | None = None) -> dict:
    """The `RiderLocationSettings` body (config/app and the rider shift/location responses)."""
    config = config or get_app_config()
    return {
        "active_interval_seconds": config.rider_location_active_interval_seconds,
        "idle_interval_seconds": config.rider_location_idle_interval_seconds,
        "active_sample_seconds": config.rider_location_active_sample_seconds,
        "idle_sample_seconds": config.rider_location_idle_sample_seconds,
        "max_batch": config.rider_location_max_batch,
    }


def delivery_promise_minutes(config: ConfigSnapshot | None = None) -> int:
    """08 §8: the promised delivery window in minutes (`AppConfig.delivery_promise_minutes`,
    default 24 hours). Order placement sets `eta_at` = placement + this; serviceability shows it."""
    config = config or get_app_config()
    return config.delivery_promise_minutes


def home_texts(config: ConfigSnapshot | None = None) -> dict:
    """The `HomeTexts` body of `config/app`: every key is always present; a blank text is
    `null`, which tells the customer app to show its own built-in (translated) text."""
    config = config or get_app_config()
    return {
        api_key: config.home_texts.get(name) or None
        for name, (api_key, _, _) in HOME_TEXT_FIELDS.items()
    }


def get_app_config() -> ConfigSnapshot:
    try:
        snapshot = cache.get(CACHE_KEY)
    except redis.RedisError:
        logger.warning("App config cache unavailable; reading from the database", exc_info=True)
        return _build_snapshot()
    if snapshot is None:
        snapshot = _build_snapshot()
        try:
            cache.set(CACHE_KEY, snapshot, CACHE_SECONDS)
        except redis.RedisError:
            logger.warning("App config cache unavailable; not caching", exc_info=True)
    return snapshot


def _drop_cached_snapshot() -> None:
    try:
        cache.delete(CACHE_KEY)
    except redis.RedisError:
        # Redis down: nothing is being served from it either; entries expire in CACHE_SECONDS.
        logger.warning("App config cache unavailable; could not invalidate", exc_info=True)


def invalidate_app_config(**kwargs) -> None:
    """Drop the cached snapshot now and again after commit, so a request that re-cached the old
    row before the admin's transaction committed cannot keep it for CACHE_SECONDS."""
    _drop_cached_snapshot()
    transaction.on_commit(_drop_cached_snapshot)


# --------------------------------------------------------------------------- login methods
# 2026-11-28: which sign-in methods each app offers (phone OTP, email OTP or both). Stored on the
# `AppConfig` row, so staff change it without a redeploy; read through the cached snapshot,
# which the save signal drops (`invalidate_app_config`).

_LOGIN_METHOD_FIELD = {
    AppName.CUSTOMER: "customer_login_methods",
    AppName.RIDER: "rider_login_methods",
}
_SETTING_METHODS = {
    LoginMethodSetting.PHONE: [LoginMethod.PHONE.value],
    LoginMethodSetting.EMAIL: [LoginMethod.EMAIL.value],
    LoginMethodSetting.BOTH: [LoginMethod.PHONE.value, LoginMethod.EMAIL.value],
}


def login_method_setting(app: str, config: ConfigSnapshot | None = None) -> str:
    """The switch value (`phone`/`email`/`both`) for `app` (`customer`/`rider`)."""
    config = config or get_app_config()
    return getattr(config, _LOGIN_METHOD_FIELD[AppName(app)])


def login_methods(app: str, config: ConfigSnapshot | None = None) -> list[str]:
    """The methods the app's login screen offers, in display order (`["phone", "email"]`)."""
    setting = login_method_setting(app, config)
    return list(_SETTING_METHODS.get(setting, _SETTING_METHODS[LoginMethodSetting.PHONE]))


def set_login_methods(app: str, setting: str, *, actor=None, ip: str | None = None) -> AppConfig:
    """Change one app's login switch (for the admin). Audited as `config.login_methods`; the
    cached snapshot is dropped by the save signal. Raises ValueError for an unknown app or
    value. No-op (no audit entry) when the value is unchanged."""
    field_name = _LOGIN_METHOD_FIELD[AppName(app)]
    setting = LoginMethodSetting(setting)
    with transaction.atomic():
        AppConfig.load()  # the row exists before it is locked
        config = AppConfig.objects.select_for_update().get(pk=SINGLETON_ID)
        before = getattr(config, field_name)
        if before == setting:
            return config
        setattr(config, field_name, setting.value)
        config.save(update_fields=[field_name, "updated_at"])
        audit.record(
            actor,
            "config.login_methods",
            config,
            {"app": str(app), "before": before, "after": setting.value},
            ip=ip,
        )
    return config


# --------------------------------------------------------------------------- P7: pages and FAQs
# Public, read-mostly content: the API body is cached per slug / per app and dropped whenever a
# page or FAQ is saved or deleted (apps.cms.apps). Like the app config, the cache is best-effort.

PAGE_CACHE_SECONDS = 300
FAQ_CACHE_SECONDS = 300
PAGE_CACHE_KEY = "cms:page:v1:{slug}"
FAQ_CACHE_KEY = "cms:faqs:v1:{app}"
_MISSING = "__missing__"  # cached "no such page", so unknown slugs do not hit the DB each time


def _cache_get(key: str):
    try:
        return cache.get(key)
    except redis.RedisError:
        logger.warning("CMS cache unavailable; reading from the database", exc_info=True)
        return None


def _cache_set(key: str, value, seconds: int) -> None:
    try:
        cache.set(key, value, seconds)
    except redis.RedisError:
        logger.warning("CMS cache unavailable; not caching", exc_info=True)


def _cache_delete_many(keys: list[str]) -> None:
    try:
        cache.delete_many(keys)
    except redis.RedisError:
        logger.warning("CMS cache unavailable; could not invalidate", exc_info=True)


def page_body(slug: str) -> dict | None:
    """`{slug, title, html, updated_at}` of a published page, or None (404)."""
    from apps.cms.html import sanitize_html
    from apps.cms.models import Page

    key = PAGE_CACHE_KEY.format(slug=slug)
    cached = _cache_get(key)
    if cached == _MISSING:
        return None
    if cached is not None:
        return cached
    page = Page.objects.filter(slug=slug, is_published=True).first()
    if page is None:
        _cache_set(key, _MISSING, PAGE_CACHE_SECONDS)
        return None
    body = {
        "slug": page.slug,
        "title": page.title,
        # Already sanitised on save; again here in case a row was written around save().
        "html": sanitize_html(page.body_html),
        "updated_at": page.updated_at,
    }
    _cache_set(key, body, PAGE_CACHE_SECONDS)
    return body


def faq_list(app: str) -> list[dict]:
    """Active FAQs of one app, grouped by category (categories by their smallest `sort_order`,
    then name; entries by `sort_order`, then id)."""
    from apps.cms.models import FAQ

    key = FAQ_CACHE_KEY.format(app=app)
    cached = _cache_get(key)
    if cached is not None:
        return cached
    rows = list(
        FAQ.objects.filter(app=app, is_active=True)
        .order_by("sort_order", "id")
        .values("id", "category", "question", "answer", "sort_order")
    )
    first_seen: dict[str, int] = {}
    for row in rows:
        first_seen.setdefault(row["category"], row["sort_order"])
    rows.sort(key=lambda row: (first_seen[row["category"]], row["category"]))
    body = [
        {
            "id": row["id"],
            "category": row["category"],
            "question": row["question"],
            "answer": row["answer"],
        }
        for row in rows
    ]
    _cache_set(key, body, FAQ_CACHE_SECONDS)
    return body


def _drop_content_cache(keys: list[str]) -> None:
    _cache_delete_many(keys)
    transaction.on_commit(lambda: _cache_delete_many(keys))


def invalidate_page(sender, instance, **kwargs) -> None:
    """post_save / post_delete of a Page. A renamed slug leaves its old key to expire, so also
    drop the slugs the apps link to."""
    from apps.cms.models import PAGE_SLUGS

    slugs = {instance.slug, *PAGE_SLUGS}
    _drop_content_cache([PAGE_CACHE_KEY.format(slug=slug) for slug in sorted(slugs)])


def invalidate_faqs(sender, instance=None, **kwargs) -> None:
    """post_save / post_delete of a FAQ: drop both apps (an entry may have moved app)."""
    from apps.accounts.choices import AppName

    _drop_content_cache([FAQ_CACHE_KEY.format(app=app) for app in AppName.values])


# --------------------------------------------------------------------------- launch policy pages


@dataclass(frozen=True)
class LegalChange:
    """One row or field `load_legal_pages` creates or changes (`action`: create/update/same)."""

    target: str
    action: str
    detail: str = ""


def legal_page_urls(base_url: str) -> dict[str, str]:
    """`AppConfig` policy URL fields -> the public `/legal/<slug>/` pages under `base_url`."""
    base = base_url.rstrip("/")
    return {
        "terms_url": f"{base}/legal/terms/",
        "privacy_url": f"{base}/legal/privacy/",
        "refund_url": f"{base}/legal/refund-policy/",
    }


def load_legal_pages(*, base_url: str | None = None, dry_run: bool = False) -> list[LegalChange]:
    """Upsert the launch policy pages (published) from `apps.cms.legal_pages`; with
    `base_url` also point `AppConfig` support contacts, policy URLs and `terms_version` at them.

    Idempotent: a second run reports every row as `same` and writes nothing. Saves go through
    `Model.save()`, so pages are sanitised and the page/config caches are dropped. `dry_run`
    computes the same changes and writes nothing.
    """
    from apps.cms.html import sanitize_html
    from apps.cms.legal_pages import (
        LEGAL_PAGES,
        SUPPORT_EMAIL,
        SUPPORT_PHONE,
        TERMS_VERSION,
        page_html,
    )
    from apps.cms.models import Page

    changes: list[LegalChange] = []
    with transaction.atomic():
        for slug, (title, _) in LEGAL_PAGES.items():
            body = sanitize_html(page_html(slug, base_url))
            page = Page.objects.select_for_update().filter(slug=slug).first()
            if page is None:
                changes.append(LegalChange(f"page {slug}", "create", title))
                if not dry_run:
                    Page.objects.create(slug=slug, title=title, body_html=body, is_published=True)
                continue
            differs = [
                name
                for name, old, new in (
                    ("title", page.title, title),
                    ("body_html", page.body_html, body),
                    ("is_published", page.is_published, True),
                )
                if old != new
            ]
            if not differs:
                changes.append(LegalChange(f"page {slug}", "same"))
                continue
            changes.append(LegalChange(f"page {slug}", "update", ", ".join(differs)))
            if not dry_run:
                page.title, page.body_html, page.is_published = title, body, True
                page.save()

        if base_url is not None:
            config = AppConfig.objects.select_for_update().filter(pk=AppConfig.load().pk).get()
            wanted = {
                "support_phone": SUPPORT_PHONE,
                "support_email": SUPPORT_EMAIL,
                **legal_page_urls(base_url),
                "terms_version": TERMS_VERSION,
            }
            changed = False
            for name, new in wanted.items():
                old = getattr(config, name)
                if old == new:
                    changes.append(LegalChange(f"config {name}", "same", new))
                    continue
                changes.append(LegalChange(f"config {name}", "update", f"{old!r} -> {new!r}"))
                setattr(config, name, new)
                changed = True
            if changed and not dry_run:
                config.save()
    return changes
