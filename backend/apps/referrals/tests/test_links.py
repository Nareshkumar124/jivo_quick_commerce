"""Referral share links (2026-12-17): `/r/<code>` (Play Store redirect on Android, a page
elsewhere) and the App Links / Universal Links files in `/.well-known/`."""

import base64
import hashlib
from urllib.parse import parse_qs, urlsplit

import pytest

from apps.referrals import links
from apps.referrals.web_views import COPY_SCRIPT

ANDROID = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0 Mobile Safari/537.36"
)
IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
)
DESKTOP = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0 Safari/537.36"
)
APP_STORE = "https://apps.apple.com/in/app/jivo-quick/id123"
FINGERPRINT = (
    "14:6D:E9:83:C5:73:06:50:D8:EE:B9:95:2F:34:FC:64:"
    "16:A0:83:42:E6:1D:BE:A8:8A:04:96:B2:3F:CF:44:E5"
)


@pytest.fixture(autouse=True)
def _stores(settings):
    settings.PLAY_STORE_PACKAGE = "in.jivo.quick"
    settings.APP_STORE_URL = APP_STORE
    settings.ANDROID_APP_LINK_SHA256 = []
    settings.APPLE_TEAM_ID = ""
    settings.IOS_BUNDLE_ID = "in.jivo.quick"


def get(client, path, agent):
    return client.get(path, HTTP_USER_AGENT=agent)


def play_params(location: str) -> dict:
    parts = urlsplit(location)
    assert (parts.scheme, parts.netloc, parts.path) == (
        "https",
        "play.google.com",
        "/store/apps/details",
    )
    return parse_qs(parts.query)


class TestAndroid:
    @pytest.mark.parametrize("path", ["/r/K7M2PQ", "/r/K7M2PQ/", "/r/k7m2pq/"])
    def test_redirects_to_play_with_the_referrer(self, client, path):
        response = get(client, path, ANDROID)
        assert response.status_code == 302
        location = response["Location"]
        # The referrer value is URL-encoded inside the query: jivo_ref%3DK7M2PQ.
        assert location == (
            "https://play.google.com/store/apps/details?id=in.jivo.quick&referrer=jivo_ref%3DK7M2PQ"
        )
        assert play_params(location) == {"id": ["in.jivo.quick"], "referrer": ["jivo_ref=K7M2PQ"]}
        assert "User-Agent" in response["Vary"]
        assert "no-cache" in response["Cache-Control"]

    @pytest.mark.parametrize("path", ["/r/AB/", "/r/%3Cscript%3E/", "/r/K7M2PQ9X9X9X9X/", "/r/"])
    def test_bad_code_goes_to_play_without_a_referrer(self, client, path):
        response = get(client, path, ANDROID)
        assert response.status_code == 302
        assert play_params(response["Location"]) == {"id": ["in.jivo.quick"]}

    def test_package_follows_the_setting(self, client, settings):
        settings.PLAY_STORE_PACKAGE = "in.jivo.quick.staging"
        response = get(client, "/r/K7M2PQ", ANDROID)
        assert play_params(response["Location"])["id"] == ["in.jivo.quick.staging"]

    @pytest.mark.django_db
    def test_unknown_code_is_not_looked_up(self, client, django_assert_num_queries):
        """A well-formed code is passed on whether it exists or not: the link never tells."""
        with django_assert_num_queries(0):
            response = get(client, "/r/ZZZZ22", ANDROID)
        assert play_params(response["Location"])["referrer"] == ["jivo_ref=ZZZZ22"]


