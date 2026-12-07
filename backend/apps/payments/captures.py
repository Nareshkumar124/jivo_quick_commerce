"""`Order.amount_captured` (OBS-P3-05): all money captured against an order.

`amount_paid` is only the sale capture (T3). Late captures (T3a), duplicate and wrong-amount
captures and COD UPI QR payments are captured money too, and each is refunded in full, so the
order's `amount_refunded` may exceed `amount_paid` (two ₹558 late captures on a cancelled order
refund ₹1,116). `amount_captured` is the bound for that (`order_refund_within_paid`).

It is recomputed from the CAPTURED `Payment` rows (never incremented), so calling it twice, or
after a repeated webhook, is harmless. Called wherever a capture is recorded
(`orders.services._record_capture`: verify, webhook, expiry lookup, late capture; COD UPI QR
credits) and by `order_refunds.settle()` before it bounds `amount_refunded`. The caller holds
the order row lock.
"""

from decimal import Decimal

from django.db.models import Sum

from apps.payments.models import Payment, PaymentAttemptStatus

ZERO = Decimal("0.00")


def captured_total(order_id: int) -> Decimal:
    total = Payment.objects.filter(
        order_id=order_id, status=PaymentAttemptStatus.CAPTURED
    ).aggregate(total=Sum("amount"))["total"]
    return total if total is not None else ZERO


def sync_amount_captured(order) -> Decimal:
    """Set `order.amount_captured` from its CAPTURED payments (saved only when it changed) and
    return it."""
    total = captured_total(order.pk)
    if order.amount_captured != total:
        order.amount_captured = total
        order.save(update_fields=["amount_captured", "updated_at"])
    return total
