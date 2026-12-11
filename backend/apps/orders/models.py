"""Orders (07 §2.6, 08). Status changes only through `apps.orders.services.transition()`
(Phase 3 R2b), which validates the 08 §2 table, sets the timestamp and writes one append-only
`OrderStatusHistory` row.

Money is a snapshot of `cart.services.compute_bill()` at placement. Database check constraints
keep the 08 §6.2 identities, so a row can never hold an inconsistent bill:
`grand_total = item_total - coupon_discount + delivery_fee + small_cart_fee + handling_fee + tip`
and `product_discount = mrp_total - item_total`.
"""

from decimal import Decimal

from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Greatest

from apps.core.models import TimeStampedModel
from apps.orders.choices import (
    ACTIVE_STATUSES,
    ActorType,
    FreeSource,
    Fulfilment,
    OrderCancelReason,
    OrderPaymentKind,
    OrderStatus,
    PaymentMethod,
    PaymentStatus,
    RatingTarget,
    StaffPaymentMethod,
    StorePaymentMode,
)

MONEY = {"max_digits": 12, "decimal_places": 2}
BILL_FIELDS = (
    "mrp_total",
    "item_total",
    "product_discount",
    "coupon_discount",
    "delivery_fee",
    "small_cart_fee",
    "handling_fee",
    "tip",
    "grand_total",
)


def _money(**kwargs) -> models.DecimalField:
    return models.DecimalField(**MONEY, default=Decimal("0.00"), **kwargs)


