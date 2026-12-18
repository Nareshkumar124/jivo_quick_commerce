"""No rider on an app order (08 §2.2 and T6, user decision 2026-12-18): staff accept a COD app
order "with no rider" (`store_ops.accept_order(no_rider=True)`) or switch it later
(`store_ops.set_no_rider`); the store completes it with T15. Test case ids P8-TC-NR-nn."""

from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError

from apps.accounts import roles
from apps.accounts.tests.factories import StaffUserFactory
from apps.core.exceptions import ApiError
from apps.core.models import AuditLog
from apps.delivery.choices import DeliveryTaskStatus as TS
from apps.delivery.choices import OfferStatus
from apps.delivery.models import DeliveryOffer, DeliveryTask, RiderCashLedger, RiderEarning
from apps.delivery.services import dispatch
from apps.delivery.tests.conftest import put_online
from apps.delivery.tests.factories import active_rider
from apps.inventory.models import MovementType, StockMovement, StoreInventory
from apps.orders import services, store_ops
from apps.orders.models import Order, OrderStatusHistory
from apps.stores.models import PricingConfig
from apps.stores.services import grant_store_access

pytestmark = pytest.mark.django_db

D = Decimal
TRACK = "/api/v1/orders/{}/track/"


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
def manager(make_staff, shop):
    return make_staff(roles.STORE_MANAGER, shop.store_model)


@pytest.fixture
def staff(make_staff, shop):
    """Store Staff: may accept and pack, but not place or complete staff orders."""
    return make_staff(roles.STORE_STAFF, shop.store_model)


@pytest.fixture
def rider(shop):
    return put_online(active_rider(preferred_store=shop.store_model))


def place(checkout, shop, method="COD"):
    checkout.fill((shop.canola_1l, 2))
    placement = checkout.place(method)
    if method == "ONLINE":
        checkout.verify(placement)
    return Order.objects.get(pk=placement["order"]["id"])


def inv(shop, variant) -> StoreInventory:
    return StoreInventory.objects.get(store=shop.store_model, variant=variant)


def pack(order, by, capture):
    with capture(execute=True):
        store_ops.start_packing(order.pk, by=by)
        store_ops.mark_packed(order.pk, by=by)
    order.refresh_from_db()
    return order


class TestAcceptWithNoRider:
    def test_cod_app_order_becomes_self_and_is_never_dispatched(
        self, checkout, shop, manager, rider, django_capture_on_commit_callbacks
    ):
        """P8-TC-NR-01: accept with no rider (COD): SELF, history note, audit flag, no task, no
        offer; T8 (packed) dispatches nothing; dispatch and manual assign skip it."""
        order = place(checkout, shop)
        bill = (order.grand_total, order.delivery_fee, order.handling_fee)
        with django_capture_on_commit_callbacks(execute=True):
            store_ops.accept_order(order.pk, by=manager, no_rider=True)
        order.refresh_from_db()
        assert (order.status, order.fulfilment) == ("ACCEPTED", "SELF")
        assert (order.grand_total, order.delivery_fee, order.handling_fee) == bill
        last = OrderStatusHistory.objects.filter(order=order).latest("created_at")
        assert last.note == "T6: accepted by the store (no rider)"
        log = AuditLog.objects.get(action="order.accept", object_id=str(order.pk))
        assert log.changes["no_rider"] is True
        pack(order, manager, django_capture_on_commit_callbacks)
        assert order.status == "PACKED"
        dispatch.order_packed(order.pk)
        assert dispatch.dispatch_order(order.pk) == "skipped"
        dispatch.dispatch_sweep()
        with pytest.raises(ApiError):
            dispatch.manual_assign(order.pk, rider.pk, by=manager)
        assert not DeliveryTask.objects.filter(order=order).exists()
        assert not DeliveryOffer.objects.exists()

    def test_task_and_pending_offer_are_withdrawn(
        self, checkout, shop, manager, rider, settings, django_capture_on_commit_callbacks
    ):
        """P8-TC-NR-02: dispatch at PLACED already offered the order: accepting it with no
        rider cancels the task and withdraws the pending offer."""
        settings.DISPATCH_TRIGGER = "PLACED"
        with django_capture_on_commit_callbacks(execute=True):
            order = place(checkout, shop)
        offer = DeliveryOffer.objects.get(task__order=order)
        assert offer.status == OfferStatus.PENDING
        with django_capture_on_commit_callbacks(execute=True):
            store_ops.accept_order(order.pk, by=manager, no_rider=True)
        offer.refresh_from_db()
        task = DeliveryTask.objects.get(order=order)
        assert offer.status == OfferStatus.WITHDRAWN
        assert task.status == TS.CANCELLED
        assert dispatch.dispatch_order(order.pk) == "skipped"
        task.refresh_from_db()
        assert task.status == TS.CANCELLED

    def test_prepaid_order_is_refused(self, checkout, shop, manager):
        """P8-TC-NR-03: an order paid online keeps its rider: refused, nothing changes."""
        order = place(checkout, shop, method="ONLINE")
        with pytest.raises(ValidationError, match="Paid online orders need a rider"):
            store_ops.accept_order(order.pk, by=manager, no_rider=True)
        order.refresh_from_db()
        assert (order.status, order.fulfilment) == ("PLACED", "RIDER")

    def test_permission_is_needed(self, checkout, shop, staff):
        """P8-TC-NR-04: Store Staff (no `orders.create_staff_order`) cannot accept with no rider;
        a plain accept still works for them."""
        order = place(checkout, shop)
        with pytest.raises(PermissionDenied):
            store_ops.accept_order(order.pk, by=staff, no_rider=True)
        order.refresh_from_db()
        assert (order.status, order.fulfilment) == ("PLACED", "RIDER")
        store_ops.accept_order(order.pk, by=staff)
        order.refresh_from_db()
        assert (order.status, order.fulfilment) == ("ACCEPTED", "RIDER")

    def test_only_a_placed_order(self, checkout, shop, manager):
        """P8-TC-NR-05: no_rider on an order already accepted: INVALID_STATE_TRANSITION."""
        order = place(checkout, shop)
        store_ops.accept_order(order.pk, by=manager)
        with pytest.raises(ApiError) as exc:
            store_ops.accept_order(order.pk, by=manager, no_rider=True)
        assert exc.value.error_code == "INVALID_STATE_TRANSITION"

    def test_default_accept_is_unchanged(
        self, checkout, shop, manager, rider, django_capture_on_commit_callbacks
    ):
        """P8-TC-NR-06: without no_rider: RIDER, the usual note, dispatch offers the rider."""
        order = place(checkout, shop)
        with django_capture_on_commit_callbacks(execute=True):
            store_ops.accept_order(order.pk, by=manager)
        order.refresh_from_db()
        assert order.fulfilment == "RIDER"
        last = OrderStatusHistory.objects.filter(order=order).latest("created_at")
        assert last.note == "T6: accepted by the store"
        log = AuditLog.objects.get(action="order.accept", object_id=str(order.pk))
        assert "no_rider" not in log.changes
        assert DeliveryTask.objects.get(order=order).status == TS.OFFERED


