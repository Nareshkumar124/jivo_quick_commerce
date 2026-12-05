"""Razorpay's fee on a captured payment (ADR 0005, 08 §10). Razorpay's payment entity carries
`fee` (paise, GST included) and `tax` (paise, the GST part) once the payment is captured. They are
copied onto `Payment.gateway_fee` / `gateway_fee_tax` (rupees) by every capture path:
- `orders.services.capture_payment` (webhook entity, the expiry job's lookup), also when the
  verify call had already recorded the capture without them;
- `delivery.services.cod_qr.record_credit` (COD UPI QR);
- after a verify (no entity in hand): the `payments.record_gateway_fee` task (a few short
  retries while Razorpay has no fee yet).
A fee once stored is never overwritten. Nothing here changes an amount, a status or a refund."""

import logging
from decimal import Decimal

from apps.payments.models import Gateway, Payment, PaymentAttemptStatus

logger = logging.getLogger(__name__)

FEE_GATEWAYS = (Gateway.RAZORPAY, Gateway.RAZORPAY_QR)


def _rupees(paise) -> Decimal | None:
    if isinstance(paise, bool) or not isinstance(paise, int | str) or paise == "":
        return None
    try:
        value = int(paise)
    except ValueError:
        return None
    if value < 0:
        return None
    return (Decimal(value) / 100).quantize(Decimal("0.01"))


def fee_from_entity(raw) -> tuple[Decimal, Decimal | None] | None:
    """(fee, tax) in rupees from a Razorpay payment entity, or None when it has no usable fee.
    A tax above the fee (never seen) is dropped rather than stored."""
    if not isinstance(raw, dict):
        return None
    fee = _rupees(raw.get("fee"))
    if fee is None:
        return None
    tax = _rupees(raw.get("tax"))
    if tax is not None and tax > fee:
        logger.warning("Razorpay tax %s above fee %s ignored", tax, fee)
        tax = None
    return fee, tax


def apply_fee(payment: Payment, raw) -> bool:
    """Set the fee fields on an unsaved/unsaved-changes `payment` from `raw` when it has none
    yet. Returns True when it set them (the caller saves)."""
    if payment.gateway_fee is not None:
        return False
    found = fee_from_entity(raw)
    if found is None:
        return False
    payment.gateway_fee, payment.gateway_fee_tax = found
    return True


def store_fee(payment_id: int, raw) -> bool:
    """Save the fee from `raw` on a stored payment that has none yet (idempotent)."""
    found = fee_from_entity(raw)
    if found is None:
        return False
    return bool(
        Payment.objects.filter(pk=payment_id, gateway_fee__isnull=True).update(
            gateway_fee=found[0], gateway_fee_tax=found[1]
        )
    )


def needs_fee_lookup(payment: Payment) -> bool:
    return (
        payment.gateway == Gateway.RAZORPAY
        and payment.status == PaymentAttemptStatus.CAPTURED
        and payment.gateway_fee is None
        and bool(payment.gateway_payment_id)
    )


def queue_fee_lookup(payment: Payment) -> None:
    """After commit, ask the gateway for the fee of a capture recorded without it (verify)."""
    if not needs_fee_lookup(payment):
        return
    from django.db import transaction

    payment_id = payment.pk

    def queue():
        from apps.payments.tasks import record_gateway_fee

        record_gateway_fee.delay(payment_id)

    transaction.on_commit(queue)


def record_gateway_fee(payment_id: int) -> str:
    """The `payments.record_gateway_fee` task body: "stored", "skipped" (already known, not a
    Razorpay capture or gone), "missing" (the gateway has no fee yet) or "error" (gateway down:
    logged; the `payment.captured` webhook still brings the fee)."""
    from apps.payments.gateways import PaymentGatewayError, get_gateway

    payment = Payment.objects.filter(pk=payment_id).first()
    if payment is None or not needs_fee_lookup(payment):
        return "skipped"
    try:
        found = get_gateway().fetch_payment(payment.gateway_payment_id)
    except PaymentGatewayError as exc:
        logger.warning("Fee lookup for payment %s failed: %s", payment_id, exc)
        return "error"
    return "stored" if store_fee(payment.pk, found.raw) else "missing"
