"""`POST /events/` request and response bodies (customer funnel, 2026-12-24)."""

from rest_framework import serializers

from apps.analytics.choices import ALLOWED_PROPS
from apps.analytics.services import MAX_BATCH

# DRF CharFields (name, device_id, session_id) already refuse NUL characters and lone
# surrogates with 400; only free props strings need `services.is_storable_text`.
from apps.analytics.throttling import DEVICE_ID_PATTERN


class AppEventInSerializer(serializers.Serializer):
    name = serializers.CharField(
        max_length=64,
        help_text=(
            "Event name from the whitelist (`app_open`, `home_view`, `add_to_cart`, ...; see the "
            "endpoint description). Unknown names are skipped, not an error."
        ),
    )
    device_id = serializers.RegexField(
        DEVICE_ID_PATTERN,
        max_length=64,
        help_text=(
            "Random id (a UUID) the app generates once per install and keeps. Never a hardware "
            "id, phone number or advertising id. 8-64 characters: letters, digits, `.` `_` `:` "
            "`-`."
        ),
    )
    session_id = serializers.CharField(
        max_length=64,
        required=False,
        allow_blank=True,
        allow_null=True,
        help_text="Random id per app session (new after 30 min in the background). Optional.",
    )
    props = serializers.DictField(
        required=False,
        allow_empty=True,
        help_text=(
            "Small details. Only these keys are kept: "
            + ", ".join(f"`{key}`" for key in ALLOWED_PROPS)
            + ". Values must be strings, numbers or booleans. `query` is cut to 60 characters, "
            "other strings to 100; a value that looks like a phone number or an email is "
            "dropped. At most 1 KB after filtering. Never send names, phones or address text."
        ),
    )
    client_ts = serializers.DateTimeField(
        required=False,
        allow_null=True,
        help_text="When it happened on the device (ISO 8601, UTC). Optional.",
    )


class AppEventBatchSerializer(serializers.Serializer):
    events = serializers.ListField(
        child=AppEventInSerializer(),
        min_length=1,
        max_length=MAX_BATCH,
        help_text=f"1-{MAX_BATCH} events, oldest first.",
    )


class AppEventBatchResultSerializer(serializers.Serializer):
    accepted = serializers.IntegerField(help_text="Events stored.")
    skipped = serializers.IntegerField(help_text="Events with an unknown name (not stored).")
