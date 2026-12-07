"""Promised delivery time (08 §8, owner request 2026-12-07): every order is promised placement +
`AppConfig.delivery_promise_minutes` (default 24 hours); store staff may move it earlier or later
before rider pickup (`store_ops.set_eta`, or `accept_order(eta_at=...)`), and the customer gets
the socket update and a push. Backend-only test ids P8-ETA-nn (QA owns the `P8-TC` ids)."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from freezegun import freeze_time

from apps.accounts import roles
from apps.accounts.models import Device
from apps.accounts.tests.factories import StaffUserFactory
from apps.cms.models import AppConfig
from apps.core.exceptions import ApiError
from apps.core.models import AuditLog
from apps.notifications import push
from apps.notifications import services as notifications
from apps.orders import events, services, store_ops
from apps.orders.choices import Fulfilment, OrderStatus
from apps.orders.models import Order
from apps.orders.tests.factories import OrderFactory
from apps.realtime import services as realtime
from apps.realtime.groups import order_group
from apps.stores.services import delivery_promise_text, grant_store_access
from apps.stores.tests.factories import DarkStoreFactory

pytestmark = pytest.mark.django_db

DAY = timedelta(hours=24)


@pytest.fixture
def make_staff():
    def make(role, *stores):
        user = StaffUserFactory()
        user.groups.add(Group.objects.get(name=role))
        for store in stores:
            grant_store_access(user, store)
        return user

    return make


@pytest.fixture
def staff(make_staff, shop):
    return make_staff(roles.STORE_STAFF, shop.store_model)


@pytest.fixture
def promise_minutes():
    def set_minutes(minutes):
        config = AppConfig.load()
        config.delivery_promise_minutes = minutes
        config.save()  # the save signal drops the cached snapshot

    return set_minutes


def place(checkout, shop, method="COD") -> Order:
    checkout.fill((shop.canola_1l, 1))
    placement = checkout.place(method)
    if method == "ONLINE":
        checkout.verify(placement)
    return Order.objects.get(pk=placement["order"]["id"])


def device(user):
    return Device.objects.create(
        user=user,
        app="customer",
        platform="android",
        fcm_token=f"fcm-{user.pk}",
        app_version="1.0.0",
        last_seen_at=timezone.now(),
    )


# --------------------------------------------------------------------------- placement


class TestPlacementPromise:
    def test_default_is_24_hours(self):
        """P8-ETA-01: the setting defaults to 1440 minutes."""
        assert AppConfig.load().delivery_promise_minutes == 1440

    def test_cod_order(self, checkout, shop):
        """P8-ETA-02: T2 (COD): eta_at = placed_at + 24 h."""
        order = place(checkout, shop)
        assert order.eta_at == order.placed_at + DAY

    def test_online_order_at_capture(self, checkout, shop):
        """P8-ETA-03: T1 has no promise; T3 (capture) sets placed_at + 24 h."""
        order = place(checkout, shop, "ONLINE")
        assert order.status == OrderStatus.PLACED
        assert order.eta_at == order.placed_at + DAY

    def test_staff_order(self, make_staff, shop):
        """P8-ETA-04: T2s (manual order) gets the same promise."""
        manager = make_staff(roles.STORE_MANAGER, shop.store_model)
        placement = services.place_staff_order(
            manager,
            shop.store_model,
            customer_phone="+919812345678",
            customer_name="Ravi Kumar",
            lines=[{"variant_id": shop.canola_1l.pk, "quantity": 1}],
            fulfilment=Fulfilment.SELF,
            payment_mode="CASH",
        )
        order = placement.order
        assert order.eta_at == order.placed_at + DAY

    def test_admin_setting_applies_to_new_orders(self, checkout, shop, promise_minutes):
        """P8-ETA-05: a changed setting applies to orders placed after it."""
        promise_minutes(90)
        order = place(checkout, shop)
        assert order.eta_at == order.placed_at + timedelta(minutes=90)

    def test_promised_eta_at(self, promise_minutes):
        now = timezone.now()
        assert services.default_eta_at(now) == now + DAY
        promise_minutes(45)
        assert services.default_eta_at(now) == now + timedelta(minutes=45)


# --------------------------------------------------------------------------- serviceability


class TestServiceabilityPromise:
    @pytest.mark.parametrize(
        ("minutes", "text"),
        [
            (45, "Delivery in 45 mins"),
            (60, "Delivery in 1 hour"),
            (90, "Delivery in 1 hour 30 mins"),
            (1440, "Delivery in 24 hours"),
            (2880, "Delivery in 48 hours"),
            (4320, "Delivery in 3 days"),
        ],
    )
    def test_text(self, minutes, text):
        """P8-ETA-06: the home header text."""
        assert delivery_promise_text(minutes) == text

    def test_endpoint_follows_the_setting(self, api_client, promise_minutes):
        """P8-ETA-07: `GET /serviceability/` shows the configured promise (and `eta_minutes`
        carries the same minutes for older apps)."""
        from apps.stores.tests.test_services import INSIDE

        DarkStoreFactory()
        promise_minutes(120)
        body = api_client.get(
            "/api/v1/serviceability/", {"lat": INSIDE[0], "lng": INSIDE[1]}
        ).json()
        assert body["eta_minutes"] == body["delivery_promise_minutes"] == 120
        assert body["delivery_promise_text"] == "Delivery in 2 hours"


# --------------------------------------------------------------------------- set_eta


class TestSetEta:
    @pytest.mark.parametrize("steps", [0, 1, 2, 3])
    def test_allowed_before_pickup(self, checkout, shop, staff, steps):
        """P8-ETA-08: PLACED, ACCEPTED, PACKING and PACKED may change the time (earlier or
        later); audited."""
        order = place(checkout, shop)
        for action in (store_ops.accept_order, store_ops.start_packing, store_ops.mark_packed)[
            :steps
        ]:
            action(order.pk, by=staff)
        new = timezone.now() + timedelta(hours=3)
        changed = store_ops.set_eta(order.pk, eta_at=new, by=staff, reason="Rain")
        order.refresh_from_db()
        assert changed.eta_at == order.eta_at == new
        entry = AuditLog.objects.get(action="order.eta_changed", object_id=str(order.pk))
        assert entry.changes["after"] == new.isoformat()
        assert entry.changes["status"] == order.status
        assert entry.changes["reason_length"] == 4
        assert "Rain" not in str(entry.changes)  # free text never in the audit log

    def test_later_time(self, checkout, shop, staff):
        order = place(checkout, shop)
        new = order.eta_at + timedelta(hours=12)
        store_ops.set_eta(order.pk, eta_at=new, by=staff)
        order.refresh_from_db()
        assert order.eta_at == new

    @pytest.mark.parametrize(
        "status",
        [
            OrderStatus.PAYMENT_PENDING,
            OrderStatus.OUT_FOR_DELIVERY,
            OrderStatus.DELIVERED,
            OrderStatus.CANCELLED,
            OrderStatus.DELIVERY_FAILED,
        ],
    )
    def test_refused_after_pickup_or_unplaced(self, shop, staff, status):
        """P8-ETA-09: not before PLACED and not from pickup on: INVALID_STATE_TRANSITION."""
        order = OrderFactory(store=shop.store_model, status=status)
        with pytest.raises(ApiError) as caught:
            store_ops.set_eta(order.pk, eta_at=timezone.now() + DAY, by=staff)
        assert caught.value.error_code == "INVALID_STATE_TRANSITION"
        assert caught.value.details == {"status": status}

    @pytest.mark.parametrize(
        ("delta", "message"),
        [
            (timedelta(minutes=-1), store_ops.MSG_ETA_PAST),
            (timedelta(0), store_ops.MSG_ETA_PAST),
            (timedelta(days=7, minutes=1), store_ops.MSG_ETA_TOO_FAR),
        ],
    )
    def test_bad_times(self, checkout, shop, staff, delta, message):
        """P8-ETA-10: a past (or now) time, or one more than 7 days ahead, is refused."""
        order = place(checkout, shop)
        before = order.eta_at
        with pytest.raises(ValidationError) as caught:
            store_ops.set_eta(order.pk, eta_at=timezone.now() + delta, by=staff)
        assert caught.value.message_dict == {"eta_at": [message]}
        order.refresh_from_db()
        assert order.eta_at == before

    def test_naive_time_and_long_reason(self, checkout, shop, staff):
        order = place(checkout, shop)
        naive = (timezone.now() + DAY).replace(tzinfo=None)
        with pytest.raises(ValidationError) as caught:
            store_ops.set_eta(order.pk, eta_at=naive, by=staff)
        assert caught.value.message_dict == {"eta_at": [store_ops.MSG_ETA_NAIVE]}
        with pytest.raises(ValidationError) as caught:
            store_ops.set_eta(order.pk, eta_at=timezone.now() + DAY, by=staff, reason="x" * 201)
        assert "reason" in caught.value.message_dict

    def test_other_store_staff_gets_not_found(self, checkout, shop, make_staff):
        """P8-ETA-11 (IDOR): staff of another store: "Order not found.", nothing changed."""
        order = place(checkout, shop)
        other = make_staff(roles.STORE_MANAGER, DarkStoreFactory())
        with pytest.raises(ValidationError) as caught:
            store_ops.set_eta(order.pk, eta_at=timezone.now() + DAY, by=other)
        assert caught.value.messages == ["Order not found."]
        assert not AuditLog.objects.filter(action="order.eta_changed").exists()

    def test_role_without_order_processing_is_refused(self, checkout, shop, make_staff):
        """P8-ETA-12: 05 §3: only roles that may accept (ORDER_PROCESS) may change the time."""
        order = place(checkout, shop)
        support = make_staff(roles.SUPPORT)
        with pytest.raises(PermissionDenied):
            store_ops.set_eta(order.pk, eta_at=timezone.now() + DAY, by=support)

    def test_unchanged_time_is_a_no_op(
        self, checkout, shop, staff, django_capture_on_commit_callbacks
    ):
        order = place(checkout, shop)
        with django_capture_on_commit_callbacks() as callbacks:
            store_ops.set_eta(order.pk, eta_at=order.eta_at, by=staff)
        assert callbacks == []
        assert not AuditLog.objects.filter(action="order.eta_changed").exists()


# --------------------------------------------------------------------------- accept with a time


class TestAcceptWithEta:
    def test_accept_sets_the_time(self, checkout, shop, staff):
        """P8-ETA-13: the accept dialog sets the time in the same step."""
        order = place(checkout, shop)
        new = timezone.now() + timedelta(hours=6)
        store_ops.accept_order(order.pk, by=staff, eta_at=new)
        order.refresh_from_db()
        assert order.status == OrderStatus.ACCEPTED
        assert order.eta_at == new
        assert AuditLog.objects.filter(action="order.eta_changed").count() == 1

    def test_accept_without_a_time_keeps_the_promise(self, checkout, shop, staff):
        order = place(checkout, shop)
        before = order.eta_at
        store_ops.accept_order(order.pk, by=staff)
        order.refresh_from_db()
        assert order.eta_at == before
        assert not AuditLog.objects.filter(action="order.eta_changed").exists()

    def test_bad_time_accepts_nothing(self, checkout, shop, staff):
        order = place(checkout, shop)
        with pytest.raises(ValidationError):
            store_ops.accept_order(order.pk, by=staff, eta_at=timezone.now() - DAY)
        order.refresh_from_db()
        assert order.status == OrderStatus.PLACED

    def test_accept_with_time_on_accepted_order_is_a_state_error(self, checkout, shop, staff):
        order = place(checkout, shop)
        store_ops.accept_order(order.pk, by=staff)
        with pytest.raises(ApiError) as caught:
            store_ops.accept_order(order.pk, by=staff, eta_at=timezone.now() - DAY)
        assert caught.value.error_code == "INVALID_STATE_TRANSITION"


# --------------------------------------------------------------------------- side effects


class TestEtaChangedSideEffects:
    def test_event_socket_and_push(
        self, checkout, shop, staff, monkeypatch, django_capture_on_commit_callbacks
    ):
        """P8-ETA-14: after commit: `order.status` with the new eta_at on the order socket and
        a customer push "Delivery time updated" (eager Celery in tests)."""
        sent = []
        monkeypatch.setattr(realtime, "send_now", lambda groups, body: sent.append((groups, body)))
        order = place(checkout, shop)
        device(order.user)
        push.outbox.clear()
        sent.clear()
        new = timezone.now() + timedelta(hours=5)
        with django_capture_on_commit_callbacks(execute=True):
            store_ops.set_eta(order.pk, eta_at=new, by=staff)
        statuses = [
            body
            for groups, body in sent
            if order_group(order.pk) in groups and body["type"] == "order.status"
        ]
        assert statuses[-1]["data"]["eta_at"] == realtime.iso(new)
        [message] = [m for m in push.outbox if m.title == "Delivery time updated"]
        assert order.order_number in message.body
        assert notifications.eta_display(new) in message.body

    def test_push_is_once_per_time(self):
        """P8-ETA-15: a retry of the same change sends one notification."""
        order = OrderFactory(status=OrderStatus.ACCEPTED, eta_at=timezone.now() + DAY)
        first = notifications.notify_order_event(events.ETA_CHANGED, order.pk)
        second = notifications.notify_order_event(events.ETA_CHANGED, order.pk)
        assert first is not None
        assert first.pk == second.pk
        assert first.title == "Delivery time updated"
        assert first.sms_status == "NONE"  # push only

    def test_no_promise_no_push(self):
        order = OrderFactory(status=OrderStatus.PAYMENT_PENDING, eta_at=None)
        assert notifications.notify_order_event(events.ETA_CHANGED, order.pk) is None

    @freeze_time("2026-12-07T06:00:00Z")  # 11:30 IST
    def test_eta_display_ist(self):
        from datetime import datetime

        today = datetime.fromisoformat("2026-12-07T09:00:00+00:00")  # 2:30 PM IST
        tomorrow = datetime.fromisoformat("2026-12-08T03:45:00+00:00")  # 9:15 AM IST
        assert notifications.eta_display(today) == "2:30 PM"
        assert notifications.eta_display(tomorrow) == "9:15 AM, 8 Dec"


def test_orders_services_set_eta_wrapper(checkout, shop, staff):
    """P8-ETA-16: `orders.services.set_eta(order, eta_at, *, by_user, reason="")` takes an
    Order or an id and applies the same rules."""
    order = place(checkout, shop)
    new = timezone.now() + timedelta(hours=2)
    assert services.set_eta(order, new, by_user=staff).eta_at == new
    newer = new + timedelta(hours=1)
    assert services.set_eta(order.pk, newer, by_user=staff, reason="x").eta_at == newer
    assert services.default_eta_at().tzinfo is not None
    assert services.promised_eta_at is services.default_eta_at
