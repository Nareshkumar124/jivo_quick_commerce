"""Limits for `POST /events/` (fail open: losing a limit is better than losing events).

- `AppEventThrottle` (`APP_EVENTS_RATE`, 60/min): per user when a valid token is sent, else per
  `device_id` of the batch's first event, else per IP. Per device, not per IP, because many
  customers share one carrier IP (CGNAT, T-817).
- `AppEventIpThrottle` (`APP_EVENTS_IP_RATE`, 600/min): a per-IP ceiling, so rotating
  `device_id` values cannot get round the per-device limit.
"""

import logging
import re

from rest_framework.throttling import AnonRateThrottle

from apps.core.throttling import FailOpenUserThrottle, throttle_user_id

logger = logging.getLogger(__name__)

# `$` keeps the OpenAPI pattern portable (JS/Dart have no `\Z`). The serializer trims
# whitespace before matching; the throttle below uses fullmatch, so "id\n" never matches.
DEVICE_ID_PATTERN = r"^[A-Za-z0-9._:-]{8,64}$"
_DEVICE_ID_RE = re.compile(DEVICE_ID_PATTERN)


def _batch_device_id(request) -> str | None:
    try:
        events = request.data.get("events")
        device_id = events[0].get("device_id")
    except Exception:  # malformed body: the view answers 400
        return None
    return device_id if isinstance(device_id, str) and _DEVICE_ID_RE.fullmatch(device_id) else None


class AppEventThrottle(FailOpenUserThrottle):
    scope = "app_events"

    def get_cache_key(self, request, view):
        user_id = throttle_user_id(request)
        if user_id is not None:
            ident = f"user-{user_id}"
        else:
            device_id = _batch_device_id(request)
            ident = f"device-{device_id}" if device_id else self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}


class AppEventIpThrottle(AnonRateThrottle):
    scope = "app_events_ip"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}

    def allow_request(self, request, view) -> bool:
        try:
            return super().allow_request(request, view)
        except Exception:
            logger.warning("app_events_ip throttle unavailable; allowing", exc_info=True)
            return True
