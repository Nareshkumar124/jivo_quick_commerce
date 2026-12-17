"""Referral share links (2026-12-17), like a Google Pay referral link.

`share_link(code)` is `<REFERRAL_LINK_BASE_URL>/r/<CODE>`. Opening it (`web_views.invite`):
- Android: 302 to the Play Store with the install referrer `jivo_ref=<CODE>`; the app reads it
  through the Play Install Referrer API on its first open.
- Anything else: a small page with the code, a copy button and the store buttons.
With the app installed, App Links / Universal Links (`/.well-known/` files below) open the app on
`/r/<CODE>` instead.

The link never says whether a code exists: only its shape is checked (no database lookup), so
it cannot be used to find codes. A malformed code is dropped (store link and page without it).
"""

import re
from urllib.parse import quote, urlencode

from django.conf import settings

PLAY_STORE_URL = "https://play.google.com/store/apps/details"
REFERRER_KEY = "jivo_ref"
LINK_PATH = "/r/"
_HEX64 = re.compile(r"^[0-9A-F]{64}$")


def share_link(code: str) -> str:
    return f"{settings.REFERRAL_LINK_BASE_URL}{LINK_PATH}{quote(code, safe='')}"


def clean_code(raw: str | None) -> str | None:
    """The code from a link in capitals, or None when it does not look like a referral code."""
    from apps.referrals.services import CODE_SHAPE, normalise_code  # services imports this module

    code = normalise_code(raw or "")
    return code if CODE_SHAPE.match(code) else None


def play_store_url(code: str | None) -> str:
    """Play Store page of the customer app; with a code, the install referrer `jivo_ref=<CODE>`
    (URL-encoded once more as the value of `referrer`, as Google documents)."""
    params = {"id": settings.PLAY_STORE_PACKAGE}
    if code:
        params["referrer"] = urlencode({REFERRER_KEY: code})
    return f"{PLAY_STORE_URL}?{urlencode(params)}"


def android_fingerprints() -> list[str]:
    """ANDROID_APP_LINK_SHA256 as `AA:BB:...` (colons and case in the setting do not matter);
    entries that are not 32-byte hex values are left out."""
    result = []
    for raw in settings.ANDROID_APP_LINK_SHA256:
        value = raw.replace(":", "").strip().upper()
        if _HEX64.match(value):
            result.append(":".join(value[i : i + 2] for i in range(0, 64, 2)))
    return result


def asset_links() -> list[dict]:
    """`/.well-known/assetlinks.json` (Android App Links). No fingerprints: an empty list."""
    fingerprints = android_fingerprints()
    if not fingerprints:
        return []
    return [
        {
            "relation": ["delegate_permission/common.handle_all_urls"],
            "target": {
                "namespace": "android_app",
                "package_name": settings.PLAY_STORE_PACKAGE,
                "sha256_cert_fingerprints": fingerprints,
            },
        }
    ]


def apple_app_site_association() -> dict:
    """`/.well-known/apple-app-site-association` (iOS Universal Links for `/r/*`), in both the
    iOS 13+ (`appIDs`/`components`) and the older (`appID`/`paths`) form. No team id: no apps."""
    team = settings.APPLE_TEAM_ID.strip()
    if not team:
        return {"applinks": {"apps": [], "details": []}}
    app_id = f"{team}.{settings.IOS_BUNDLE_ID}"
    return {
        "applinks": {
            "apps": [],
            "details": [
                {
                    "appID": app_id,
                    "appIDs": [app_id],
                    "paths": [f"{LINK_PATH}*"],
                    "components": [{"/": f"{LINK_PATH}*", "comment": "Referral links"}],
                }
            ],
        }
    }
