"""Admin changelist query budgets (code audit, step 2; agent rule 9): every registered ModelAdmin.

One world is built with one row of each common model, every changelist is measured, then 20
more rows are added and every changelist must stay within its one-row count: no N+1 from
`list_display`, `__str__` or filters. One test walks the whole registry (building the world
once per model would cost minutes on the remote test DB); a failure lists every offender.

Models in `SKIPPED` need special setup and are left out (each says why).
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib import admin
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.tests.factories import SuperUserFactory, UserFactory
from apps.catalog.tests.factories import VariantFactory
from apps.core import audit
from apps.delivery.choices import OfferStatus
from apps.delivery.models import DeliveryOffer, RiderEarning
from apps.delivery.tests.factories import active_rider
from apps.inventory.tests.factories import stock
from apps.ops_console.tests.orders_support import make_order
from apps.ops_console.tests.test_dispatch import make_task
from apps.orders.choices import OrderStatus
from apps.payments.models import Payment, Refund
from apps.promotions.choices import DiscountType
from apps.promotions.models import Coupon
from apps.stores.tests.factories import DarkStoreFactory
from apps.support.models import SupportTicket

pytestmark = pytest.mark.django_db

EXTRA_ROWS = 20

# label -> why it is not measured
SKIPPED = {
    # Third-party admins (not ours; rows come from their own apps).
    "axes.AccessAttempt": "django-axes admin",
    "axes.AccessFailureLog": "django-axes admin",
    "axes.AccessLog": "django-axes admin",
    "django_celery_beat.ClockedSchedule": "django-celery-beat admin",
    "django_celery_beat.CrontabSchedule": "django-celery-beat admin",
    "django_celery_beat.IntervalSchedule": "django-celery-beat admin",
    "django_celery_beat.PeriodicTask": "django-celery-beat admin",
    "django_celery_beat.SolarSchedule": "django-celery-beat admin",
    "token_blacklist.BlacklistedToken": "simplejwt admin",
    "token_blacklist.OutstandingToken": "simplejwt admin",
    # Singletons: the changelist redirects to the one row's change page.
    "cms.AppConfig": "singleton (changelist redirects to the change page)",
    "referrals.ReferralSettings": "singleton (changelist redirects to the change page)",
}


def _registered():
    return sorted(
        (model for model in admin.site._registry if model._meta.label not in SKIPPED),
        key=lambda model: model._meta.label,
    )


def _add_rows(count: int, start: int, superuser) -> None:
    """`count` rows of the common models: stores, sizes, stock, orders with a line, payments,
    refunds, riders, tasks, offers, earnings, coupons, tickets, audit entries, customers."""
    now = timezone.now()
    for index in range(start, start + count):
        store = DarkStoreFactory()
        stock(store, VariantFactory(), 5)
        order = make_order(store, OrderStatus.ACCEPTED)
        payment = Payment.objects.create(
            order=order,
            gateway="RAZORPAY",
            gateway_order_id=f"order_cl{index:05d}",
            gateway_payment_id=f"pay_cl{index:05d}",
            amount=order.grand_total,
            status="CAPTURED",
            captured_at=now,
        )
        Refund.objects.create(
            payment=payment,
            order=order,
            amount=Decimal("1.00"),
            reason="Budget test",
            idempotency_key=f"cl:{index}",
        )
        rider = active_rider(preferred_store=store)
        task = make_task(order)
        DeliveryOffer.objects.create(
            task=task,
            rider=rider,
            status=OfferStatus.PENDING,
            offered_at=now,
            expires_at=now + timedelta(seconds=30),
        )
        RiderEarning.objects.create(
            rider=rider, type="INCENTIVE", amount=Decimal("10.00"), earned_at=now
        )
        Coupon.objects.create(
            code=f"CL{index:05d}",
            title="Flat off",
            discount_type=DiscountType.FLAT,
            value=Decimal("10.00"),
            min_order_value=Decimal("99.00"),
        )
        SupportTicket.objects.create(
            user=order.user,
            order=order,
            category="MISSING_ITEMS",
            subject="x",
            last_activity_at=now,
        )
        UserFactory()
        audit.record(superuser, "budget.test", store)


def _measure(client) -> dict[str, int]:
    counts = {}
    for model in _registered():
        meta = model._meta
        url = reverse(f"admin:{meta.app_label}_{meta.model_name}_changelist")
        with CaptureQueriesContext(connection) as queries:
            response = client.get(url)
        assert response.status_code == 200, (meta.label, response.status_code)
        counts[meta.label] = len(queries)
    return counts


def test_every_changelist_stays_flat_with_more_rows(client):
    superuser = SuperUserFactory()
    client.force_login(superuser)
    _add_rows(1, 0, superuser)
    _measure(client)  # warm caches (content types, permissions, session)
    few = _measure(client)
    _add_rows(EXTRA_ROWS, 1, superuser)
    many = _measure(client)
    grown = {label: (few[label], many[label]) for label in few if many[label] > few[label]}
    assert not grown, f"changelists whose queries grow with rows (1 row, 21 rows): {grown}"
