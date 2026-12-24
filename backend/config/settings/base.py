"""Settings shared by every environment.

Environment modules (local, test, staging, production) import everything from here and override
what differs. Every value that changes between environments is read from an environment variable;
see ``infra/env/backend.env.example`` for the full list.
"""

import os
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from celery.schedules import crontab

from config.env import (
    env_bool,
    env_dict,
    env_float,
    env_int,
    env_list,
    env_str,
    env_test_database_name,
    load_env_file,
)

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/

# Local development reads backend/.env (gitignored). Real environment variables take precedence.
load_env_file(BASE_DIR / ".env")

# One of: local, test, staging, production. Each environment module sets it.
APP_ENVIRONMENT = "base"

# --------------------------------------------------------------------------- core
# Empty here on purpose: local/test supply a development key, production requires one.
SECRET_KEY = env_str("DJANGO_SECRET_KEY", default="")
DEBUG = False
ALLOWED_HOSTS: list[str] = env_list("DJANGO_ALLOWED_HOSTS", default=[])
CSRF_TRUSTED_ORIGINS: list[str] = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

INSTALLED_APPS = [
    # `daphne` first: it makes `runserver` an ASGI server, so Channels works in local dev.
    "daphne",
    # `unfold` (and its contrib apps) must come before django.contrib.admin.
    "unfold",
    "unfold.contrib.import_export",  # unfold-styled import/export screens (admin)
    "unfold.contrib.simple_history",  # unfold-styled history screens (admin)
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # GeoDjango (Phase 2): PostGIS on the server, GDAL/GEOS on the host and in the Docker image.
    "django.contrib.gis",
    # Third party
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "drf_spectacular",
    "channels",
    "django_celery_beat",
    "storages",
    "import_export",
    "simple_history",
    "axes",
    # Staff TOTP MFA (H2, DL-59; interim until Jivo SSO, D-04): devices + recovery codes.
    "django_otp",
    "django_otp.plugins.otp_totp",
    "django_otp.plugins.otp_static",
    # Project apps
    "apps.core",
    "apps.accounts",
    "apps.cms",
    "apps.notifications",
    "apps.stores",
    "apps.catalog",
    "apps.inventory",
    "apps.promotions",
    "apps.cart",
    "apps.orders",
    "apps.payments",
    "apps.delivery",
    "apps.support",
    "apps.referrals",  # 2026-11-13: refer a friend (personal reward coupons)
    "apps.reports",  # Phase 7: dashboard metrics, reports, exports (05 §1.1, §4)
    "apps.realtime",  # Phase 6: WebSockets (06 §4)
    "apps.maps",  # T-821: server-side routes (Google Routes API / straight-line fallback)
    "apps.loadtest",  # P8 T-812: load-test data commands (no models, no API)
    "apps.analytics",  # 2026-12-24: first-party app usage events (customer funnel)
    "apps.ops_console",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.accounts.middleware.staff_session_policy_middleware",  # 05 §5 staff session limits
    "django_otp.middleware.OTPMiddleware",  # request.user.is_verified() (staff MFA, H2)
    "apps.ops_console.mfa.staff_mfa_middleware",  # privileged staff: MFA on /admin/ and /ops/
    "apps.ops_console.csp.report_only_csp_middleware",  # L7: CSP report-only on the panel
    "apps.core.middleware.staff_timezone_middleware",  # staff panel in IST, storage UTC
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "simple_history.middleware.HistoryRequestMiddleware",
    "apps.core.middleware.client_info_middleware",
    "apps.cms.middleware.app_guard_middleware",  # 426 force update / 503 maintenance
    # Last, per django-axes: locks out repeated failed staff logins.
    "axes.middleware.AxesMiddleware",
]

# Staff MFA (H2, DL-59): TOTP for superusers, Super Admin, Finance, Support, Catalog Manager and
# Store Manager (and Ops when STAFF_MFA_INCLUDE_OPS is set); see DL-70. Store Staff stays out.
# On /admin/ and /ops/. apps/ops_console/mfa.py. Interim until Jivo SSO (D-04).
STAFF_MFA_ENFORCED = env_bool("STAFF_MFA_ENFORCED", default=True)
# Ops / Dispatch is in by default: it has the broadest customer PII and rider KYC access.
STAFF_MFA_INCLUDE_OPS = env_bool("STAFF_MFA_INCLUDE_OPS", default=True)
# A Super Admin's "allow setup" lapses after this many hours if the person has not confirmed.
STAFF_MFA_SETUP_ALLOW_HOURS = env_int("STAFF_MFA_SETUP_ALLOW_HOURS", default=72)
# Owner-approved exceptions: staff sign-in emails never asked for two-step sign-in (DL-89).
STAFF_MFA_EXEMPT_EMAILS = env_list("STAFF_MFA_EXEMPT_EMAILS", default=[])
OTP_TOTP_ISSUER = "Jivo Ops"
# django-otp throttling: after each wrong code the device waits 5 s, then 10, 20, ... seconds.
OTP_TOTP_THROTTLE_FACTOR = 5
OTP_STATIC_THROTTLE_FACTOR = 5
# Orders admin export (05 §2): at most this many rows per file; larger exports are a P7 report.
ORDERS_EXPORT_MAX_ROWS = env_int("ORDERS_EXPORT_MAX_ROWS", default=5000)
# L7: Content-Security-Policy on /admin/ and /ops/, report-only until a week of clean reports.
CSP_REPORT_ONLY = env_bool("CSP_REPORT_ONLY", default=True)
# Django's default "same-origin" sends no Referer to other sites, and OpenStreetMap's tile servers
# answer 403 "Access blocked" without one (store map editor). This sends only our origin cross-site.
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# --------------------------------------------------------------------------- database
# The only database tests may create or drop (the server is shared): POSTGRES_TEST_DB, default
# `test_jivo_quick_commerce`. Any name not starting with that is refused at settings load.
TEST_DATABASE_NAME = env_test_database_name()

# Optional explicit GDAL/GEOS library paths (e.g. Windows hosts, where Django cannot find
# versioned DLLs on its own). Unset: Django searches the default library names.
GDAL_LIBRARY_PATH = env_str("GDAL_LIBRARY_PATH", default=None)
GEOS_LIBRARY_PATH = env_str("GEOS_LIBRARY_PATH", default=None)

# Built from separate variables (never a DATABASE_URL: passwords may contain URL-reserved chars).
# PostGIS since Phase 2 (serviceability, distances). Migrating a test database runs
# `CREATE EXTENSION IF NOT EXISTS postgis` (the DB user is allowed to); never run it by hand.
DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": env_str("POSTGRES_DB"),
        "USER": env_str("POSTGRES_USER"),
        "PASSWORD": env_str("POSTGRES_PASSWORD"),
        "HOST": env_str("POSTGRES_HOST"),
        "PORT": env_str("POSTGRES_PORT", default="5432"),
        # The web process is ASGI: Django recommends no persistent connections there.
        "CONN_MAX_AGE": env_int("POSTGRES_CONN_MAX_AGE", default=0),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            "connect_timeout": env_int("POSTGRES_CONNECT_TIMEOUT", default=5),
            "sslmode": env_str("POSTGRES_SSLMODE", default="prefer"),
            # The DB is remote: detect a dropped connection (network blip, NAT timeout) within
            # about a minute instead of waiting forever for a reply that will never come.
            "keepalives": 1,
            "keepalives_idle": env_int("POSTGRES_KEEPALIVES_IDLE", default=30),
            "keepalives_interval": 10,
            "keepalives_count": 3,
            "tcp_user_timeout": env_int("POSTGRES_TCP_USER_TIMEOUT_MS", default=60_000),
        },
        # pytest may only ever create/drop a `test_jivo_quick_commerce*` database on the shared
        # server. POSTGRES_TEST_DB lets parallel agents/CI jobs use separate test databases.
        "TEST": {"NAME": TEST_DATABASE_NAME},
    }
}

# T-218: connection reuse. Opening a connection to the remote DB costs about 99 ms and
# occasionally times out (> 5 s), so per-request connections are slow and fragile.
# - Web (ASGI): persistent connections (CONN_MAX_AGE) are unsafe under ASGI (Django docs), so the
#   web process uses psycopg's pool: POSTGRES_POOL=true. Connections are opened in the background
#   and health-checked on checkout (CONN_HEALTH_CHECKS); a broken one is replaced, not served.
# - Celery worker / beat (sync, long-lived threads): POSTGRES_CONN_MAX_AGE=60 instead.
# Never both: Django refuses a pool with CONN_MAX_AGE > 0. Size it for the shared server:
# web processes x POSTGRES_POOL_MAX_SIZE + Celery concurrency must stay under its connection
# limit. Off by default; deployed environments turn it on per process (devops, T-218).
POSTGRES_POOL = env_bool("POSTGRES_POOL", default=False)
if POSTGRES_POOL:
    DATABASES["default"]["CONN_MAX_AGE"] = 0
    DATABASES["default"]["OPTIONS"]["pool"] = {
        "min_size": env_int("POSTGRES_POOL_MIN_SIZE", default=2),
        "max_size": env_int("POSTGRES_POOL_MAX_SIZE", default=8),
        # Seconds a request waits for a free connection before failing (then a 500/503).
        "timeout": env_float("POSTGRES_POOL_TIMEOUT", default=10.0),
        "max_idle": env_float("POSTGRES_POOL_MAX_IDLE", default=300.0),
        "max_lifetime": env_float("POSTGRES_POOL_MAX_LIFETIME", default=1800.0),
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --------------------------------------------------------------------------- auth
AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
# Staff use Django session login until Jivo Auth (D-04). User.auth_id is reserved for that.
# 05 §5 (BUG-0006): a staff session ends 8 h after login (absolute, enforced from a login stamp
# by apps.accounts.middleware, whatever SESSION_COOKIE_AGE says), and admin roles also after 2 h
# without a request.
SESSION_COOKIE_AGE = env_int("DJANGO_SESSION_COOKIE_AGE", default=8 * 60 * 60)
STAFF_SESSION_MAX_AGE_SECONDS = env_int("DJANGO_STAFF_SESSION_MAX_AGE_SECONDS", default=8 * 3600)
STAFF_SESSION_IDLE_SECONDS = env_int("DJANGO_STAFF_SESSION_IDLE_SECONDS", default=2 * 60 * 60)
# The panel (admin, Ops Console) shows and takes times in IST for signed-in staff.
STAFF_TIME_ZONE = "Asia/Kolkata"
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",  # must be first
    "django.contrib.auth.backends.ModelBackend",
]