class TestCompleteAppOrderAtStore:
    def test_t15_delivers_commits_stock_and_notifies(
        self, checkout, shop, manager, monkeypatch, django_capture_on_commit_callbacks
    ):
        """P8-TC-NR-07: T15 on a no-rider app order: DELIVERED, COD_COLLECTED (CASH by default),
        stock committed (SALE), no rider cash or earnings; `order.delivered` (customer push)
        and the invoice after commit; tracking shows no rider and no OTP."""
        from apps.orders import tasks

        start = inv(shop, shop.canola_1l)
        order = place(checkout, shop)
        with django_capture_on_commit_callbacks(execute=True):
            store_ops.accept_order(order.pk, by=manager, no_rider=True)
        pack(order, manager, django_capture_on_commit_callbacks)
        seen = []
        monkeypatch.setattr(tasks.order_event, "delay", lambda event, pk: seen.append(event))
        monkeypatch.setattr(tasks.generate_invoice, "delay", lambda pk: seen.append("invoice"))
        with django_capture_on_commit_callbacks(execute=True):
            services.complete_self_order(manager, order.pk)
        order.refresh_from_db()
        assert order.status == "DELIVERED"
        assert order.payment_status == "COD_COLLECTED"
        assert order.store_payment_mode == "CASH"
        row = inv(shop, shop.canola_1l)
        assert (row.on_hand, row.reserved) == (start.on_hand - 2, start.reserved)
        movement = StockMovement.objects.get(order=order)
        assert (movement.type, movement.delta) == (MovementType.SALE, -2)
        assert not RiderCashLedger.objects.filter(order=order).exists()
        assert not RiderEarning.objects.exists()
        assert seen == ["order.delivered", "invoice"]
        body = checkout.client.get(TRACK.format(order.pk)).json()
        assert body["status"] == "DELIVERED"
        assert body["rider"] is None
        assert body["delivery_otp"] is None

    def test_t15_refused_on_a_rider_app_order(self, checkout, shop, manager):
        """P8-TC-NR-08: without no rider, T15 stays refused (rider orders end at T10)."""
        order = place(checkout, shop)
        store_ops.accept_order(order.pk, by=manager)
        with pytest.raises(ApiError) as exc:
            services.complete_self_order(manager, order.pk)
        assert exc.value.error_code == "INVALID_STATE_TRANSITION"

    def test_items_unavailable_keeps_the_placed_fees(self, checkout, shop, manager):
        """P8-TC-NR-09: T8a on a no-rider app order: fees stay capped at the placed fees (not
        dropped by the switch to no rider)."""
        PricingConfig.objects.create(
            store=shop.store_model,
            min_order_value=D("0.00"),
            delivery_fee=D("25.00"),
            free_delivery_threshold=D("9999.00"),
            small_cart_fee=D("0.00"),
            small_cart_threshold=D("0.00"),
            handling_fee=D("10.00"),
        )
        order = place(checkout, shop)
        assert (order.delivery_fee, order.handling_fee) == (D("25.00"), D("10.00"))
        store_ops.accept_order(order.pk, by=manager, no_rider=True)
        line = order.items.get(variant=shop.canola_1l, is_free=False)
        store_ops.mark_item_unavailable(order.pk, line.pk, unavailable=1, by=manager)
        order.refresh_from_db()
        assert (order.delivery_fee, order.handling_fee) == (D("25.00"), D("10.00"))
        assert order.grand_total == order.item_total + D("35.00")


