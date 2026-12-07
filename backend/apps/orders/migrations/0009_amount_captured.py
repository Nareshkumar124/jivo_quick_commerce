# OBS-P3-05: Order.amount_captured (all money captured against the order) bounds
# amount_refunded, so two late captures on one order can both show as refunded.
# This migration adds the field and backfills it from the CAPTURED payments; 0010 then swaps
# the constraints, in its own transaction (no ALTER TABLE after the UPDATE in one transaction).

from decimal import Decimal

from django.db import migrations, models


def backfill_amount_captured(apps, schema_editor):
    Order = apps.get_model("orders", "Order")
    Payment = apps.get_model("payments", "Payment")
    total = (
        Payment.objects.filter(order_id=models.OuterRef("pk"), status="CAPTURED")
        .order_by()
        .values("order_id")
        .annotate(total=models.Sum("amount"))
        .values("total")
    )
    has_capture = Payment.objects.filter(order_id=models.OuterRef("pk"), status="CAPTURED")
    Order.objects.filter(models.Exists(has_capture)).update(
        amount_captured=models.Subquery(total, output_field=models.DecimalField())
    )


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0008_orderitem_unit_cost"),
        ("payments", "0005_payment_gateway_fee"),
    ]

    operations = [
        migrations.AddField(
            model_name="order",
            name="amount_captured",
            field=models.DecimalField(
                db_default=Decimal("0.00"),
                decimal_places=2,
                default=Decimal("0.00"),
                help_text=(
                    "All money captured against this order (every CAPTURED payment: the sale, "
                    "late, duplicate and wrong-amount captures, COD UPI QR). Bounds "
                    "amount_refunded (OBS-P3-05); kept in step by "
                    "payments.captures.sync_amount_captured()."
                ),
                max_digits=12,
            ),
        ),
        migrations.RunPython(backfill_amount_captured, migrations.RunPython.noop),
    ]
