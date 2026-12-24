import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="analytics.purge_old_events")
def purge_old_events() -> int:
    """Beat, daily: delete app events older than APP_EVENT_RETENTION_DAYS (180). Idempotent."""
    from apps.analytics import services

    deleted = services.purge_old_events()
    logger.info("Purged %s old app event(s)", deleted)
    return deleted