# Staff login throttling (09 §3.1, django-axes): lock a username+IP pair after N failures.
AXES_FAILURE_LIMIT = env_int("AXES_FAILURE_LIMIT", default=5)
AXES_COOLOFF_TIME = timedelta(minutes=env_int("AXES_COOLOFF_MINUTES", default=15))
# AXES_LOCKOUT_PARAMETERS: see the security (P8, T-814) block at the end of this file.
AXES_RESET_ON_SUCCESS = True
AXES_CLIENT_IP_CALLABLE = "apps.core.net.client_ip"
# The admin form posts `username` (axes would default to USERNAME_FIELD, "email"); normalised so
# every spelling of one email shares a failure counter.
AXES_USERNAME_FORM_FIELD = "username"
AXES_USERNAME_CALLABLE = "apps.accounts.authentication.axes_username"

# Trusted reverse proxies in front of Django (nginx / load balancer): client IPs are then read
# from X-Forwarded-For for OTP limits, DRF throttles and axes. 0 locally.
NUM_PROXIES = env_int("NUM_PROXIES", default=0)

# --------------------------------------------------------------------------- i18n / time
LANGUAGE_CODE = "en-us"
# Stored and sent in UTC (02 §5). The apps convert to IST for display.
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# --------------------------------------------------------------------------- static / media
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

# Object storage: MinIO locally, S3 in the cloud (django-storages). Private/public bucket split
# (KYC documents, invoices, product images) is added in Phases 2, 4 and 5.
S3_ENDPOINT_URL = env_str("S3_ENDPOINT_URL", default="") or None
# Public host that private-bucket links are signed for (e.g. https://jqc.jivo.in when
# S3_ENDPOINT_URL is the internal http://minio:9000). Needs the nginx `location /<bucket>/` proxy
# to MinIO with the original Host header. Empty: links are signed for S3_ENDPOINT_URL.
S3_PRESIGN_ENDPOINT_URL = env_str("S3_PRESIGN_ENDPOINT_URL", default="") or None
STORAGES = {
    "default": {
        "BACKEND": "apps.core.storage.PrivateS3Storage",
        "OPTIONS": {
            "bucket_name": env_str("S3_MEDIA_BUCKET", default="jivo-media"),
            "endpoint_url": S3_ENDPOINT_URL,
            "presign_endpoint_url": S3_PRESIGN_ENDPOINT_URL,
            "access_key": env_str("S3_ACCESS_KEY_ID", default="") or None,
            "secret_key": env_str("S3_SECRET_ACCESS_KEY", default="") or None,
            "region_name": env_str("S3_REGION", default="ap-south-1"),
            "addressing_style": "path" if S3_ENDPOINT_URL else "auto",
            "default_acl": None,
            "file_overwrite": False,
            "querystring_auth": True,
        },
    },
    # Public catalog media (product, category, banner images): plain, non-expiring URLs (cached
    # API payloads hold them), long browser/CDN caching (keys are random and never reused).
    # S3_PUBLIC_MEDIA_DOMAIN is the CDN host (or "10.0.2.2:9000/jivo-public" for a phone/emulator
    # against local MinIO, with S3_PUBLIC_MEDIA_PROTOCOL=http:).
    "public": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": env_str("S3_PUBLIC_MEDIA_BUCKET", default="jivo-public"),
            "endpoint_url": S3_ENDPOINT_URL,
            "access_key": env_str("S3_ACCESS_KEY_ID", default="") or None,
            "secret_key": env_str("S3_SECRET_ACCESS_KEY", default="") or None,
            "region_name": env_str("S3_REGION", default="ap-south-1"),
            "addressing_style": "path" if S3_ENDPOINT_URL else "auto",
            "default_acl": None,
            "file_overwrite": False,
            "querystring_auth": False,
            "custom_domain": env_str("S3_PUBLIC_MEDIA_DOMAIN", default="") or None,
            "url_protocol": env_str("S3_PUBLIC_MEDIA_PROTOCOL", default="https:"),
            "object_parameters": {"CacheControl": "public, max-age=31536000, immutable"},
        },
    },
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
# T-817: content-hashed static names (nginx caches /static/ for 7 days), forced in deployed
# settings. DJANGO_STATIC_MANIFEST=true selects it under any settings module: the image build
# runs `collectstatic` with local settings and must write the hashed files and staticfiles.json.
STATIC_MANIFEST_STORAGE = {"BACKEND": "apps.core.staticfiles.VersionedStaticFilesStorage"}
if env_bool("DJANGO_STATIC_MANIFEST", default=False):
    STORAGES["staticfiles"] = STATIC_MANIFEST_STORAGE

# --------------------------------------------------------------------------- redis
# Port 6380 is this project's Redis (infra/docker-compose.yml). Separate DB numbers per use.
REDIS_URL = env_str("REDIS_URL", default="redis://127.0.0.1:6380/0")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
        "KEY_PREFIX": "jqc",
        "TIMEOUT": 300,
        "OPTIONS": {"socket_connect_timeout": 2, "socket_timeout": 2},
    }
}

# --------------------------------------------------------------------------- channels
CHANNELS_REDIS_URL = env_str("CHANNELS_REDIS_URL", default="redis://127.0.0.1:6380/2")
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [CHANNELS_REDIS_URL], "prefix": "jqc-asgi"},
    }
}

# --------------------------------------------------------------------------- celery
CELERY_BROKER_URL = env_str("CELERY_BROKER_URL", default="redis://127.0.0.1:6380/1")
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BROKER_TRANSPORT_OPTIONS = {"visibility_timeout": 60 * 60}
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_ACKS_LATE = True  # tasks are idempotent, so redelivery after a crash is safe
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_TIME_LIMIT = 5 * 60
CELERY_TASK_SOFT_TIME_LIMIT = 4 * 60
CELERY_TIMEZONE = "UTC"
# T-817: two queues. `celery` (the default) carries everything a customer, rider or store is
# waiting on: dispatch and offers, order events, push/SMS/OTP sends, realtime publishes, payment
# and refund work, auto-accept, expiry sweeps. `slow` carries bulk and long jobs, so a big report
# export or a nightly purge never delays an offer or an OTP: report exports and mails, invoice
# PDFs (WeasyPrint) and the retention/purge sweeps. Deployed: one worker `-Q celery`, a second
# worker `-Q slow`; one local worker consumes both (`-Q celery,slow`). Beat sends by task name,
# so periodic jobs follow these routes too. Unlisted tasks go to `celery`.
CELERY_TASK_DEFAULT_QUEUE = "celery"
CELERY_SLOW_QUEUE = "slow"
CELERY_SLOW_TASKS = (
    # Reports (P7): CSV/XLSX exports, the daily mail, old export files.
    "reports.generate_export",
    "reports.daily_reports_email",
    "reports.daily_report_mail",
    "reports.purge_old_exports",
    # Invoice PDF (WeasyPrint render + upload). The invoice link renders on demand if needed.
    "orders.generate_invoice",
    # Retention and housekeeping sweeps (nightly / hourly batches).
    "accounts.anonymise_deleted_accounts",
    "accounts.purge_old_otp_requests",
    "accounts.flush_expired_tokens",
    "accounts.clear_expired_sessions",
    "delivery.purge_offboarded_kyc",
    "notifications.purge_old_notifications",
    "realtime.purge_old_locations",
    "payments.scrub_payment_payloads",
    "support.purge_unclaimed_attachments",
    # Hourly safety net for a lost order.delivered event (`reward_referral` stays urgent).
    "referrals.reward_pending_referrals",
    # 2026-12-24: app usage events past APP_EVENT_RETENTION_DAYS.
    "analytics.purge_old_events",
)
CELERY_TASK_ROUTES = {name: {"queue": CELERY_SLOW_QUEUE} for name in CELERY_SLOW_TASKS}
# Per-task time limits (code audit 2026-12-10); every other task keeps the globals above
# (5 min hard / 4 min soft). (hard, soft) seconds. A per-task limit wins over the worker's
# --time-limit flags, so the slow ones stay below the 1 h broker visibility timeout.
# - Push / SMS / OTP sends: one provider call (10 s HTTP timeouts) plus DB work. A hung send
#   is killed quickly instead of holding one of the urgent worker's slots for 5 minutes.
# - Report exports and mails: as the slow worker's own limits (big exports). Invoice PDF:
#   one WeasyPrint render and upload.
CELERY_TASK_TIME_LIMITS = {
    "notifications.send_push": (90, 60),
    "notifications.send_sms": (60, 45),
    "accounts.send_otp_sms": (60, 45),
    "accounts.send_otp_email": (60, 45),
    "reports.generate_export": (30 * 60, 25 * 60),
    "reports.daily_reports_email": (30 * 60, 25 * 60),
    "reports.daily_report_mail": (30 * 60, 25 * 60),
    "orders.generate_invoice": (10 * 60, 9 * 60),
}
CELERY_TASK_ANNOTATIONS = {
    name: {"time_limit": hard, "soft_time_limit": soft}
    for name, (hard, soft) in CELERY_TASK_TIME_LIMITS.items()
}
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"
# Synced into django-celery-beat's tables when beat starts. Times are UTC (21:30 = 03:00 IST).
CELERY_BEAT_SCHEDULE = {
    "anonymise-deleted-accounts": {
        "task": "accounts.anonymise_deleted_accounts",
        "schedule": crontab(hour=21, minute=30),
    },
    "purge-old-otp-requests": {
        "task": "accounts.purge_old_otp_requests",
        "schedule": crontab(hour=21, minute=45),
    },
    # Phase 3 (06 §5): fail online orders whose payment window ended (after asking the gateway).
    "expire-unpaid-orders": {"task": "orders.expire_unpaid_orders", "schedule": 60.0},
    # Phase 4 (06 §5): settle refunds still pending; accept orders of auto-accept stores and
    # alert on acceptance SLA breaches missed by their countdown tasks.
    "sync-refund-status": {"task": "payments.sync_refund_status", "schedule": 30 * 60.0},
    "auto-accept-orders": {"task": "orders.auto_accept_orders", "schedule": 60.0},
    # Phase 5 (06 §5): auto-offline riders with no location for RIDER_AUTO_OFFLINE_MINUTES.
    "rider-heartbeat-check": {"task": "delivery.rider_heartbeat_check", "schedule": 120.0},
    # Phase 5 slice 5.3 (08 §5): offer expiry, dispatch retries, resume after UNASSIGNED.
    "dispatch-sweep": {"task": "delivery.dispatch_sweep", "schedule": 15.0},
    # Phase 5 (D-14 default): KYC documents deleted 1 year after offboarding/erasure. 04:15 IST.
    "purge-offboarded-kyc": {
        "task": "delivery.purge_offboarded_kyc",
        "schedule": crontab(hour=22, minute=45),
    },
    # Phase 6 (06 §5): retention purges (03:20 and 03:25 IST).
    "purge-old-rider-locations": {
        "task": "realtime.purge_old_locations",
        "schedule": crontab(hour=21, minute=55),
    },
    "sweep-stuck-notification-sends": {
        "task": "notifications.sweep_stuck_sends",
        "schedule": 15 * 60.0,
    },
    "reward-pending-referrals": {  # safety sweep for a lost order.delivered event
        "task": "referrals.reward_pending_referrals",
        "schedule": crontab(minute=25),
    },
    "purge-old-notifications": {
        "task": "notifications.purge_old_notifications",
        "schedule": crontab(hour=21, minute=50),
    },
}

