"""Manual orders (08 §2.2, user decision 2026-12-05): a store sale (`fulfilment` SELF) never
counts toward the referral program. Test case ids P8-TC-MO-nn."""

import pytest
from django.utils import timezone

from apps.accounts.tests.factories import UserFactory
from apps.orders import tasks as order_tasks
from apps.orders.choices import Fulfilment, OrderStatus
from apps.orders.tests.factories import OrderFactory
from apps.referrals import services
from apps.referrals.choices import ReferralStatus
from apps.referrals.models import Referral

pytestmark = pytest.mark.django_db


@pytest.fixture
def referral(user) -> Referral:
    return services.apply_code(user, services.code_for(UserFactory()).code)


def delivered(user, fulfilment=Fulfilment.RIDER):
    return OrderFactory(
        user=user,
        status=OrderStatus.DELIVERED,
        delivered_at=timezone.now(),
        fulfilment=fulfilment,
    )


def test_store_sale_never_rewards_and_a_later_app_order_does(referral, user):
    """P8-TC-MO-26: a delivered SELF order leaves the referral PENDING with no reward; the
    customer's later delivered app order still rewards it."""
    store_sale = delivered(user, Fulfilment.SELF)
    assert services.reward_for_order(store_sale.pk) == "store_sale"
    referral.refresh_from_db()
    assert referral.status == ReferralStatus.PENDING
    assert referral.reward_order is None
    app_order = delivered(user)
    assert services.reward_for_order(app_order.pk) == "rewarded"
    referral.refresh_from_db()
    assert referral.status == ReferralStatus.REWARDED
    assert referral.reward_order == app_order


def test_sweep_ignores_store_sales(referral, user):
    """P8-TC-MO-27: the safety sweep's "first delivered order" skips SELF orders."""
    delivered(user, Fulfilment.SELF)
    assert services.reward_pending_referrals() == {}
    referral.refresh_from_db()
    assert referral.status == ReferralStatus.PENDING
    app_order = delivered(user)
    assert services.reward_pending_referrals() == {"rewarded": 1}
    referral.refresh_from_db()
    assert referral.reward_order == app_order


def test_delivered_event_queues_no_reward_for_a_store_sale(user, monkeypatch):
    """P8-TC-MO-28: `order.delivered` of a SELF order queues no referral task."""
    from apps.referrals import tasks as referral_tasks

    queued = []
    monkeypatch.setattr(referral_tasks.reward_referral, "delay", queued.append)
    order_tasks.queue_referral_reward(delivered(user, Fulfilment.SELF).pk)
    assert queued == []
    app_order = delivered(user)
    order_tasks.queue_referral_reward(app_order.pk)
    assert queued == [app_order.pk]