class TestPage:
    def test_iphone_page_shows_the_code_and_the_copy_button(self, client):
        response = get(client, "/r/k7m2pq", IPHONE)
        assert response.status_code == 200
        html = response.content.decode()
        assert 'data-testid="referral-code">K7M2PQ<' in html
        assert f'data-copy="K7M2PQ" data-go="{APP_STORE}"' in html
        assert "Copy code &amp; get the app" in html
        assert "Get the Android app" not in html
        assert "script-src 'sha256-" in response["Content-Security-Policy"]
        assert "User-Agent" in response["Vary"]
        assert response["X-Robots-Tag"] == "noindex"

    def test_iphone_without_app_store_url_says_coming_soon(self, client, settings):
        settings.APP_STORE_URL = ""
        html = get(client, "/r/K7M2PQ/", IPHONE).content.decode()
        assert "The iPhone app is coming soon." in html
        assert "get the app" not in html
        assert 'data-copy="K7M2PQ"' in html  # the code can still be copied

    def test_desktop_page_has_both_store_buttons(self, client):
        html = get(client, "/r/K7M2PQ", DESKTOP).content.decode()
        assert 'data-testid="referral-code">K7M2PQ<' in html
        assert APP_STORE in html
        assert "referrer=jivo_ref%3DK7M2PQ" in html
        assert "Get the Android app" in html

    def test_desktop_without_app_store_url(self, client, settings):
        settings.APP_STORE_URL = ""
        html = get(client, "/r/K7M2PQ", DESKTOP).content.decode()
        assert "The iPhone app is coming soon." in html
        assert "Get the Android app" in html

    @pytest.mark.parametrize("path", ["/r/AB/", "/r/%3Cb%3Ehi/", "/r/"])
    @pytest.mark.parametrize("agent", [IPHONE, DESKTOP, ""])
    def test_bad_code_page_has_no_code(self, client, path, agent):
        response = get(client, path, agent)
        assert response.status_code == 200
        html = response.content.decode()
        assert "Get the Jivo app" in html
        assert "referral-code" not in html
        assert "data-copy" not in html
        assert "<b>" not in html
        assert "&lt;b&gt;" not in html
        assert "referrer=" not in html

    def test_script_hash_matches(self, client):
        """The CSP hash allows exactly the inline copy script the page carries."""
        response = get(client, "/r/K7M2PQ", IPHONE)
        assert f"<script>{COPY_SCRIPT}</script>" in response.content.decode()
        digest = base64.b64encode(hashlib.sha256(COPY_SCRIPT.encode()).digest()).decode()
        assert f"'sha256-{digest}'" in response["Content-Security-Policy"]

    def test_post_is_not_allowed(self, client):
        assert client.post("/r/K7M2PQ").status_code == 405

    def test_extra_path_is_not_matched(self, client):
        assert get(client, "/r/K7M2PQ/extra/", IPHONE).status_code == 404


class TestWellKnown:
    def test_assetlinks_empty_without_fingerprints(self, client):
        response = client.get("/.well-known/assetlinks.json")
        assert response.status_code == 200
        assert response["Content-Type"] == "application/json"
        assert response.json() == []

    def test_assetlinks_with_fingerprints(self, client, settings):
        settings.ANDROID_APP_LINK_SHA256 = [
            FINGERPRINT.replace(":", "").lower(),  # colons and case do not matter
            "not-a-fingerprint",  # left out
            FINGERPRINT,
        ]
        response = client.get("/.well-known/assetlinks.json")
        assert response.status_code == 200
        assert response.json() == [
            {
                "relation": ["delegate_permission/common.handle_all_urls"],
                "target": {
                    "namespace": "android_app",
                    "package_name": "in.jivo.quick",
                    "sha256_cert_fingerprints": [FINGERPRINT, FINGERPRINT],
                },
            }
        ]

    def test_aasa_empty_without_team(self, client):
        response = client.get("/.well-known/apple-app-site-association")
        assert response.status_code == 200  # no redirect, no .json suffix
        assert response["Content-Type"] == "application/json"
        assert response.json() == {"applinks": {"apps": [], "details": []}}

    def test_aasa_with_team(self, client, settings):
        settings.APPLE_TEAM_ID = "ABCDE12345"
        body = client.get("/.well-known/apple-app-site-association").json()
        assert body == {
            "applinks": {
                "apps": [],
                "details": [
                    {
                        "appID": "ABCDE12345.in.jivo.quick",
                        "appIDs": ["ABCDE12345.in.jivo.quick"],
                        "paths": ["/r/*"],
                        "components": [{"/": "/r/*", "comment": "Referral links"}],
                    }
                ],
            }
        }


def test_share_link_uses_the_base_url(settings):
    settings.REFERRAL_LINK_BASE_URL = "https://jqc.jivo.in"
    assert links.share_link("K7M2PQ") == "https://jqc.jivo.in/r/K7M2PQ"