# --------------------------------------------------------------------------- email
EMAIL_BACKEND = env_str("EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env_str("EMAIL_HOST", default="localhost")
EMAIL_PORT = env_int("EMAIL_PORT", default=1025)
EMAIL_HOST_USER = env_str("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env_str("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", default=False)
DEFAULT_FROM_EMAIL = env_str(
    "DEFAULT_FROM_EMAIL", default="Jivo Quick Commerce <noreply@localhost>"
)

# --------------------------------------------------------------------------- DRF
REST_FRAMEWORK = {
    # The app API is token-only (JWT). Staff use Django session views (admin, Ops Console) and
    # the schema/docs views, which also accept sessions (SERVE_AUTHENTICATION below).
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.authentication.JWTAuthentication",
    ],
    "NUM_PROXIES": NUM_PROXIES or None,
    # Secure by default: public endpoints opt in with AllowAny.
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.core.exceptions.exception_handler",
    "COERCE_DECIMAL_TO_STRING": True,
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

# 02 §5: access 15 min, refresh 30 days, rotating; old refresh tokens blacklisted.
# Signs with SECRET_KEY unless JWT_SIGNING_KEY is set (production sets it explicitly).
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "ALGORITHM": "HS256",
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    # Refresh is refused for blocked or deleted accounts.
    "USER_AUTHENTICATION_RULE": "apps.accounts.authentication.user_can_authenticate",
}

# --------------------------------------------------------------------------- OTP (09 §3.1)
OTP_TTL_SECONDS = 5 * 60
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_AFTER_SECONDS = 30
# Per phone / email: one send per cooldown (the app's resend timer; 0 = off), then 3 per
# 10 minutes, 5 per hour and 10 per day. Per IP: 30 per hour and 200 per day. Over a limit:
# 429 OTP_RATE_LIMITED with retry_after_seconds (apps.accounts.services.otp, fail closed).
OTP_SEND_COOLDOWN_SECONDS = env_int("OTP_SEND_COOLDOWN_SECONDS", default=OTP_RESEND_AFTER_SECONDS)
OTP_SEND_LIMIT_PER_10_MIN = env_int("OTP_SEND_LIMIT_PER_10_MIN", default=3)
OTP_SEND_LIMIT_PER_HOUR = env_int("OTP_SEND_LIMIT_PER_HOUR", default=5)
OTP_SEND_LIMIT_PER_DAY = env_int("OTP_SEND_LIMIT_PER_DAY", default=10)
OTP_SEND_LIMIT_PER_IP_PER_HOUR = env_int("OTP_SEND_LIMIT_PER_IP_PER_HOUR", default=30)
OTP_SEND_LIMIT_PER_IP_PER_DAY = env_int("OTP_SEND_LIMIT_PER_IP_PER_DAY", default=200)
OTP_VERIFY_LIMIT_PER_IP_PER_HOUR = env_int("OTP_VERIFY_LIMIT_PER_IP_PER_HOUR", default=60)
# Wrong codes per phone / email per hour, across codes (each code also allows only 5 attempts).
OTP_VERIFY_WRONG_LIMIT_PER_HOUR = env_int("OTP_VERIFY_WRONG_LIMIT_PER_HOUR", default=10)
OTP_RETENTION_DAYS = 30  # 07 §4
# D-15: phone -> fixed 6-digit code, no SMS and no send limits. Never in production.
# Env format: "+919000000001:123456,+919000000002:123456". local.py has defaults.
OTP_TEST_NUMBERS: dict[str, str] = env_dict("OTP_TEST_NUMBERS", default={})
# Email OTP login (2026-11-28): same code length, expiry, attempt and send limits as phone OTP.
# Fixed-OTP test emails, "email:code,email:code" (lowercase), no email sent and no send limits.
# Never in production (like OTP_TEST_NUMBERS). local.py and test.py have defaults.
OTP_TEST_EMAILS: dict[str, str] = env_dict("OTP_TEST_EMAILS", default={})
OTP_EMAIL_SUBJECT = env_str("OTP_EMAIL_SUBJECT", default="Your Jivo verification code")
# Store-reviewer logins (Play / App Store review, D-15): phone -> fixed 6-digit code, no SMS;
# rate limits still apply. Allowed in production. Empty = off. Same "phone:code,..." format;
# codes must not be trivial (system check accounts.E011). See accounts/services/review_login.py.
STORE_REVIEW_LOGINS: dict[str, str] = env_dict("STORE_REVIEW_LOGINS", default={})

# --------------------------------------------------------------------------- SMS (D-02)
# Local default: the console backend (logs the OTP). Deployed environments default to
# UnconfiguredSmsBackend and refuse console/locmem (deployed.py, accounts.E003; BUG-0005).
SMS_BACKEND = env_str("SMS_BACKEND", default="apps.notifications.sms.ConsoleSmsBackend")
SMS_CONSOLE_BACKEND_ALLOWED = False  # staging only, see deployed.py
SMS_SENDER_ID = env_str("SMS_SENDER_ID", default="")
SMS_OTP_DLT_TEMPLATE_ID = env_str("SMS_OTP_DLT_TEMPLATE_ID", default="")
# Twilio (SMS_BACKEND=apps.notifications.sms.TwilioSmsBackend). Credentials only from env. Sends
# from the Messaging Service when set, else from the number (system check accounts.E004).
TWILIO_ACCOUNT_SID = env_str("TWILIO_ACCOUNT_SID", default="")
TWILIO_AUTH_TOKEN = env_str("TWILIO_AUTH_TOKEN", default="")
TWILIO_FROM_NUMBER = env_str("TWILIO_FROM_NUMBER", default="")
TWILIO_MESSAGING_SERVICE_SID = env_str("TWILIO_MESSAGING_SERVICE_SID", default="")
# MSG91 Flow API (T-815; SMS_BACKEND=apps.notifications.sms.Msg91SmsBackend). The auth key only
# from env. MSG91_FLOW_IDS maps each DLT template id we send (SMS_OTP_DLT_TEMPLATE_ID and the
# SMS_DLT_TEMPLATE_IDS values) to the MSG91 flow ("template_id") bound to it: "dlt_id:flow_id,..".
# The sender is SMS_SENDER_ID (sent only when set, for flows whose sender is "FromAPI").
# System check accounts.E007 requires the key and the OTP flow; W001 lists unmapped events.
MSG91_AUTH_KEY = env_str("MSG91_AUTH_KEY", default="")
MSG91_FLOW_IDS: dict[str, str] = env_dict("MSG91_FLOW_IDS", default={})
# The MSG91 SendOTP template id. When set, the OTP SMS goes through the SendOTP API (with our own
# code) instead of a flow, and the OTP needs no MSG91_FLOW_IDS entry.
MSG91_OTP_TEMPLATE_ID = env_str("MSG91_OTP_TEMPLATE_ID", default="")
# Must match the DLT-registered template text exactly. {app_hash} is the Android SMS Retriever
# hash of the app that asked (blank if unset).
SMS_OTP_TEMPLATE = env_str(
    "SMS_OTP_TEMPLATE",
    default="<#> {otp} is your Jivo verification code. It expires in 5 minutes. "
    "Do not share it with anyone. {app_hash}",
)
SMS_RETRIEVER_APP_HASHES = {
    "customer": env_str("SMS_APP_HASH_CUSTOMER", default=""),
    "rider": env_str("SMS_APP_HASH_RIDER", default=""),
}

# --------------------------------------------------------------------------- account deletion
ACCOUNT_DELETION_GRACE_DAYS = env_int("ACCOUNT_DELETION_GRACE_DAYS", default=30)  # 07 §4

# --------------------------------------------------------------------------- notifications (P6)
# Push (08 §9) behind apps.notifications.push. Every environment uses the same FCM backend (D-19,
# FCM HTTP v1); only the key file differs. FCM_CREDENTIALS_FILE is the PATH of the Firebase
# service-account JSON key (never the JSON itself; a read-only mounted secret file on servers,
# 09 §3). FCM_PROJECT_ID defaults to the key's project_id. With a key file the default backend is
# FcmPushBackend; without one DisabledPushBackend (notifications are recorded, push is SKIPPED).
# local.py logs pushes instead when no key is set. Check notifications.E002 validates the file.
FCM_CREDENTIALS_FILE = os.path.expandvars(
    os.path.expanduser(env_str("FCM_CREDENTIALS_FILE", default=""))
)
FCM_PROJECT_ID = env_str("FCM_PROJECT_ID", default="")
PUSH_BACKEND = env_str("PUSH_BACKEND", default="") or (  # empty = choose by the key file
    "apps.notifications.push.FcmPushBackend"
    if FCM_CREDENTIALS_FILE
    else "apps.notifications.push.DisabledPushBackend"
)
# TRAI DLT template id per notification event with SMS ("order.placed:1007...,order.cancelled:
# 1007..."). An event without one sends no SMS (logged). OTP keeps SMS_OTP_DLT_TEMPLATE_ID.
SMS_DLT_TEMPLATE_IDS: dict[str, str] = env_dict("SMS_DLT_TEMPLATE_IDS", default={})
NOTIFICATION_RETENTION_DAYS = env_int("NOTIFICATION_RETENTION_DAYS", default=90)
# A push/SMS still SENDING after this long is marked FAILED and its text blanked (sweeper).
NOTIFICATION_STUCK_SEND_MINUTES = env_int("NOTIFICATION_STUCK_SEND_MINUTES", default=15)
RIDER_LOCATION_RETENTION_DAYS = env_int("RIDER_LOCATION_RETENTION_DAYS", default=30)  # 07 §2.8

# --------------------------------------------------------------------------- WebSockets (P6)
# /ws/v1/ sockets close with 4408 when no auth message arrives in time (06 §4).
WS_AUTH_TIMEOUT_SECONDS = env_float("WS_AUTH_TIMEOUT_SECONDS", default=10.0)
# /ws/ops/live/ re-checks the staff session, role and stores this often (revoked access ends).
WS_OPS_RECHECK_SECONDS = env_float("WS_OPS_RECHECK_SECONDS", default=300.0)
# Abuse limits (P8 OWASP review L5): sockets per user (4429), each slot a lease renewed on
# auth/ping/re-check; malformed or unknown messages before 4400; inbound message size (1009).
# The ASGI server must also cap frames (uvicorn --ws-max-size, daphne --websocket_max_size).
WS_MAX_SOCKETS_PER_USER = env_int("WS_MAX_SOCKETS_PER_USER", default=5)
WS_SOCKET_LEASE_SECONDS = env_int("WS_SOCKET_LEASE_SECONDS", default=1200)
WS_MAX_BAD_MESSAGES = env_int("WS_MAX_BAD_MESSAGES", default=10)
WS_MAX_MESSAGE_BYTES = env_int("WS_MAX_MESSAGE_BYTES", default=4096)
# /ws/v1/rider/ re-checks that the rider is still ACTIVE this often (a suspension ends offers).
WS_RIDER_RECHECK_SECONDS = env_float("WS_RIDER_RECHECK_SECONDS", default=60.0)
# `order.eta` while out for delivery is recomputed from rider pings at most this often per order.
WS_ETA_MIN_INTERVAL_SECONDS = env_int("WS_ETA_MIN_INTERVAL_SECONDS", default=30)

# --------------------------------------------------------------------------- OpenAPI
# /api/schema/ and /api/docs/ are public only where API_DOCS_PUBLIC is true (local); staff-only
# elsewhere (02 §5). The committed contract is backend/openapi/schema.yaml.
API_DOCS_PUBLIC = env_bool("API_DOCS_PUBLIC", default=False)
SPECTACULAR_SETTINGS = {
    "TITLE": "Jivo Quick Commerce API",
    "DESCRIPTION": (
        "REST API for the Jivo customer and rider apps.\n\n"
        "Conventions (docs/02-system-architecture.md §5): JSON with snake_case keys; money as "
        "2-decimal strings; times in UTC ISO 8601; pagination with `page`/`page_size` "
        "(default 20, max 100). Apps send `X-App-Name`, `X-App-Version` and `X-Platform` on "
        "every request. The access token's `app` claim decides which app a session belongs to: "
        "`X-App-Name` must agree with it, `/rider/` endpoints need a rider-app token and the "
        "cart, order and payment endpoints a customer-app token, else 403 `PERMISSION_DENIED` "
        "(`details.reason` `APP_HEADER_MISMATCH` or `WRONG_APP_TOKEN`). Errors use the envelope "
        '`{"error": {"code", "message", "details"}}` (see the `ErrorEnvelope` schema). '
        "Any request whose body is larger than 2.5 MB gets 413 `PAYLOAD_TOO_LARGE`."
    ),
    "VERSION": "0.1.0",
    # Phase 6: the WebSocket messages (06 §4) as `Ws...` components (apps.realtime.contract).
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.hooks.postprocess_schema_enums",
        "apps.realtime.schema.add_websocket_components",
        # T-219: the 403 of the token `app` claim check on every JWT operation.
        "apps.accounts.schema.add_app_token_responses",
    ],
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": ["apps.core.permissions.ApiDocsPermission"],
    # JWT first so anonymous requests get 401 (with WWW-Authenticate), not 403.
    "SERVE_AUTHENTICATION": [
        "apps.accounts.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    # Separate request/response components: better generated clients (read-only fields etc.).
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": r"/api/v[0-9]+",
    # A nullable choice field is published as a nullable `$ref` to its enum, not as
    # `oneOf: [XEnum, NullEnum]`, which the Dart (dart-dio) generator cannot compile (Phase 3).
    "ENUM_ADD_EXPLICIT_BLANK_NULL_CHOICE": False,
    "ENUM_NAME_OVERRIDES": {
        "ErrorCodeEnum": "apps.core.errors.ErrorCode",
        "HealthStatusEnum": "apps.core.serializers.HealthStatus",
        "HealthCheckStatusEnum": "apps.core.serializers.HealthCheckStatus",
        "AppEnum": "apps.accounts.choices.AppName",
        "PlatformEnum": "apps.accounts.choices.Platform",
        "OtpPurposeEnum": "apps.accounts.choices.RequestableOtpPurpose",
        "LoginMethodEnum": "apps.accounts.choices.LoginMethod",
        "RiderStatusEnum": "apps.accounts.choices.RiderStatus",
        "AddressLabelEnum": "apps.accounts.choices.AddressLabel",
        "ProductSortEnum": "apps.catalog.choices.ProductSort",
        "StockStatusEnum": "apps.catalog.choices.StockStatus",
        "BannerLinkTypeEnum": "apps.catalog.choices.BannerLinkType",
        "SearchSuggestionTypeEnum": "apps.catalog.choices.SuggestionType",
        # Phase 3: cart, coupons, orders, payments
        "DeliveryInstructionChipEnum": "apps.cart.choices.DeliveryInstructionChip",
        "CartLineIssueCodeEnum": "apps.cart.choices.CartLineIssueCode",
        "CheckoutBlockerCodeEnum": "apps.cart.choices.CheckoutBlockerCode",
        "PaymentUnavailableReasonEnum": "apps.cart.choices.PaymentUnavailableReason",
        "CouponDiscountTypeEnum": "apps.promotions.choices.DiscountType",
        "CouponIneligibleReasonEnum": "apps.promotions.choices.CouponIneligibleReason",
        "OrderStatusEnum": "apps.orders.choices.OrderStatus",
        "PaymentMethodEnum": "apps.orders.choices.PaymentMethod",
        "PaymentStatusEnum": "apps.orders.choices.AppPaymentStatus",
        "OrderListStatusEnum": "apps.orders.choices.OrderListStatus",
        "CancelReasonEnum": "apps.orders.choices.CancelReason",
        "WebhookResultEnum": "apps.payments.choices.WebhookResult",
        # Phase 4: order processing
        "OrderCancelReasonEnum": "apps.orders.choices.OrderCancelReason",
        "CancelledByEnum": "apps.orders.choices.ActorType",
        "OrderRefundReasonEnum": "apps.orders.choices.OrderRefundReason",
        "OrderRefundStatusEnum": "apps.orders.choices.OrderRefundStatus",
        "ReorderIssueReasonEnum": "apps.orders.choices.ReorderIssueReason",
        # Phase 5: riders and delivery
        "VehicleTypeEnum": "apps.delivery.choices.VehicleType",
        "RiderDocumentTypeEnum": "apps.delivery.choices.DocumentType",
        "RiderDocumentStatusEnum": "apps.delivery.choices.DocumentStatus",
        "ShiftEndReasonEnum": "apps.delivery.choices.ShiftEndReason",
        "ShiftEndedByEnum": "apps.delivery.choices.ShiftEndedBy",
        "DeliveryTaskStatusEnum": "apps.delivery.choices.DeliveryTaskStatus",
        "TrackingStepEnum": "apps.delivery.choices.TrackingStep",
        "TrackingOutcomeEnum": "apps.delivery.choices.TrackingOutcome",
        "RouteLegEnum": "apps.delivery.choices.RouteLeg",
        "RouteProviderEnum": "apps.delivery.choices.RouteProvider",
        "LiveRiderStateEnum": "apps.delivery.choices.LiveRiderState",
        "OfferRejectReasonEnum": "apps.delivery.choices.OfferRejectReason",
        "DeliveryFailReasonEnum": "apps.delivery.choices.DeliveryFailReason",
        "RiderPaymentTypeEnum": "apps.delivery.choices.PaymentType",
        "CodModeEnum": "apps.delivery.choices.CodMode",
        "CodQrStatusEnum": "apps.delivery.choices.CodQrStatus",
        "CashEntryTypeEnum": "apps.delivery.choices.CashEntryType",
        "EarningTypeEnum": "apps.delivery.choices.EarningType",
        "PayoutStatusEnum": "apps.delivery.choices.PayoutStatus",
        # 2026-11-13: referral program
        "ReferralStatusEnum": "apps.referrals.choices.ReferralStatus",
        # 2026-11-25: free cartons and rewards (ADR 0002)
        "CouponSourceEnum": "apps.promotions.choices.CouponSource",
        "FreeSourceEnum": "apps.orders.choices.FreeSource",
        "RewardStatusEnum": "apps.promotions.choices.RewardStatus",
        "RewardHistoryKindEnum": "apps.promotions.choices.RewardHistoryKind",
    },
    "TAGS": [
        {"name": "health", "description": "Liveness and readiness probes. No authentication."},
        {"name": "auth", "description": "Phone OTP sign-in, token refresh, logout (06 §2.1)."},
        {"name": "account", "description": "Profile, push devices, account deletion (06 §2.1)."},
        {"name": "addresses", "description": "Saved delivery addresses (06 §2.2)."},
        {"name": "config", "description": "App configuration: versions, maintenance, contacts."},
        {
            "name": "serviceability",
            "description": "Which store serves a location, and notify-me (06 §2.3).",
        },
        {
            "name": "catalog",
            "description": (
                "Home, categories, products, search and collections for one store: every "
                "operation takes the `X-Store-Id` header (06 §2.4)."
            ),
        },
        {
            "name": "cart",
            "description": (
                "The server cart, its bill and coupons, priced at the store in `X-Store-Id` "
                "(06 §2.5). The app renders the bill; it never computes money."
            ),
        },
        {
            "name": "orders",
            "description": "Place orders, list them, retry a payment, cancel (06 §2.6, 08).",
        },
        {
            "name": "payments",
            "description": "Online payment confirmation and the gateway webhook (06 §2.6, 08 §4).",
        },
        {
            "name": "rider",
            "description": (
                "The rider app (06 §3, 04): registration and KYC, shifts and location, offers, "
                "the delivery task, cash, earnings, history and payouts. Every operation except "
                "`rider_stores_list` and `rider_register` needs a rider profile (else 403 "
                "`PERMISSION_DENIED` with `details.rider_status`)."
            ),
        },
        {
            "name": "notifications",
            "description": (
                "The in-app inbox (06 §2.7). Live updates use WebSockets (06 §4): their messages "
                "are the `Ws...` schemas."
            ),
        },
    ],
    "SWAGGER_UI_SETTINGS": {"persistAuthorization": True, "displayOperationId": True},
}

# --------------------------------------------------------------------------- stores & catalog (P2)
# Store opening hours (StoreTiming) are wall-clock times in this zone; the API sends UTC.
STORE_TIME_ZONE = "Asia/Kolkata"
# "Only N left" (LOW_STOCK) when 1 <= available <= this (DL-26, PM default 3).
CATALOG_LOW_STOCK_UNITS = env_int("CATALOG_LOW_STOCK_UNITS", default=3)
CATALOG_IMAGE_MAX_BYTES = 5 * 1024 * 1024  # 09 §3.6
# Per-store Redis cache of home/catalog responses; also bounds banner start/end lag.
CATALOG_CACHE_SECONDS = env_int("CATALOG_CACHE_SECONDS", default=300)
# ETA (08 §8): prep + rider wait + distance x road factor / speed + buffer.
ETA_AVG_SPEED_KMPH = env_float("ETA_AVG_SPEED_KMPH", default=20.0)
ETA_ROAD_FACTOR = env_float("ETA_ROAD_FACTOR", default=1.3)
ETA_BUFFER_MINUTES = env_int("ETA_BUFFER_MINUTES", default=2)
# Typical wait for a rider at the store, used by the serviceability ETA (PM default 3 min).
ETA_RIDER_WAIT_MINUTES = env_int("ETA_RIDER_WAIT_MINUTES", default=3)

# Maps on the server (T-821, apps.maps): road routes for live tracking and the rider's navigation.
# MAPS_PROVIDER: "auto" (Google when GOOGLE_MAPS_SERVER_KEY is set, else the straight-line
# fallback), "google" or "haversine" (straight line x ETA_ROAD_FACTOR at ETA_AVG_SPEED_KMPH, no
# network). Any Google error falls back to the straight line for MAPS_PROVIDER_COOLDOWN_SECONDS.
MAPS_PROVIDER = env_str("MAPS_PROVIDER", default="auto")
# Server key (Routes API + Geocoding API), restricted to the server's IPs. Never the app keys.
GOOGLE_MAPS_SERVER_KEY = env_str("GOOGLE_MAPS_SERVER_KEY", default="")
MAPS_HTTP_TIMEOUT_SECONDS = env_float("MAPS_HTTP_TIMEOUT_SECONDS", default=3.0)
# Routes API travelMode: TWO_WHEELER (supported in India) or DRIVE.
MAPS_TRAVEL_MODE = env_str("MAPS_TRAVEL_MODE", default="TWO_WHEELER")
MAPS_PROVIDER_COOLDOWN_SECONDS = env_int("MAPS_PROVIDER_COOLDOWN_SECONDS", default=60)
# A rider's route is recomputed (one Routes API call) only when the rider moved more than
# MAPS_ROUTE_RECOMPUTE_DISTANCE_M from where it was computed, or it is older than
# MAPS_ROUTE_MAX_AGE_SECONDS; never more often than MAPS_ROUTE_MIN_INTERVAL_SECONDS. In between,
# the cached route is scaled to the rider's straight-line progress.
MAPS_ROUTE_RECOMPUTE_DISTANCE_M = env_int("MAPS_ROUTE_RECOMPUTE_DISTANCE_M", default=150)
MAPS_ROUTE_MAX_AGE_SECONDS = env_int("MAPS_ROUTE_MAX_AGE_SECONDS", default=120)
MAPS_ROUTE_MIN_INTERVAL_SECONDS = env_int("MAPS_ROUTE_MIN_INTERVAL_SECONDS", default=20)
# Fixed legs (store -> drop) are cached this long.
MAPS_ROUTE_CACHE_SECONDS = env_int("MAPS_ROUTE_CACHE_SECONDS", default=3600)
# Live tracking (T-821): a rider position older than this is "stale" (marker greyed out).
TRACKING_STALE_SECONDS = env_int("TRACKING_STALE_SECONDS", default=60)
# The "Arriving" step: the rider is on the way and within this distance of the drop.
TRACKING_ARRIVING_RADIUS_M = env_int("TRACKING_ARRIVING_RADIUS_M", default=500)
# Ops "delayed": the live ETA is later than the promised `eta_at` by more than this.
TRACKING_DELAY_GRACE_MINUTES = env_int("TRACKING_DELAY_GRACE_MINUTES", default=2)
# Notify-me leads per user (or IP when anonymous). Fails open when Redis is down.
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {
    "notify_me": env_str("NOTIFY_ME_RATE", default="10/hour"),
    # Phase 3 (code review of R1): per user, fail open (apps.core.throttling). Generous: a
    # customer places a few orders a day; these only stop scripted abuse.
    "orders_create": env_str("ORDERS_CREATE_RATE", default="30/hour"),
    "payments": env_str("PAYMENTS_RATE", default="60/hour"),
}

# --------------------------------------------------------------------------- cart & payments (P3)
# Largest rider tip the cart accepts (PM default, pending confirmation; 03 §2.8 offers 10/20/30
# or a custom amount).
CART_MAX_TIP = Decimal(env_str("CART_MAX_TIP", default="500.00"))
# Payment gateway (D-01, DL-21): Razorpay by default, behind apps.payments.gateways. local.py and
# test.py default to FakeRazorpayGateway; staging and production refuse it (payments.E001).
PAYMENT_GATEWAY = env_str("PAYMENT_GATEWAY", default="apps.payments.gateways.RazorpayGateway")
# DL-85 "cash on delivery only" switch: false refuses online checkout, payment retry, verify and
# the COD UPI QR (503 SERVICE_UNAVAILABLE, reason ONLINE_PAYMENTS_DISABLED), shows ONLINE as
# unavailable in the cart and skips payments.E003, so production can run before Razorpay live
# keys exist. Default true everywhere (nothing changes unless set). apps.payments.switch.
ONLINE_PAYMENTS_ENABLED = env_bool("ONLINE_PAYMENTS_ENABLED", default=True)
# Razorpay keys (test keys on staging, live keys in production). Environment only, never
# committed. Empty here: the Razorpay gateway fails loudly when used without them.
RAZORPAY_KEY_ID = env_str("RAZORPAY_KEY_ID", default="")
RAZORPAY_KEY_SECRET = env_str("RAZORPAY_KEY_SECRET", default="")
RAZORPAY_WEBHOOK_SECRET = env_str("RAZORPAY_WEBHOOK_SECRET", default="")
# Seconds to wait for a Razorpay API call (create order, list payments, refund).
RAZORPAY_TIMEOUT_SECONDS = env_float("RAZORPAY_TIMEOUT_SECONDS", default=10.0)
# A `refund.*` webhook whose refund is not recorded yet answers 503 (so Razorpay retries) only
# while a PENDING refund of that payment without a gateway id is younger than this, counted from
# its latest scheduled attempt (`Refund.next_attempt_at`, else its creation). Default 2 h: a
# little over one `payments.process_refund` run's longest life, 5490 s of backoff (30 s doubling
# to the 1800 s cap, 8 retries) + 9 attempts x 2 calls x RAZORPAY_TIMEOUT_SECONDS (180 s) = ~95
# min. Older ones (a Dashboard refund, a task that gave up) are logged and the event is ignored.
REFUND_WEBHOOK_RETRY_WINDOW_SECONDS = env_int("REFUND_WEBHOOK_RETRY_WINDOW_SECONDS", default=7200)
# Refund auto-retry (Razorpay test findings 2026-11-21): Razorpay sometimes refuses a valid refund
# with HTTP 400 ("invalid request sent") and accepts it later. Such a 4xx keeps the refund PENDING
# and `process_refund` runs again after each of these delays in turn (seconds, comma-separated;
# default 2, 5, 15, 30 and 60 min = 6 attempts over ~1 h 52 min). Refused after the last one: the
# refund is FAILED and ops are alerted. Empty = fail on the first refusal. Unambiguous refusals
# (amount too large or too small, already refunded) never wait (`PaymentGatewayRejected.permanent`).
REFUND_REFUSAL_RETRY_DELAYS_SECONDS = [
    int(value)
    for value in env_list(
        "REFUND_REFUSAL_RETRY_DELAYS_SECONDS", default=["120", "300", "900", "1800", "3000"]
    )
]

# --------------------------------------------------------------------------- import / export
# The admin's import is two requests (preview, then confirm), possibly served by different web
# processes or containers: keep the uploaded file in Redis, not in a process-local temp folder.
# Entries expire after a day (CacheStorage.CACHE_LIFETIME).
IMPORT_EXPORT_TMP_STORAGE_CLASS = "import_export.tmp_storages.CacheStorage"
# CSV and Excel only (05 §2), with formula-injection escaping on export: cells starting with
# = + - @ are written as text, never as formulas (apps.core.export_formats).
# (import-export instantiates these classes directly, so they are imported here.)
from apps.core.export_formats import FORMATS as IMPORT_EXPORT_FORMATS  # noqa: E402, F401

IMPORT_EXPORT_ESCAPE_FORMULAE_ON_EXPORT = True

# --------------------------------------------------------------------------- payments (P3-TC-63)
# Local development only (P3-TC-63): the fake gateway answers every call as if Razorpay were
# down (GatewayUnavailable). Ignored by the real gateway; refused in staging/production
# (payments.E004).
FAKE_GATEWAY_DOWN = env_bool("FAKE_GATEWAY_DOWN", default=False)

# --------------------------------------------------------------------------- order processing (P4)
# 08 §7: the last state in which the customer may cancel in the app (PLACED or ACCEPTED).
CUSTOMER_CANCEL_UNTIL = env_str("CUSTOMER_CANCEL_UNTIL", default="ACCEPTED")
# 08 §9 / 05 §1.3: ops are alerted when a store has not accepted an order within this.
STORE_ACCEPTANCE_SLA_SECONDS = env_int("STORE_ACCEPTANCE_SLA_SECONDS", default=60)
# Stores with auto-accept: orders are accepted this long after PLACED (0 = at once).
AUTO_ACCEPT_DELAY_SECONDS = env_int("AUTO_ACCEPT_DELAY_SECONDS", default=0)
# 08 §2.1: dispatch starts at ACCEPTED (default) or PLACED (dispatch itself is Phase 5).
DISPATCH_TRIGGER = env_str("DISPATCH_TRIGGER", default="ACCEPTED")
# 08 §6.4 (D-10 defaults, not decided): a failed delivery caused by the customer keeps the
# delivery fee.
REFUND_KEEP_DELIVERY_FEE_ON_CUSTOMER_FAULT = env_bool(
    "REFUND_KEEP_DELIVERY_FEE_ON_CUSTOMER_FAULT", default=True
)
# 05 §3, DL-59: Support may refund up to this in total per order (Super Admin, Finance: no cap).
SUPPORT_REFUND_LIMIT = Decimal(env_str("SUPPORT_REFUND_LIMIT", default="500.00"))
# A PENDING refund with no gateway answer after this long is sent again (sync, ops retry).
REFUND_STUCK_MINUTES = env_int("REFUND_STUCK_MINUTES", default=10)
# Invoices (D-12 not decided): PLACEHOLDER seller GST data. Never real-looking values; an
# invoice made with any placeholder is marked "not a valid tax invoice".
INVOICE_SELLER_NAME = env_str("INVOICE_SELLER_NAME", default="Jivo Wellness (placeholder)")
INVOICE_PLACEHOLDER_GSTIN = "GSTIN-NOT-SET"
INVOICE_PLACEHOLDER_HSN = "HSN-TBD"
INVOICE_FEE_SAC = env_str("INVOICE_FEE_SAC", default="SAC-TBD")
# GST rate on fees (delivery, small cart, handling); placeholder until D-12.
INVOICE_FEE_GST_RATE = Decimal(env_str("INVOICE_FEE_GST_RATE", default="18.00"))
# Signed invoice links expire after this (the private bucket).
INVOICE_URL_EXPIRY_SECONDS = env_int("INVOICE_URL_EXPIRY_SECONDS", default=600)

# --------------------------------------------------------------------------- riders & delivery (P5)
# Field-level encryption keys (09 §3: bank and KYC numbers), comma-separated Fernet keys, the
# first one encrypts (apps.core.crypto). Required in staging/production (delivery.E001); local
# and tests derive a key from SECRET_KEY when empty.
FIELD_ENCRYPTION_KEYS = env_list("FIELD_ENCRYPTION_KEYS", default=[])
# KYC uploads (04 §2.2): JPEG or PNG, at most this many bytes (the app compresses to <= 1 MB).
RIDER_DOCUMENT_MAX_BYTES = env_int("RIDER_DOCUMENT_MAX_BYTES", default=1024 * 1024)
# Signed links: the rider's own photo (`photo_url`, `GET /rider/me/`, track) and KYC files
# opened by staff in the panel (short, 09 §3).
RIDER_PHOTO_URL_EXPIRY_SECONDS = env_int("RIDER_PHOTO_URL_EXPIRY_SECONDS", default=3600)
KYC_FILE_URL_EXPIRY_SECONDS = env_int("KYC_FILE_URL_EXPIRY_SECONDS", default=300)
# D-14 default (to confirm with Jivo HR/Ops): KYC documents are kept this long after a rider is
# offboarded or erased, then deleted (`purge_offboarded_kyc`).
KYC_RETENTION_DAYS = env_int("KYC_RETENTION_DAYS", default=365)
# Per-user rate limits on rider endpoints (fail open, apps.core.throttling).
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].update(
    {
        "rider_documents": env_str("RIDER_DOCUMENTS_RATE", default="30/hour"),
        "rider_profile_write": env_str("RIDER_PROFILE_WRITE_RATE", default="20/hour"),
        # fix/throttle: generous. Ops can set a 5 s upload interval (12/min); lost responses
        # are resent and the buffer is flushed after a network gap.
        "rider_locations": env_str("RIDER_LOCATIONS_RATE", default="30/min"),
        "rider_heartbeat": env_str("RIDER_HEARTBEAT_RATE", default="6/min"),
        "rider_pickup": env_str("RIDER_PICKUP_RATE", default="10/min"),
        # fix/throttle: shift, offer and task actions (state-guarded) and the COD UPI QR.
        "rider_task_actions": env_str("RIDER_TASK_ACTIONS_RATE", default="30/min"),
        "rider_cod_qr": env_str("RIDER_COD_QR_RATE", default="20/hour"),
    }
)
RIDER_MIN_AGE_YEARS = env_int("RIDER_MIN_AGE_YEARS", default=18)
# 04 §2.7: cash-in-hand limit of a new rider (ops can change it per rider).
RIDER_DEFAULT_CASH_LIMIT = Decimal(env_str("RIDER_DEFAULT_CASH_LIMIT", default="5000.00"))
# 04 §2.3: going online needs the rider within this distance of the home store.
RIDER_SHIFT_START_RADIUS_M = env_int("RIDER_SHIFT_START_RADIUS_M", default=2000)
# 04 §2.3: auto-offline after this long without a location point (rider_heartbeat_check).
RIDER_AUTO_OFFLINE_MINUTES = env_int("RIDER_AUTO_OFFLINE_MINUTES", default=10)
# api-requests #42 (PM default, ⚠ to confirm with Jivo): a heartbeat within
# RIDER_AUTO_OFFLINE_MINUTES also keeps a rider online (e.g. waiting indoors without a GPS fix),
# but only while the last location point is at most this old; after that, auto-offline.
RIDER_HEARTBEAT_PRESENCE_MAX_LOCATION_AGE_MINUTES = env_int(
    "RIDER_HEARTBEAT_PRESENCE_MAX_LOCATION_AGE_MINUTES", default=30
)
# Location points (api-requests #3): a point recorded more than this long ago, or more than
# RIDER_LOCATION_MAX_FUTURE_SECONDS ahead of the server clock, is not stored.
RIDER_LOCATION_MAX_AGE_HOURS = env_int("RIDER_LOCATION_MAX_AGE_HOURS", default=24)
RIDER_LOCATION_MAX_FUTURE_SECONDS = env_int("RIDER_LOCATION_MAX_FUTURE_SECONDS", default=120)
# T-821 ingest sanity: a point implying more than this speed from the rider's previous accepted
# point (within RIDER_LOCATION_JUMP_WINDOW_SECONDS) is a GPS jump and is not stored. A point
# with a worse accuracy than RIDER_LOCATION_MAX_ACCURACY_M is stored (history) but never moves
# the rider's live position.
RIDER_LOCATION_MAX_SPEED_KMPH = env_int("RIDER_LOCATION_MAX_SPEED_KMPH", default=150)
RIDER_LOCATION_JUMP_WINDOW_SECONDS = env_int("RIDER_LOCATION_JUMP_WINDOW_SECONDS", default=600)
RIDER_LOCATION_MAX_ACCURACY_M = env_int("RIDER_LOCATION_MAX_ACCURACY_M", default=300)
# 08 §5 / 04 §2.5-2.6 geofences (slice 5.3); a reported accuracy widens them by at most
# RIDER_GEOFENCE_MAX_ACCURACY_SLACK_M.
RIDER_STORE_GEOFENCE_M = env_int("RIDER_STORE_GEOFENCE_M", default=200)
RIDER_CUSTOMER_GEOFENCE_M = env_int("RIDER_CUSTOMER_GEOFENCE_M", default=200)
RIDER_GEOFENCE_MAX_ACCURACY_SLACK_M = env_int("RIDER_GEOFENCE_MAX_ACCURACY_SLACK_M", default=50)
# 04 §2.6: "customer not reachable" needs this many calls and this wait after arrival.
RIDER_NOT_REACHABLE_MIN_CALLS = env_int("RIDER_NOT_REACHABLE_MIN_CALLS", default=2)
RIDER_NOT_REACHABLE_WAIT_SECONDS = env_int("RIDER_NOT_REACHABLE_WAIT_SECONDS", default=600)
# 08 §5 dispatch (slice 5.3).
OFFER_TIMEOUT_SECONDS = env_int("OFFER_TIMEOUT_SECONDS", default=30)
MAX_OFFER_ATTEMPTS = env_int("MAX_OFFER_ATTEMPTS", default=5)
DISPATCH_TIMEOUT_SECONDS = env_int("DISPATCH_TIMEOUT_SECONDS", default=180)
DELIVERY_OTP_LENGTH = 4  # 04 §2.6 (the contract publishes it as `delivery_otp.length`)
DELIVERY_OTP_MAX_ATTEMPTS = env_int("DELIVERY_OTP_MAX_ATTEMPTS", default=5)
# Wrong order codes at pickup before the task's pickup is locked (code review of slice 5.3).
PICKUP_CODE_MAX_ATTEMPTS = env_int("PICKUP_CODE_MAX_ATTEMPTS", default=5)
# `GET /rider/tasks/current/` returns the rider's last ended task as `recent_task` this long.
RIDER_RECENT_TASK_SECONDS = env_int("RIDER_RECENT_TASK_SECONDS", default=600)
# 09 §3.2: the customer's name, phone and full address reach the rider only after accept, and
# are hidden again this long after the task ended (DELIVERED / RETURNED / CANCELLED).
RIDER_CUSTOMER_PII_SECONDS = env_int("RIDER_CUSTOMER_PII_SECONDS", default=3600)
# 08 §5 dispatch (slice 5.3): a candidate's last location must have arrived within this; riders
# within DISPATCH_AT_STORE_RADIUS_M of the store come first (longest idle first); with no
# candidate the search runs again after DISPATCH_RETRY_SECONDS; after UNASSIGNED the auto-retry
# pauses DISPATCH_UNASSIGNED_PAUSE_SECONDS (step 6).
DISPATCH_PING_MAX_AGE_SECONDS = env_int("DISPATCH_PING_MAX_AGE_SECONDS", default=120)
DISPATCH_AT_STORE_RADIUS_M = env_int("DISPATCH_AT_STORE_RADIUS_M", default=200)
DISPATCH_RETRY_SECONDS = env_int("DISPATCH_RETRY_SECONDS", default=15)
DISPATCH_UNASSIGNED_PAUSE_SECONDS = env_int("DISPATCH_UNASSIGNED_PAUSE_SECONDS", default=60)
# D-16 default (doc 11, to confirm with Jivo Ops/HR): rider pay per order = base + per km of the
# server-computed store-to-drop route distance. Shown as `estimated_payout` on offers and tasks;
# earnings are recorded on delivery (slice 5.4). An `EarningRule` row in force overrides them.
RIDER_PAY_BASE_PER_ORDER = Decimal(env_str("RIDER_PAY_BASE_PER_ORDER", default="30.00"))
RIDER_PAY_PER_KM = Decimal(env_str("RIDER_PAY_PER_KM", default="5.00"))
# 08 §6.4 (D-10 default, to confirm): a customer whose COD orders were refused this many times
# is COD-blocked automatically (0 = never).
COD_BLOCK_AFTER_REFUSALS = env_int("COD_BLOCK_AFTER_REFUSALS", default=2)
# Slice 5.4: the COD UPI QR (06 §3 `cod-qr`; Razorpay QR Codes, single use, fixed amount). Off,
# or with the real gateway and no Razorpay keys, `cod-qr` answers 503 and the rider takes cash.
COD_UPI_QR_ENABLED = env_bool("COD_UPI_QR_ENABLED", default=True)
COD_QR_EXPIRY_SECONDS = env_int("COD_QR_EXPIRY_SECONDS", default=900)
# --------------------------------------------------------------------------- support (P7)
# Per user, fail open (apps.core.throttling). A customer raises a few tickets at most; these
# only stop scripted abuse of the support inbox.
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].update(
    {
        "support_tickets_create": env_str("SUPPORT_TICKETS_CREATE_RATE", default="10/hour"),
        "support_messages": env_str("SUPPORT_MESSAGES_RATE", default="60/hour"),
        "support_attachments": env_str("SUPPORT_ATTACHMENTS_RATE", default="30/hour"),
    }
)
# Phase 7 support: photo attachments (06 §2.7) and SLA targets per priority (PM default ⚠ until
# Jivo sets them; "PRIORITY:value,..." in the env).
SUPPORT_ATTACHMENT_MAX_BYTES = env_int("SUPPORT_ATTACHMENT_MAX_BYTES", default=5 * 1024 * 1024)
SUPPORT_ATTACHMENT_URL_SECONDS = env_int("SUPPORT_ATTACHMENT_URL_SECONDS", default=600)
SUPPORT_FIRST_RESPONSE_SLA_MINUTES = {
    key: int(value)
    for key, value in env_dict(
        "SUPPORT_FIRST_RESPONSE_SLA_MINUTES",
        default={"URGENT": "15", "HIGH": "30", "NORMAL": "60", "LOW": "240"},
    ).items()
}
SUPPORT_RESOLUTION_SLA_HOURS = {
    key: int(value)
    for key, value in env_dict(
        "SUPPORT_RESOLUTION_SLA_HOURS",
        default={"URGENT": "4", "HIGH": "8", "NORMAL": "24", "LOW": "72"},
    ).items()
}

