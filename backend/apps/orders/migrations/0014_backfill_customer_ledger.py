"""Customer ledger (DL-88) backfill, idempotent:

1. Every pay-later order already marked paid (COD_COLLECTED) before the ledger existed gets one
   synthetic PAYMENT of its `grand_total` (method = its `store_payment_mode`, else CASH; paid at
   `paid_later_at`, else `delivered_at`, else `updated_at`; client token `backfill`) and
   `amount_received = grand_total`, so its ledger balances. Skipped when it already has
   payments or the bill is ₹0.
2. Every customer with a staff-made order gets a saved-customer entry in that store (the name
   from the newest order's address snapshot, else the account name), like the auto-save of new
   staff orders. Existing entries are left alone; staff accounts are skipped.
"""

from django.db import migrations

BACKFILL_TOKEN = "backfill"
BACKFILL_NOTE = "Recorded before the customer ledger (backfill)."


def backfill_payments(apps, schema_editor):
    Order = apps.get_model("orders", "Order")
    OrderPayment = apps.get_model("orders", "OrderPayment")
    paid = Order.objects.filter(
        pay_later=True, payment_status="COD_COLLECTED", amount_received=0, grand_total__gt=0
    ).exclude(staff_payments__isnull=False)
    for order in paid.iterator():
        OrderPayment.objects.create(
            order=order,
            kind="PAYMENT",
            amount=order.grand_total,
            method=order.store_payment_mode or "CASH",
            note=BACKFILL_NOTE,
            paid_at=order.paid_later_at or order.delivered_at or order.updated_at,
            client_token=BACKFILL_TOKEN,
        )
        Order.objects.filter(pk=order.pk).update(amount_received=order.grand_total)


def backfill_customers(apps, schema_editor):
    Order = apps.get_model("orders", "Order")
    StaffCustomer = apps.get_model("orders", "StaffCustomer")
    seen = set(StaffCustomer.objects.values_list("store_id", "user_id"))
    orders = (
        Order.objects.filter(created_by_staff__isnull=False, user__is_staff=False)
        .select_related("user")
        .order_by("-created_at", "-id")
    )
    for order in orders.iterator():
        key = (order.store_id, order.user_id)
        if key in seen:
            continue
        seen.add(key)
        snapshot = order.address_snapshot or {}
        name = " ".join(str(snapshot.get("receiver_name") or order.user.name or "").split())
        StaffCustomer.objects.create(
            store_id=order.store_id,
            user_id=order.user_id,
            name=(name or order.user.phone or "Customer")[:120],
            created_by_id=order.created_by_staff_id,
        )


class Migration(migrations.Migration):
    dependencies = [("orders", "0013_customer_ledger")]

    operations = [
        migrations.RunPython(backfill_payments, migrations.RunPython.noop),
        migrations.RunPython(backfill_customers, migrations.RunPython.noop),
    ]
