"""Deploy-time database safety warnings (code audit 2026-12-10).

Warnings only: they never stop startup, `migrate` or the release step (`check --deploy
--fail-level ERROR`). Production only, and skipped for CI's dry run (all hosts are reserved
example domains, `apps.payments.checks.is_dry_run_deployment`).
"""

from django.conf import settings
from django.core.checks import Tags, Warning, register

# libpq modes that do not insist on TLS (`prefer` is libpq's default when nothing is set).
WEAK_SSLMODES = ("disable", "allow", "prefer")


def _default_db() -> dict:
    return settings.DATABASES["default"]


def _production_for_real() -> bool:
    from apps.payments.checks import is_dry_run_deployment

    return settings.APP_ENVIRONMENT == "production" and not is_dry_run_deployment()


@register(Tags.database, Tags.security, deploy=True)
def check_database_connection(app_configs, **kwargs):
    """core.W002: POSTGRES_SSLMODE weaker than `require` (09: in transit encryption).
    core.W003: neither the psycopg pool (POSTGRES_POOL, web) nor CONN_MAX_AGE (Celery) is set,
    so every request/task opens a new DB connection (T-218)."""
    if not _production_for_real():
        return []
    db = _default_db()
    options = db.get("OPTIONS", {})
    warnings = []
    sslmode = str(options.get("sslmode") or "prefer").lower()
    if sslmode in WEAK_SSLMODES:
        warnings.append(
            Warning(
                f"POSTGRES_SSLMODE is {sslmode!r}: the database connection may be unencrypted.",
                hint="Set POSTGRES_SSLMODE=require (or verify-full) unless the DB is on a "
                "private network only this stack can reach.",
                id="core.W002",
            )
        )
    if not options.get("pool") and not db.get("CONN_MAX_AGE"):
        warnings.append(
            Warning(
                "No database connection reuse: POSTGRES_POOL is off and POSTGRES_CONN_MAX_AGE "
                "is 0.",
                hint="Web (ASGI): POSTGRES_POOL=true. Celery worker/beat: "
                "POSTGRES_CONN_MAX_AGE=60. One-off commands (release) may ignore this.",
                id="core.W003",
            )
        )
    return warnings