class TestSetNoRider:
    def test_assigned_rider_is_freed(
        self, checkout, shop, manager, rider, django_capture_on_commit_callbacks
    ):
        """P8-TC-NR-10: after acceptance with a rider assigned (not picked up): SELF, task
        cancelled, audit names the rider; then completed with T15."""
        order = place(checkout, shop)
        with django_capture_on_commit_callbacks(execute=True):
            store_ops.accept_order(order.pk, by=manager)
        offer = DeliveryOffer.objects.get(task__order=order)
        dispatch.accept_offer(rider.user, offer.pk)
        assert DeliveryTask.objects.get(order=order).status == TS.ASSIGNED
        with django_capture_on_commit_callbacks(execute=True):
            store_ops.set_no_rider(order.pk, by=manager)
        order.refresh_from_db()
        task = DeliveryTask.objects.get(order=order)
        assert (order.status, order.fulfilment) == ("ACCEPTED", "SELF")
        assert task.status == TS.CANCELLED
        log = AuditLog.objects.get(action="order.set_no_rider", object_id=str(order.pk))
        assert log.changes["rider"] == rider.pk
        assert not OrderStatusHistory.objects.filter(order=order, note__contains="no rider")
        pack(order, manager, django_capture_on_commit_callbacks)
        services.complete_self_order(manager, order.pk)
        order.refresh_from_db()
        assert order.status == "DELIVERED"

    def test_pending_offer_on_a_packed_order(
        self, checkout, shop, manager, rider, django_capture_on_commit_callbacks
    ):
        """P8-TC-NR-11: a PACKED order with a pending offer: the offer is withdrawn."""
        order = place(checkout, shop)
        with django_capture_on_commit_callbacks(execute=True):
            store_ops.accept_order(order.pk, by=manager)
        pack(order, manager, django_capture_on_commit_callbacks)
        offer = DeliveryOffer.objects.get(task__order=order, status=OfferStatus.PENDING)
        store_ops.set_no_rider(order.pk, by=manager)
        offer.refresh_from_db()
        assert offer.status == OfferStatus.WITHDRAWN
        assert DeliveryTask.objects.get(order=order).status == TS.CANCELLED

    def test_guards(self, checkout, shop, manager, staff, make_staff):
        """P8-TC-NR-12: PLACED refused (use accept); no permission refused; another store's
        manager: not found; a repeat on a SELF order changes nothing."""
        order = place(checkout, shop)
        with pytest.raises(ApiError) as exc:
            store_ops.set_no_rider(order.pk, by=manager)
        assert exc.value.error_code == "INVALID_STATE_TRANSITION"
        store_ops.accept_order(order.pk, by=manager)
        with pytest.raises(PermissionDenied):
            store_ops.set_no_rider(order.pk, by=staff)
        outsider = make_staff(roles.STORE_MANAGER)
        with pytest.raises(ValidationError):
            store_ops.set_no_rider(order.pk, by=outsider)
        store_ops.set_no_rider(order.pk, by=manager)
        store_ops.set_no_rider(order.pk, by=manager)
        assert AuditLog.objects.filter(action="order.set_no_rider").count() == 1

    def test_prepaid_refused(self, checkout, shop, manager):
        """P8-TC-NR-13: an order paid online keeps its rider."""
        order = place(checkout, shop, method="ONLINE")
        store_ops.accept_order(order.pk, by=manager)
        with pytest.raises(ValidationError, match="Paid online orders need a rider"):
            store_ops.set_no_rider(order.pk, by=manager)
        order.refresh_from_db()
        assert order.fulfilment == "RIDER"
