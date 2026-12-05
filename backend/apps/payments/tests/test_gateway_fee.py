"""Razorpay fee capture (ADR 0005, 08 §10): `Payment.gateway_fee` / `gateway_fee_tax` from the
captured payment entity, whichever path records the capture; never overwritten; nothing else
changes. Test case ids P8-TC-PL-nn."""

import io
import json
from decimal import Decimal

import pytest

from apps.delivery.services.cod_qr import _fee_fields
from apps.orders.models import Order
from apps.payments import fees, gateways
from apps.payments import services as payment_services
from apps.payments.gateways import GatewayPayment, GatewayUnavailable, RazorpayGateway, to_paise
from apps.payments.models import Payment
from apps.payments.tasks import record_gateway_fee

pytestmark = pytest.mark.django_db
D = Decimal


def captured_event(order: Order, payment_id: str, **extra) -> dict:
    payment = order.payments.get(status="CREATED")
    entity = {
        "id": payment_id,
        "order_id": payment.gateway_order_id,
        "amount": to_paise(order.grand_total),
        "method": "upi",
        "status": "captured",
        **extra,
    }
    return {"event": "payment.captured", "payload": {"payment": {"entity": entity}}}


def online_order(checkout, shop) -> tuple[dict, Order]:
    checkout.fill((shop.canola_1l, 1))
    placement = checkout.place("ONLINE")
    return placement, Order.objects.get(pk=placement["order"]["id"])


class TestFeeFromEntity:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ({"fee": 1316, "tax": 200}, (D("13.16"), D("2.00"))),
            ({"fee": 590, "tax": None}, (D("5.90"), None)),
            ({"fee": "590"}, (D("5.90"), None)),
            ({"fee": 0, "tax": 0}, (D("0.00"), D("0.00"))),
            ({"fee": 100, "tax": 500}, (D("1.00"), None)),  # tax above fee: dropped
            ({"fee": None}, None),
            ({"fee": -5}, None),
            ({"fee": True}, None),
            ({"fee": "abc"}, None),
            ({"fee": ""}, None),
            ({}, None),
            (None, None),
            ("x", None),
        ],
    )
    def test_parsing(self, raw, expected):
        assert fees.fee_from_entity(raw) == expected

    def test_cod_qr_fields(self):
        assert _fee_fields({"fee": 200, "tax": 30}) == {
            "gateway_fee": D("2.00"),
            "gateway_fee_tax": D("0.30"),
        }
        assert _fee_fields({}) == {}