class Order(TimeStampedModel):
    order_number = models.CharField(
        max_length=20, unique=True, help_text='Shown to customers, e.g. "JV-261103-000123".'
    )
    pickup_code = models.CharField(
        max_length=4,
        blank=True,
        help_text="4 characters for rider pickup; unique among the store's active orders.",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders"
    )
    store = models.ForeignKey("stores.DarkStore", on_delete=models.PROTECT, related_name="orders")
    address_snapshot = models.JSONField(
        help_text="The delivery address at order time (the Address API fields, no id)."
    )
    delivery_location = gis_models.PointField(srid=4326, help_text="The address pin (WGS84).")
    status = models.CharField(max_length=20, choices=OrderStatus.choices)
    payment_method = models.CharField(max_length=10, choices=PaymentMethod.choices)
    payment_status = models.CharField(max_length=20, choices=PaymentStatus.choices)

    # Bill snapshot (08 §6.2), from compute_bill() at placement.
    mrp_total = _money()
    item_total = _money()
    product_discount = _money()
    coupon_discount = _money()
    delivery_fee = _money()
    small_cart_fee = _money()
    handling_fee = _money()
    tip = _money()
    grand_total = _money(help_text="Amount payable.")
    amount_refunded = _money()
    amount_paid = _money(
        help_text=(
            "ONLINE: what the customer paid for this order (grand_total at capture, T3). "
            "Stays the same when T8a lowers grand_total; refunds are capped by it."
        )
    )
    amount_captured = _money(
        db_default=Decimal("0.00"),  # rows written by code without the field (rolling deploy)
        help_text=(
            "All money captured against this order (every CAPTURED payment: the sale, late, "
            "duplicate and wrong-amount captures, COD UPI QR). Bounds amount_refunded "
            "(OBS-P3-05); kept in step by payments.captures.sync_amount_captured()."
        ),
    )
    coupon = models.ForeignKey(
        "promotions.Coupon",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="orders",
    )
    coupon_code = models.CharField(max_length=30, blank=True)

    delivery_otp_hash = models.CharField(max_length=128, blank=True)
    delivery_otp_attempts = models.PositiveSmallIntegerField(default=0)
    instructions = models.JSONField(default=dict)

    payment_expires_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="PAYMENT_PENDING only: end of the online payment window (AppConfig).",
    )
    eta_at = models.DateTimeField(null=True, blank=True, help_text="Promised delivery time.")
    # One timestamp per state reached (SLA reports); set by transition().
    placed_at = models.DateTimeField(null=True, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    packing_started_at = models.DateTimeField(null=True, blank=True)
    packed_at = models.DateTimeField(null=True, blank=True)
    picked_up_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    payment_failed_at = models.DateTimeField(null=True, blank=True)
    delivery_failed_at = models.DateTimeField(null=True, blank=True)
    returned_at = models.DateTimeField(null=True, blank=True)

    cancel_reason = models.CharField(max_length=30, blank=True, choices=OrderCancelReason.choices)
    cancel_note = models.CharField(max_length=250, blank=True)
    cancelled_by_type = models.CharField(max_length=10, blank=True, choices=ActorType.choices)

    idempotency_key = models.CharField(
        max_length=64, help_text="The app's Idempotency-Key (unique per user)."
    )
    request_fingerprint = models.CharField(
        max_length=64,
        blank=True,
        help_text="Hash of the placement request; a reused key with another body is refused.",
    )
    client_app_version = models.CharField(max_length=32, blank=True)
    client_platform = models.CharField(max_length=16, blank=True)

    # Manual orders (08 §2.2, 2026-12-05).
    fulfilment = models.CharField(
        max_length=5,
        choices=Fulfilment.choices,
        default=Fulfilment.RIDER,
        db_default=Fulfilment.RIDER,
        help_text="RIDER: delivered by a rider (every app order). SELF: no rider (T15).",
    )
    created_by_staff = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="staff_created_orders",
        help_text="The staff member who placed the order from the Ops Console (T2s).",
    )
    store_payment_mode = models.CharField(
        max_length=4,
        choices=StorePaymentMode.choices,
        blank=True,
        default="",
        db_default="",
        help_text="SELF orders: how the store was paid (a record only). Empty otherwise.",
    )
    # Staff order extras (08 §2.2, owner decisions 2026-12-10). All optional: existing rows get
    # the defaults (db_default too, so a previous release can still insert during a deploy).
    pay_later = models.BooleanField(
        default=False,
        db_default=False,
        help_text="Staff chose pay later: handed over without money (payment_status "
        "PAYMENT_PENDING until marked paid). Stays true after payment.",
    )
    paid_later_at = models.DateTimeField(
        null=True, blank=True, help_text="Pay later: when staff marked the order paid."
    )
    offer_removed = models.BooleanField(
        default=False,
        db_default=False,
        help_text="Staff removed the offer: no free cartons on this order (08 §2.2).",
    )
    vehicle_number = models.CharField(max_length=20, blank=True, default="", db_default="")
    driver_name = models.CharField(max_length=100, blank=True, default="", db_default="")
    driver_phone = models.CharField(
        max_length=16, blank=True, default="", db_default="", help_text="+91XXXXXXXXXX or empty."
    )
    # Customer ledger (08 §2.2, owner decisions 2026-12-11, DL-88).
    amount_received = _money(
        db_default=Decimal("0.00"),
        help_text=(
            "Pay later: the net money staff recorded for this order (payments minus reversals "
            "and refunds, `OrderPayment`). Kept in step by orders.staff_payments only. Not "
            "`amount_paid` (ONLINE capture; it drives gateway refunds)."
        ),
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"], name="order_user_idempotency_key_unique"
            ),
            models.UniqueConstraint(
                fields=["store", "pickup_code"],
                condition=Q(status__in=sorted(ACTIVE_STATUSES)) & ~Q(pickup_code=""),
                name="order_active_pickup_code_unique",
            ),
            models.CheckConstraint(
                condition=Q(
                    **{
                        f"{field}__gte": 0
                        for field in (
                            *BILL_FIELDS,
                            "amount_refunded",
                            "amount_paid",
                            "amount_captured",
                        )
                    }
                ),
                name="order_money_not_negative",
            ),
            models.CheckConstraint(
                condition=Q(
                    grand_total=F("item_total")
                    - F("coupon_discount")
                    + F("delivery_fee")
                    + F("small_cart_fee")
                    + F("handling_fee")
                    + F("tip")
                ),
                name="order_grand_total_formula",
            ),
            models.CheckConstraint(
                condition=Q(product_discount=F("mrp_total") - F("item_total")),
                name="order_product_discount_formula",
            ),
            models.CheckConstraint(
                condition=Q(coupon_discount__lte=F("item_total")),
                name="order_coupon_within_item_total",
            ),
            # Phase 4: T8a lowers grand_total after payment, so refunds are bounded by what was
            # paid. OBS-P3-05: late captures (T3a) can exceed the sale (two late captures on one
            # order are both refunded), so the bound is all money captured, or `amount_paid`.
            models.CheckConstraint(
                condition=Q(amount_refunded__lte=Greatest(F("amount_captured"), F("amount_paid"))),
                name="order_refund_within_paid",
            ),
            # 08 §2.2: only a no-rider order records how the store was paid.
            # 08 §2.2: only a no-rider order, or a pay-later order once paid, records how the
            # store was paid.
            models.CheckConstraint(
                condition=Q(store_payment_mode="")
                | Q(fulfilment=Fulfilment.SELF)
                | Q(pay_later=True),
                name="order_store_payment_mode_self_only",
            ),
            # Pay later: only COD staff orders; PAYMENT_PENDING only on a pay-later order.
            models.CheckConstraint(
                condition=Q(pay_later=False) | Q(payment_method=PaymentMethod.COD),
                name="order_pay_later_cod_only",
            ),
            models.CheckConstraint(
                condition=~Q(payment_status=PaymentStatus.PAYMENT_PENDING) | Q(pay_later=True),
                name="order_payment_pending_pay_later_only",
            ),
            # Customer ledger (DL-88): recorded money only on pay-later orders, never negative.
            models.CheckConstraint(
                condition=~Q(payment_status=PaymentStatus.PARTIALLY_PAID) | Q(pay_later=True),
                name="order_partially_paid_pay_later_only",
            ),
            models.CheckConstraint(
                condition=Q(amount_received__gte=0) & (Q(amount_received=0) | Q(pay_later=True)),
                name="order_amount_received_pay_later_only",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "-created_at"], name="order_user_recent_idx"),
            models.Index(fields=["store", "status"], name="order_store_status_idx"),
            models.Index(fields=["status", "placed_at"], name="order_status_placed_idx"),
            models.Index(
                fields=["status", "payment_expires_at"], name="order_status_payment_exp_idx"
            ),
        ]
        permissions = [
            ("process_order", "Can accept and pack orders (packing console)"),
            ("cancel_order", "Can cancel orders as store, ops or support"),
            (
                "create_staff_order",
                "Can create orders for customers and complete no-rider orders",
            ),
            ("set_custom_price", "Can set a custom unit price on staff-made orders"),
            (
                "reverse_payment",
                "Can reverse or refund payments recorded on staff pay-later orders",
            ),
        ]

    def __str__(self) -> str:
        return self.order_number

    @property
    def is_active(self) -> bool:
        return self.status in ACTIVE_STATUSES

    @property
    def rider_collects_cash(self) -> bool:
        """The rider collects the amount at T10: COD, except a staff "pay later" order (08 §2.2:
        no COD amount, no QR, no cash ledger entry, no cash-limit check)."""
        return self.payment_method == PaymentMethod.COD and not self.pay_later


