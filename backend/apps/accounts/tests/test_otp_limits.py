"""fix/throttle (2026-12-07): OTP limits added on top of 09 §3.1 (apps.accounts.services.otp).

Per phone / email: a resend cooldown (`OTP_SEND_COOLDOWN_SECONDS`, off in test settings, turned
on here), 5 sends per hour and a wrong-code lockout across codes; per IP: 200 sends per day.
Fixed-OTP test numbers and emails stay exempt. Over a limit: 429 `OTP_RATE_LIMITED` in the
standard error envelope with `retry_after_seconds` and `Retry-After`.
"""

import pytest

from apps.accounts.choices import AppName, LoginMethodSetting
from apps.accounts.models import OTPRequest
from apps.cms import services as cms_services
from apps.notifications import sms

pytestmark = pytest.mark.django_db

REQUEST = "/api/v1/auth/otp/request/"
VERIFY = "/api/v1/auth/otp/verify/"
EMAIL_REQUEST = "/api/v1/auth/email-otp/request/"
EMAIL_VERIFY = "/api/v1/auth/email-otp/verify/"
PHONE = "+919876543210"
OTHER_PHONE = "+919876543211"
EMAIL = "asha.verma@example.com"
TEST_PHONE = "+919000000001"  # fixed OTP 123456
TEST_EMAIL = "customer1@example.com"  # fixed OTP 123456
TERMS = "2026-11-01"


def send(client, phone=PHONE, capture=None):
    body = {"phone": phone, "app": "customer"}
    if capture is None:
        return client.post(REQUEST, body, format="json")
    with capture(execute=True):
        return client.post(REQUEST, body, format="json")


def sent_code() -> str:
    """The OTP in the last SMS (locmem backend)."""
    return sms.outbox[-1].body.split()[1]


@pytest.fixture
def email_login():
    """Email sign-in on for the customer app (the default is phone only)."""
    cms_services.set_login_methods(AppName.CUSTOMER, LoginMethodSetting.BOTH)


def send_email(client, email=EMAIL):
    return client.post(EMAIL_REQUEST, {"email": email, "app": "customer"}, format="json")


def verify(client, code, phone=PHONE):
    body = {"phone": phone, "otp": code, "app": "customer", "terms_version": TERMS}
    return client.post(VERIFY, body, format="json")


def verify_email(client, code, email=EMAIL):
    body = {"email": email, "otp": code, "app": "customer", "terms_version": TERMS}
    return client.post(EMAIL_VERIFY, body, format="json")


def assert_otp_limited(response, max_wait: int) -> int:
    assert response.status_code == 429, response.content
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "OTP_RATE_LIMITED"
    assert body["error"]["message"]
    wait = body["error"]["details"]["retry_after_seconds"]
    assert 0 < wait <= max_wait
    assert response["Retry-After"] == str(wait)
    return wait


class TestResendCooldown:
    @pytest.fixture(autouse=True)
    def _cooldown_on(self, settings):
        settings.OTP_SEND_COOLDOWN_SECONDS = 30

    def test_second_send_within_the_cooldown_is_refused(self, api_client):
        assert send(api_client).status_code == 200
        assert_otp_limited(send(api_client), 30)
        assert OTPRequest.objects.filter(phone=PHONE).count() == 1  # nothing created or sent

    def test_cooldown_is_per_phone(self, api_client):
        assert send(api_client).status_code == 200
        assert send(api_client, OTHER_PHONE).status_code == 200

    def test_refused_resend_does_not_use_up_the_ten_minute_allowance(self, api_client, settings):
        settings.OTP_SEND_LIMIT_PER_10_MIN = 1
        assert send(api_client).status_code == 200
        # Refused by the cooldown (30 s), not by the 10-minute limit (600 s).
        assert_otp_limited(send(api_client), 30)

    def test_email_cooldown(self, api_client, email_login):
        assert send_email(api_client).status_code == 200
        assert_otp_limited(send_email(api_client), 30)

    def test_fixed_otp_test_numbers_are_exempt(self, api_client, email_login):
        for _ in range(3):
            assert send(api_client, TEST_PHONE).status_code == 200
            assert send_email(api_client, TEST_EMAIL).status_code == 200

    def test_zero_turns_it_off(self, api_client, settings):
        settings.OTP_SEND_COOLDOWN_SECONDS = 0
        assert send(api_client).status_code == 200
        assert send(api_client).status_code == 200