class TestCapturePaths:
    def test_webhook_capture_stores_fee(self, checkout, shop):
        """P8-TC-PL-10: the `payment.captured` entity's fee and tax are stored on the Payment;
        the amount and status are as before."""
        _placement, order = online_order(checkout, shop)
        event = captured_event(order, "pay_FeeHook00000001", fee=1316, tax=200)
        payment_services.handle_webhook("evt_fee_1", event)
        payment = Payment.objects.get(gateway_payment_id="pay_FeeHook00000001")
        assert (payment.status, payment.amount) == ("CAPTURED", order.grand_total)
        assert (payment.gateway_fee, payment.gateway_fee_tax) == (D("13.16"), D("2.00"))
        order.refresh_from_db()
        assert order.status == "PLACED"

    def test_verify_first_then_webhook_fills_the_fee(self, checkout, shop):
        """P8-TC-PL-10: verify records the capture without a fee; the later webhook (a no-op
        for the order) still stores the fee, once."""
        placement, order = online_order(checkout, shop)
        event = captured_event(order, "pay_FeeVerify000001", fee=1316, tax=200)
        checkout.verify(placement, payment_id="pay_FeeVerify000001")
        payment = Payment.objects.get(gateway_payment_id="pay_FeeVerify000001")
        assert payment.gateway_fee is None
        payment_services.handle_webhook("evt_fee_2", event)
        payment.refresh_from_db()
        assert (payment.gateway_fee, payment.gateway_fee_tax) == (D("13.16"), D("2.00"))
        assert fees.store_fee(payment.pk, {"fee": 9999}) is False  # never overwritten

    def test_verify_queues_a_fee_lookup(
        self, checkout, shop, monkeypatch, django_capture_on_commit_callbacks
    ):
        """P8-TC-PL-11: after a verify the task asks the gateway for the payment's fee."""
        asked = []

        def fetch(self, payment_id):
            asked.append(payment_id)
            return GatewayPayment(
                id=payment_id,
                order_id="",
                amount_paise=1,
                status="captured",
                raw={"fee": 700, "tax": 107},
            )

        monkeypatch.setattr(gateways.FakeRazorpayGateway, "fetch_payment", fetch)
        placement, _order = online_order(checkout, shop)
        with django_capture_on_commit_callbacks(execute=True):
            checkout.verify(placement, payment_id="pay_FeeLookup00001")
        payment = Payment.objects.get(gateway_payment_id="pay_FeeLookup00001")
        assert asked == ["pay_FeeLookup00001"]
        assert (payment.gateway_fee, payment.gateway_fee_tax) == (D("7.00"), D("1.07"))
        # Idempotent: a payment with a fee is skipped without asking again.
        assert record_gateway_fee.apply(args=[payment.pk]).get() == "skipped"
        assert asked == ["pay_FeeLookup00001"]

    def test_lookup_outcomes(self, checkout, shop, monkeypatch):
        """P8-TC-PL-11: no fee yet ("missing"), gateway down ("error", logged, no retry),
        unknown payment ("skipped"); the fake gateway reports no fee."""
        placement, _order = online_order(checkout, shop)
        checkout.verify(placement, payment_id="pay_FeeOutcome0001")
        payment = Payment.objects.get(gateway_payment_id="pay_FeeOutcome0001")
        assert fees.record_gateway_fee(payment.pk) == "missing"  # the real fake: no fee
        assert fees.record_gateway_fee(0) == "skipped"

        def down(self, payment_id):
            raise GatewayUnavailable("down")

        monkeypatch.setattr(gateways.FakeRazorpayGateway, "fetch_payment", down)
        assert fees.record_gateway_fee(payment.pk) == "error"
        payment.refresh_from_db()
        assert payment.gateway_fee is None

    def test_cod_and_created_payments_need_no_lookup(self):
        assert not fees.needs_fee_lookup(Payment(gateway="COD", status="CAPTURED"))
        assert not fees.needs_fee_lookup(Payment(gateway="RAZORPAY", status="CREATED"))
        assert fees.needs_fee_lookup(
            Payment(gateway="RAZORPAY", status="CAPTURED", gateway_payment_id="pay_X")
        )

    def test_fake_fetch_payment(self, checkout, shop):
        placement, _order = online_order(checkout, shop)
        checkout.verify(placement, payment_id="pay_FakeFetch00001")
        found = gateways.FakeRazorpayGateway().fetch_payment("pay_FakeFetch00001")
        assert (found.status, found.raw) == ("captured", {})
        with pytest.raises(gateways.PaymentGatewayRejected):
            gateways.FakeRazorpayGateway().fetch_payment("pay_Unknown000001")


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_razorpay_fetch_payment(monkeypatch, settings):
    """P8-TC-PL-11: `GET /payments/{id}`; the entity (with fee and tax) is kept in `raw`."""
    settings.RAZORPAY_KEY_ID = "rzp_test_Example0000001"
    settings.RAZORPAY_KEY_SECRET = "test-secret"
    seen = []
    body = {
        "id": "pay_A",
        "order_id": "order_X",
        "amount": 27900,
        "status": "captured",
        "method": "card",
        "fee": 659,
        "tax": 100,
    }

    def urlopen(request, timeout):
        seen.append((request.get_method(), request.full_url))
        return FakeResponse(json.dumps(body).encode())

    monkeypatch.setattr(gateways, "_open", urlopen)
    found = RazorpayGateway().fetch_payment("pay_A")
    assert seen == [("GET", "https://api.razorpay.com/v1/payments/pay_A")]
    assert (found.id, found.order_id, found.amount_paise, found.method) == (
        "pay_A",
        "order_X",
        27900,
        "card",
    )
    assert fees.fee_from_entity(found.raw) == (D("6.59"), D("1.00"))


class TestFeeTaskRetry:
    """Review fix: the task retries a few times while Razorpay has no fee yet (or is down),
    never when run eagerly, and stops after FEE_LOOKUP_RETRIES."""

    def run(self, monkeypatch, outcome, *, retries=0, eager=False):
        from apps.payments import tasks

        monkeypatch.setattr(fees, "record_gateway_fee", lambda payment_id: outcome)
        asked = []

        class Retrying(Exception):
            pass

        def retry(countdown):
            asked.append(countdown)
            return Retrying()

        monkeypatch.setattr(tasks.record_gateway_fee, "retry", retry)
        tasks.record_gateway_fee.push_request(retries=retries, is_eager=eager)
        try:
            try:
                return tasks.record_gateway_fee.run(1), asked
            except Retrying:
                return "retrying", asked
        finally:
            tasks.record_gateway_fee.pop_request()

    @pytest.mark.parametrize("outcome", ["missing", "error"])
    def test_retries_with_growing_delay(self, monkeypatch, outcome):
        assert self.run(monkeypatch, outcome) == ("retrying", [60])
        assert self.run(monkeypatch, outcome, retries=2) == ("retrying", [180])

    def test_gives_up_after_the_last_retry(self, monkeypatch):
        assert self.run(monkeypatch, "missing", retries=3) == ("missing", [])

    @pytest.mark.parametrize("outcome", ["stored", "skipped"])
    def test_done_outcomes_are_not_retried(self, monkeypatch, outcome):
        assert self.run(monkeypatch, outcome) == (outcome, [])

    def test_eager_runs_never_retry(self, monkeypatch):
        assert self.run(monkeypatch, "missing", eager=True) == ("missing", [])