class OrderItem(TimeStampedModel):
    """An ordered variant with the names, codes and prices as they were at order time."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(
        "catalog.ProductVariant", on_delete=models.PROTECT, related_name="order_items"
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="order_items"
    )
    product_name = models.CharField(max_length=200)
    variant_name = models.CharField(max_length=100)
    sku = models.CharField(max_length=64)
    hsn_code = models.CharField(max_length=16, blank=True)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    image = models.JSONField(null=True, blank=True, help_text="The ImageSet URLs then.")
    mrp = models.DecimalField(**MONEY)
    selling_price = models.DecimalField(**MONEY)
    quantity = models.PositiveIntegerField()
    quantity_unavailable = models.PositiveIntegerField(
        default=0, help_text="Marked unavailable by the store (08 T8a, Phase 4)."
    )
    line_total = models.DecimalField(**MONEY)
    tax_amount = models.DecimalField(
        **MONEY, default=Decimal("0.00"), help_text="GST included in line_total (Phase 4)."
    )
    # ADR 0002: a free carton (₹0), from the volume offer or a reward. Not part of the bill's
    # item total; reserved and committed like paid units. `db_default` so the previous release
    # (during a deploy) can still insert lines.
    is_free = models.BooleanField(default=False, db_default=False)
    free_source = models.CharField(
        max_length=20,
        blank=True,
        default="",
        db_default="",
        choices=FreeSource.choices,
        help_text="Why the line is free (VOLUME_OFFER or REWARD); empty for a paid line.",
    )
    # ADR 0005 (08 §10): the variant's cost (excl. GST) when the order was placed, paid and free
    # lines alike; null = no cost then. Owners only: never in an API, serializer or other report.
    unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Cost of one unit (excl. GST) at placement. Empty: no cost was known.",
    )
    # 08 §2.2 custom unit price (staff orders, 2026-12-10): `selling_price` is the custom price;
    # `default_price` the price the line would have had (store price after tiers).
    price_overridden = models.BooleanField(default=False, db_default=False)
    default_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Custom-priced lines: the normal unit price then. Empty otherwise.",
    )

    class Meta:
        ordering = ["id"]
        constraints = [
            # One paid line per variant, plus at most one free line per variant and source.
            models.UniqueConstraint(
                fields=["order", "variant", "free_source"], name="orderitem_unique_variant_source"
            ),
            models.CheckConstraint(
                condition=(Q(is_free=False) & Q(free_source=""))
                | (Q(is_free=True) & ~Q(free_source="") & Q(selling_price=0) & Q(line_total=0)),
                name="orderitem_free_line_consistent",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=1), name="orderitem_quantity_positive"
            ),
            models.CheckConstraint(
                condition=Q(quantity_unavailable__lte=F("quantity")),
                name="orderitem_unavailable_within_quantity",
            ),
            models.CheckConstraint(
                condition=Q(mrp__gte=0) & Q(selling_price__gte=0) & Q(line_total__gte=0),
                name="orderitem_money_not_negative",
            ),
            models.CheckConstraint(
                condition=Q(price_overridden=False)
                | (
                    Q(is_free=False)
                    & Q(default_price__isnull=False)
                    & Q(selling_price__lte=F("mrp"))
                ),
                name="orderitem_custom_price_consistent",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.quantity} x {self.sku}"


class OrderStatusHistoryQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError("Order status history is append-only.")

    def delete(self):
        raise ValidationError("Order status history is append-only.")


class OrderStatusHistory(models.Model):
    """Append-only: one row per order state change (and one for the order's creation)."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="status_history")
    from_status = models.CharField(
        max_length=20, blank=True, choices=OrderStatus.choices, help_text='"" at creation.'
    )
    to_status = models.CharField(max_length=20, choices=OrderStatus.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_status_changes",
    )
    actor_type = models.CharField(max_length=10, choices=ActorType.choices)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = OrderStatusHistoryQuerySet.as_manager()

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name_plural = "order status history"
        indexes = [models.Index(fields=["order", "created_at"], name="orderhistory_order_idx")]

    def __str__(self) -> str:
        return f"{self.order_id}: {self.from_status or 'new'} -> {self.to_status}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValidationError("Order status history is append-only.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Order status history is append-only.")


def invoice_upload_to(instance, filename: str) -> str:
    return f"invoices/{instance.order.store_id}/{instance.invoice_number.replace('/', '-')}.pdf"


class Invoice(TimeStampedModel):
    """The GST tax invoice of a delivered order (07 §2.6, 09 §4). Amounts are GST-inclusive
    splits of the order's final bill. `is_placeholder` marks invoices made with the placeholder
    seller GST data of settings (D-12 not decided): never a valid tax invoice."""

    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="invoice")
    invoice_number = models.CharField(max_length=40, unique=True)
    issued_at = models.DateTimeField()
    seller_gstin = models.CharField(max_length=15)
    is_placeholder = models.BooleanField(default=True)
    taxable_value = models.DecimalField(**MONEY)
    cgst = models.DecimalField(**MONEY)
    sgst = models.DecimalField(**MONEY)
    igst = models.DecimalField(**MONEY)
    total = models.DecimalField(**MONEY)
    pdf = models.FileField(upload_to=invoice_upload_to, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(total=F("taxable_value") + F("cgst") + F("sgst") + F("igst")),
                name="invoice_total_formula",
            ),
        ]

    def __str__(self) -> str:
        return self.invoice_number