# --------------------------------------------------------------------------- reports (P7)
# 05 §4 reports and 05 §1.1 dashboard (apps.reports). On screen and the synchronous CSV are
# capped at REPORT_SYNC_MAX_ROWS rows; larger exports run in Celery into the private bucket and
# are downloaded through a signed URL valid REPORT_EXPORT_URL_SECONDS. Export files are deleted
# after REPORT_EXPORT_RETENTION_DAYS. A date range is at most REPORT_MAX_RANGE_DAYS days.
REPORT_SYNC_MAX_ROWS = env_int("REPORT_SYNC_MAX_ROWS", default=5000)
REPORT_MAX_RANGE_DAYS = env_int("REPORT_MAX_RANGE_DAYS", default=366)
REPORT_EXPORT_URL_SECONDS = env_int("REPORT_EXPORT_URL_SECONDS", default=900)
REPORT_EXPORT_RETENTION_DAYS = env_int("REPORT_EXPORT_RETENTION_DAYS", default=7)
# A RUNNING export started less than this long ago is not run again by a duplicate task; an
# older one (its worker died) is.
REPORT_EXPORT_STALE_MINUTES = env_int("REPORT_EXPORT_STALE_MINUTES", default=15)
# 05 §1.1 alerts panel thresholds.
DASHBOARD_ACCEPT_WAIT_ALERT_MINUTES = env_int("DASHBOARD_ACCEPT_WAIT_ALERT_MINUTES", default=2)
DASHBOARD_NO_RIDER_ALERT_MINUTES = env_int("DASHBOARD_NO_RIDER_ALERT_MINUTES", default=3)
# 06 §5 daily_reports_email: store-wise summary of the previous IST day to store managers, at
# 08:00 IST (02:30 UTC).
DAILY_REPORTS_EMAIL_ENABLED = env_bool("DAILY_REPORTS_EMAIL_ENABLED", default=True)
SPECTACULAR_SETTINGS["ENUM_NAME_OVERRIDES"].update(
    {
        "TicketCategoryEnum": "apps.support.choices.TicketCategory",
        "RatingTagEnum": "apps.orders.choices.RatingTag",
        "TicketStatusEnum": "apps.support.choices.TicketStatus",
    }
)
SPECTACULAR_SETTINGS["TAGS"] += [
    {"name": "cms", "description": "Static pages and FAQs (06 §2.7). No authentication."},
    {"name": "support", "description": "The caller's support tickets and replies (06 §2.7)."},
]

