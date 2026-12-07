"""Order domain events (06 §1.2, 08 §9). Services call `emit()` inside their transaction; the
handler (`apps.orders.tasks.order_event`) runs after commit as an idempotent Celery task, so a
rolled-back change never notifies anyone.

The handler logs every event (the OPS_ALERTS at ERROR) and then:
- fans it out to the sockets (`apps.realtime.tasks.publish_order_event`: customer, live board)
  and to the customer notification (`apps.notifications.tasks.notify_order_event`), each its own
  retried task, so one failing never holds back the other;
- PLACED: schedules the store's auto-accept (when the store has it on) and the acceptance SLA
  check;
- the DISPATCH_TRIGGER event (ACCEPTED by default, or PLACED): starts rider dispatch;
- PACKED: tells the assigned rider the order is ready;
- DELIVERED: queues the customer's referral reward (`referrals.reward_referral`, 2026-11-13).
The T9 push and SMS (with the delivery OTP) and "rider arrived" go through `apps.delivery.hooks`.
"""

from django.db import transaction

PLACED = "order.placed"  # T2/T3: the store should start
PAYMENT_PENDING = "order.payment_pending"  # T1
PAYMENT_FAILED = "order.payment_failed"  # T4
CANCELLED = "order.cancelled"  # T5, T11, T12
# Phase 4 (08 §9)
ACCEPTED = "order.accepted"  # T6: customer "Order confirmed"; dispatch if DISPATCH_TRIGGER
PACKING = "order.packing"  # T7: customer label only
PACKED = "order.packed"  # T8: rider "Order ready" (Phase 5), board
ITEMS_ADJUSTED = "order.items_adjusted"  # T8a: customer push + SMS with the refund / new amount
# 08 §8 (2026-12-07): staff changed the promised time (`store_ops.set_eta`, or at accept). No
# status change: the sockets re-send `order.status` (with the new `eta_at`) and the customer
# gets a push "Delivery time updated".
ETA_CHANGED = "order.eta_changed"
ACCEPTANCE_SLA_BREACHED = "order.acceptance_sla_breached"  # ops alert, store re-alert
# Phase 5 (08 §9). The T9 push/SMS (with the OTP) and "rider arrived" go through
# apps.delivery.hooks; OUT_FOR_DELIVERY carries only the sockets (order.status, board).
OUT_FOR_DELIVERY = "order.out_for_delivery"  # T9 (BUG-0021)
DELIVERED = "order.delivered"  # T10: customer push + rating prompt, board, invoice
DELIVERY_FAILED = "order.delivery_failed"  # T13: customer push, store "expect return", ops alert
RETURNED = "order.returned"  # T14: board
LATE_CAPTURE = "payment.late_capture"  # T3a: ops alert
REFUND_FAILED = "payment.refund_failed"  # ops alert: retry with order_refunds.retry_refund()
# T-814 (DL-59): one staff member issued more than REFUND_VOLUME_ALERT_PER_HOUR refunds in an hour
# (the order is the one that crossed the line).
REFUND_VOLUME_HIGH = "payment.refund_volume_high"
OPS_ALERTS = frozenset(
    {LATE_CAPTURE, REFUND_FAILED, ACCEPTANCE_SLA_BREACHED, REFUND_VOLUME_HIGH, DELIVERY_FAILED}
)


def emit(event: str, order_id: int) -> None:
    def send() -> None:
        from apps.orders.tasks import order_event

        order_event.delay(event, order_id)

    transaction.on_commit(send)
