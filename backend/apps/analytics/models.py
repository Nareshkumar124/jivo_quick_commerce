"""First-party app usage events (customer funnel, 2026-12-24; 07 §2.13).

No personal data: `props` keeps only whitelisted keys (`apps.analytics.services.clean_props`),
strings that look like a phone number or an email are dropped, and rows are deleted after
`APP_EVENT_RETENTION_DAYS` (180). The user link is cleared when an account is anonymised.
"""

from django.conf import settings
from django.db import models

from apps.analytics.choices import EventName


class AppEvent(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="app_events",
        help_text="Set when the batch carried a valid access token.",
    )
    device_id = models.CharField(
        max_length=64, help_text="Random id the app generates once per install (not a hardware id)."
    )
    session_id = models.CharField(max_length=64, blank=True)
    name = models.CharField(max_length=32, choices=EventName.choices)
    props = models.JSONField(default=dict, blank=True)
    store = models.ForeignKey(
        "stores.DarkStore",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text="From the X-Store-Id header, when sent and valid.",
    )
    app_name = models.CharField(max_length=16, blank=True)
    app_version = models.CharField(max_length=32, blank=True)
    platform = models.CharField(max_length=16, blank=True)
    client_ts = models.DateTimeField(null=True, blank=True, help_text="Device clock (untrusted).")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=["name", "created_at"], name="analytics_event_name_ts"),
            models.Index(fields=["device_id", "created_at"], name="analytics_event_device_ts"),
        ]

    def __str__(self) -> str:
        return f"{self.name} {self.device_id[:8]}"