# --------------------------------------------------------------------------- admin (unfold)
from config.admin_ui import (  # noqa: E402, F401  (owned by the admin panel track)
    GOOGLE_MAPS_WEB_KEY,
    OPS_MAP_PROVIDER,
    UNFOLD,
)

# --------------------------------------------------------------------------- project flags
# `manage.py seed_demo` is refused where this is False (production).
SEED_DEMO_ALLOWED = env_bool("SEED_DEMO_ALLOWED", default=True)
# P8 T-812: `manage.py loadtest_seed` / `loadtest_cleanup` (create and delete the +9190000002xx
# load-test customers, their orders and stock top-ups). Off unless explicitly enabled; staging
# only. Production refuses it at startup and with the system check loadtest.E001.
LOADTEST_DATA_ALLOWED = env_bool("LOADTEST_DATA_ALLOWED", default=False)

# --------------------------------------------------------------------------- logging
LOG_LEVEL = env_str("LOG_LEVEL", default="INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "plain"},
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django.db.backends": {"level": "WARNING"},
    },
}
# --------------------------------------------------------------------------- security (P8, T-814)
# OWASP review fixes. Kept as one appended block (parallel branches merge more easily).
# H3: baseline throttles on every DRF view (fail open, apps.core.throttling). A view with its own
# `throttle_classes` (stricter scopes: orders, payments, rider endpoints, ...) replaces them, so
# nothing is throttled twice; `throttle_classes = []` exempts a view (health, gateway webhook).
# Generous on purpose: many customers can share one carrier IP (CGNAT).
REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = [
    "apps.core.throttling.BaselineAnonThrottle",
    "apps.core.throttling.BaselineUserThrottle",
]
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].update(
    {
        "anon": env_str("API_ANON_RATE", default="300/min"),
        "user": env_str("API_USER_RATE", default="300/min"),
        "search": env_str("SEARCH_RATE", default="60/min"),
        "serviceability": env_str("SERVICEABILITY_RATE", default="60/min"),
        "coupon_apply": env_str("COUPON_APPLY_RATE", default="20/hour"),
        "address_write": env_str("ADDRESS_WRITE_RATE", default="30/hour"),
        "invoice": env_str("INVOICE_RATE", default="30/hour"),
        # 2026-11-13: entering a friend's referral code (no guessing codes).
        "referral_apply": env_str("REFERRAL_APPLY_RATE", default="10/hour"),
        # T-817: per-IP ceiling for signed-in callers on public views (they are otherwise counted
        # per user). 5x the anonymous baseline: ~300 customers actively browsing behind one
        # carrier IP at ~5 requests/min each; only many tokens from one IP reach it.
        "signed_in_ip": env_str("SIGNED_IN_IP_RATE", default="1500/min"),
        # fix/throttle (2026-12-07): per user, fail open. Cart edits are quick taps (generous);
        # cancel / re-order and profile / device writes only stop scripted loops.
        "cart_write": env_str("CART_WRITE_RATE", default="120/min"),
        "order_actions": env_str("ORDER_ACTIONS_RATE", default="30/hour"),
        "account_write": env_str("ACCOUNT_WRITE_RATE", default="60/hour"),
    }
)
# H2 (DL-59): staff lockout per username (whatever the IP: rotating IPs cannot brute-force one
# account) and per username+IP. Staff TOTP is the admin track's part of DL-59.
AXES_LOCKOUT_PARAMETERS = ["username", ["ip_address", "username"]]
# M2: expired refresh tokens and sessions are deleted daily (UTC; 22:00 / 22:15 = 03:30 / 03:45
# IST). M4 (DL-60): payment payloads are scrubbed of personal data after the retention period.
CELERY_BEAT_SCHEDULE.update(
    {
        # Phase 7 (06 §5): daily store summary to managers; old report exports removed.
        "daily-reports-email": {
            "task": "reports.daily_reports_email",
            "schedule": crontab(hour=2, minute=30),
        },
        "purge-report-exports": {
            "task": "reports.purge_old_exports",
            "schedule": crontab(hour=22, minute=50),
        },
        # Support photos never claimed by a reply (05:25 IST).
        "purge-unclaimed-support-attachments": {
            "task": "support.purge_unclaimed_attachments",
            "schedule": crontab(hour=23, minute=55),
        },
        "flush-expired-tokens": {
            "task": "accounts.flush_expired_tokens",
            "schedule": crontab(hour=22, minute=0),
        },
        "clear-expired-sessions": {
            "task": "accounts.clear_expired_sessions",
            "schedule": crontab(hour=22, minute=15),
        },
        "scrub-payment-payloads": {
            "task": "payments.scrub_payment_payloads",
            "schedule": crontab(hour=22, minute=30),
        },
    }
)
# M3 (DL-59): Support refunds. SUPPORT_REFUND_LIMIT (order processing block above) caps Support's
# refunds in total per order; this caps each Support agent's refunds per IST day. Super Admin and
# Finance have no cap.
SUPPORT_REFUND_DAILY_LIMIT = Decimal(env_str("SUPPORT_REFUND_DAILY_LIMIT", default="5000.00"))
# Ops alert `payment.refund_volume_high` when one staff member issues more refunds than this in
# an hour (any role; at most one alert per member per hour).
REFUND_VOLUME_ALERT_PER_HOUR = env_int("REFUND_VOLUME_ALERT_PER_HOUR", default=10)
# M4 (DL-60, ⚠ Jivo): days after which Payment.raw and webhook payloads lose contact, email, VPA
# and card fields (ids, amounts and statuses are kept).
PAYMENT_PAYLOAD_RETENTION_DAYS = env_int("PAYMENT_PAYLOAD_RETENTION_DAYS", default=90)
PAYMENT_PAYLOAD_SCRUB_BATCH = env_int("PAYMENT_PAYLOAD_SCRUB_BATCH", default=500)
# L3: the key that hashes OTP codes. Empty: derived from SECRET_KEY with its own label (never the
# raw SECRET_KEY). Deployed environments may set it; it must then differ from the other keys.
OTP_HASH_KEY = env_str("OTP_HASH_KEY", default="")
# L10: saved addresses per user.
MAX_ADDRESSES_PER_USER = env_int("MAX_ADDRESSES_PER_USER", default=20)
# Referral share link (2026-12-17): `GET /account/referral/` gives `share_link`
# `<REFERRAL_LINK_BASE_URL>/r/<CODE>`. `/r/<code>` sends Android to the Play Store with the
# install referrer `jivo_ref=<CODE>` and shows other browsers a small page with the code.
# REFERRAL_LINK_BASE_URL: the public site (no trailing slash), e.g. https://jqc.jivo.in on staging.
REFERRAL_LINK_BASE_URL = env_str("REFERRAL_LINK_BASE_URL", default="https://quick.jivo.in").rstrip(
    "/"
)
# The customer app's Android package (Play Store link and assetlinks.json).
PLAY_STORE_PACKAGE = env_str("PLAY_STORE_PACKAGE", default="in.jivo.quick")
# The customer app's App Store page. Empty: the page shows "iPhone app coming soon".
APP_STORE_URL = env_str("APP_STORE_URL", default="")
# App Links / Universal Links (`/.well-known/assetlinks.json`, `apple-app-site-association`):
# SHA-256 fingerprints of the app signing certificates (Play Console > App integrity; comma
# separated, colons optional), the Apple Team ID and the iOS bundle id. Empty: empty documents.
ANDROID_APP_LINK_SHA256 = env_list("ANDROID_APP_LINK_SHA256", default=[])
APPLE_TEAM_ID = env_str("APPLE_TEAM_ID", default="")
IOS_BUNDLE_ID = env_str("IOS_BUNDLE_ID", default="in.jivo.quick")
# App usage events (customer funnel, 2026-12-24; apps.analytics, `POST /api/v1/events/`).
# First-party only, no personal data in props (09 §3). Deleted daily after the retention period.
APP_EVENT_RETENTION_DAYS = env_int("APP_EVENT_RETENTION_DAYS", default=180)
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].update(
    {
        # Per device (or user with a token), fail open; one batch carries up to 50 events, so
        # at most 600 rows/min per device. The app sends a batch every ~30 s (2/min).
        "app_events": env_str("APP_EVENTS_RATE", default="12/min"),
        # Per IP ceiling (CGNAT: many devices share one carrier IP), fail open: at most
        # 6000 rows/min per IP.
        "app_events_ip": env_str("APP_EVENTS_IP_RATE", default="120/min"),
    }
)
CELERY_BEAT_SCHEDULE["purge-old-app-events"] = {  # 04:05 IST
    "task": "analytics.purge_old_events",
    "schedule": crontab(hour=22, minute=35),
}
