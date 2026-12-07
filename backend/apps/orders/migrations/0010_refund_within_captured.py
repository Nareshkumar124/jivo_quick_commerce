# OBS-P3-05: amount_refunded is bounded by max(amount_captured, amount_paid) (was
# max(amount_paid, grand_total)); amount_captured must not be negative. Runs after the 0009
# backfill, so existing rows are checked against their real captured totals.

import django.db.models.functions.comparison
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0009_amount_captured"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="order",
            name="order_money_not_negative",
        ),
        migrations.RemoveConstraint(
            model_name="order",
            name="order_refund_within_paid",
        ),
        migrations.AddConstraint(
            model_name="order",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("amount_captured__gte", 0),
                    ("amount_paid__gte", 0),
                    ("amount_refunded__gte", 0),
                    ("coupon_discount__gte", 0),
                    ("delivery_fee__gte", 0),
                    ("grand_total__gte", 0),
                    ("handling_fee__gte", 0),
                    ("item_total__gte", 0),
                    ("mrp_total__gte", 0),
                    ("product_discount__gte", 0),
                    ("small_cart_fee__gte", 0),
                    ("tip__gte", 0),
                ),
                name="order_money_not_negative",
            ),
        ),
        migrations.AddConstraint(
            model_name="order",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    (
                        "amount_refunded__lte",
                        django.db.models.functions.comparison.Greatest(
                            models.F("amount_captured"), models.F("amount_paid")
                        ),
                    )
                ),
                name="order_refund_within_paid",
            ),
        ),
    ]