class TestHourlyAndIpDailyLimits:
    def test_five_per_phone_per_hour(self, api_client, settings):
        settings.OTP_SEND_LIMIT_PER_10_MIN = 100
        assert settings.OTP_SEND_LIMIT_PER_HOUR == 5
        for _ in range(5):
            assert send(api_client).status_code == 200
        wait = assert_otp_limited(send(api_client), 3600)
        assert wait > 600  # the hourly window, not the 10-minute one

    def test_per_ip_per_day(self, api_client, settings):
        assert settings.OTP_SEND_LIMIT_PER_IP_PER_DAY == 200
        settings.OTP_SEND_LIMIT_PER_IP_PER_DAY = 2
        assert send(api_client, "+919876500001").status_code == 200
        assert send(api_client, "+919876500002").status_code == 200
        wait = assert_otp_limited(send(api_client, "+919876500003"), 24 * 3600)
        assert wait > 3600
        # Another client IP is not affected.
        other = api_client.post(
            REQUEST,
            {"phone": "+919876500004", "app": "customer"},
            format="json",
            REMOTE_ADDR="198.51.100.9",
        )
        assert other.status_code == 200


class TestWrongCodeLockout:
    def test_locked_after_n_wrong_codes_across_codes(
        self, api_client, settings, django_capture_on_commit_callbacks
    ):
        settings.OTP_VERIFY_WRONG_LIMIT_PER_HOUR = 3
        send(api_client)
        assert verify(api_client, "000000").status_code == 400
        assert verify(api_client, "000000").status_code == 400
        send(api_client, capture=django_capture_on_commit_callbacks)  # count is not reset
        assert verify(api_client, "000000").status_code == 400
        assert_otp_limited(verify(api_client, "000000"), 3600)
        # Even the right code is refused until the hour ends.
        assert_otp_limited(verify(api_client, sent_code()), 3600)

    def test_right_codes_do_not_count(
        self, api_client, settings, django_capture_on_commit_callbacks
    ):
        settings.OTP_VERIFY_WRONG_LIMIT_PER_HOUR = 1
        for _ in range(2):
            send(api_client, capture=django_capture_on_commit_callbacks)
            assert verify(api_client, sent_code()).status_code == 200

    def test_expired_or_missing_codes_do_not_count(self, api_client, settings):
        settings.OTP_VERIFY_WRONG_LIMIT_PER_HOUR = 1
        for _ in range(3):
            assert verify(api_client, "000000").json()["error"]["code"] == "OTP_EXPIRED"

    def test_lockout_is_per_phone(self, api_client, settings, django_capture_on_commit_callbacks):
        settings.OTP_VERIFY_WRONG_LIMIT_PER_HOUR = 1
        send(api_client)
        assert verify(api_client, "000000").status_code == 400
        assert_otp_limited(verify(api_client, "000000"), 3600)
        send(api_client, OTHER_PHONE, capture=django_capture_on_commit_callbacks)
        assert verify(api_client, sent_code(), phone=OTHER_PHONE).status_code == 200

    def test_email_lockout(self, api_client, settings, email_login):
        settings.OTP_VERIFY_WRONG_LIMIT_PER_HOUR = 1
        send_email(api_client)
        assert verify_email(api_client, "000000").status_code == 400
        assert_otp_limited(verify_email(api_client, "000000"), 3600)

    def test_fixed_otp_test_numbers_are_exempt(self, api_client, settings):
        settings.OTP_VERIFY_WRONG_LIMIT_PER_HOUR = 1
        for _ in range(3):
            send(api_client, TEST_PHONE)
            assert verify(api_client, "000000", phone=TEST_PHONE).status_code == 400
        assert verify(api_client, "123456", phone=TEST_PHONE).status_code == 200

    def test_fails_closed_without_redis(self, api_client, settings, monkeypatch):
        from apps.core import ratelimit

        def down(*args, **kwargs):
            raise ratelimit.RateLimitUnavailable("otp-verify-wrong-hour")

        monkeypatch.setattr("apps.accounts.services.otp.peek", down)
        response = verify(api_client, "000000")
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