class InvoiceSequence(models.Model):
    """The next invoice number per store and financial year (07 §2.6: `DEL01/26-27/000123`)."""

    store = models.ForeignKey("stores.DarkStore", on_delete=models.PROTECT)
    financial_year = models.CharField(max_length=5, help_text='e.g. "26-27".')
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["store", "financial_year"], name="invoicesequence_unique"
            )
        ]

    def __str__(self) -> str:
        return f"{self.store_id} {self.financial_year}: {self.last_number}"


class Rating(TimeStampedModel):
    """A customer's rating of a delivered order (07 §2.6, 06 §2.6 `POST /orders/{id}/rating/`,
    Phase 7): one ORDER row and, when the rider was rated, one RIDER row. Written once (not
    editable); only through `apps.orders.ratings.rate_order`. `comment` is personal data: never
    logged or audited."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="ratings")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ratings"
    )
    target = models.CharField(max_length=5, choices=RatingTarget.choices)
    rider = models.ForeignKey(
        "delivery.Rider",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ratings",
        help_text="The rider who delivered the order (RIDER ratings only).",
    )
    stars = models.PositiveSmallIntegerField()
    tags = models.JSONField(default=list, blank=True)
    comment = models.TextField(max_length=500, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["order", "target"], name="rating_unique_order_target"),
            models.CheckConstraint(
                condition=Q(stars__gte=1) & Q(stars__lte=5), name="rating_stars_1_to_5"
            ),
            models.CheckConstraint(
                condition=Q(target=RatingTarget.ORDER, rider__isnull=True)
                | Q(target=RatingTarget.RIDER, rider__isnull=False),
                name="rating_rider_iff_rider_target",
            ),
        ]
        indexes = [
            models.Index(fields=["rider", "-created_at"], name="rating_rider_created"),
            models.Index(fields=["target", "stars", "-created_at"], name="rating_target_stars"),
        ]

    def __str__(self) -> str:
        return f"{self.target} rating {self.stars} for order {self.order_id}"


# --------------------------------------------------------------------------- customer ledger


class StaffCustomer(TimeStampedModel):
    """A saved customer in a store's customer book (08 §2.2, owner decisions 2026-12-11,
    DL-88): staff orders pick it instead of typing the phone and name. The identity is the
    customer `User` (found or created by phone, like every staff order); this row holds the
    store's own details. One row per (store, customer), so never two for one phone. Written
    only by `orders.customer_book`."""

    store = models.ForeignKey(
        "stores.DarkStore", on_delete=models.PROTECT, related_name="staff_customers"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="staff_customer_entries"
    )
    name = models.CharField(max_length=120, help_text="The name staff know the customer by.")
    business_name = models.CharField(max_length=120, blank=True)
    gstin = models.CharField(max_length=15, blank=True)
    email = models.EmailField(blank=True)
    default_address = models.ForeignKey(
        "accounts.Address",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text="Reused by rider staff orders when no address is chosen.",
    )
    notes = models.TextField(max_length=1000, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(fields=["store", "user"], name="staffcustomer_store_user"),
        ]
        indexes = [
            models.Index(fields=["store", "is_active", "name"], name="staffcustomer_store_name"),
        ]

    def __str__(self) -> str:
        return f"Saved customer {self.pk}"

    @property
    def phone(self) -> str:
        return self.user.phone or ""


class AppendOnlyError(Exception):
    pass


class OrderPayment(models.Model):
    """Money staff recorded against one pay-later order (08 §2.2, DL-88). Append-only: a
    mistake is corrected with a REVERSAL row, money given back with a REFUND row; rows are
    never changed or deleted. `Order.amount_received` = PAYMENT - REVERSAL - REFUND. Written
    only by `orders.staff_payments`."""

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="staff_payments")
    kind = models.CharField(max_length=8, choices=OrderPaymentKind.choices)
    amount = models.DecimalField(**MONEY)
    method = models.CharField(max_length=13, choices=StaffPaymentMethod.choices)
    reference = models.CharField(
        max_length=64, blank=True, help_text="UTR, UPI reference or cheque number."
    )
    note = models.CharField(max_length=250, blank=True, help_text="Reversal/refund: the reason.")
    paid_at = models.DateTimeField(help_text="When the money was received or handed back.")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    reversal_of = models.OneToOneField(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reversed_by",
        help_text="REVERSAL: the payment it cancels (at most one reversal per payment).",
    )
    client_token = models.CharField(
        max_length=64, blank=True, help_text="The form's one-time token (double-submit guard)."
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["paid_at", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="orderpayment_amount_positive"),
            models.CheckConstraint(
                condition=Q(kind=OrderPaymentKind.REVERSAL, reversal_of__isnull=False)
                | (~Q(kind=OrderPaymentKind.REVERSAL) & Q(reversal_of__isnull=True)),
                name="orderpayment_reversal_points_at_payment",
            ),
            models.UniqueConstraint(
                fields=["order", "client_token"],
                condition=~Q(client_token=""),
                name="orderpayment_order_client_token",
            ),
        ]
        indexes = [models.Index(fields=["order", "paid_at"], name="orderpayment_order_paid")]

    def __str__(self) -> str:
        return f"{self.kind} {self.amount} on order {self.order_id}"

    def save(self, *args, **kwargs) -> None:
        if not self._state.adding:
            raise AppendOnlyError("OrderPayment rows are append-only.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AppendOnlyError("OrderPayment rows are append-only.")

    @property
    def signed_amount(self) -> Decimal:
        """+ for money received, - for a reversal or refund."""
        return self.amount if self.kind == OrderPaymentKind.PAYMENT else -self.amount
