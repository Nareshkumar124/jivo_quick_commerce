"""Manual orders (08 §2.2, T2s, T15; feature brief docs/plan/feature-manual-orders.md, user
decisions 2026-12-05): staff place an order for a customer from the Ops Console, with a rider
(normal flow) or without one (completed at the store). Test case ids P8-TC-MO-nn."""

from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.accounts import roles
from apps.accounts.models import Address, User
from apps.accounts.tests.factories import StaffUserFactory, SuperUserFactory
from apps.cart import services as cart_services
from apps.cart.tests.conftest import OUTSIDE, make_address
from apps.core.exceptions import ApiError
from apps.core.models import AuditLog
from apps.delivery.choices import DeliveryTaskStatus as TS
from apps.delivery.models import DeliveryTask, RiderCashLedger, RiderEarning
from apps.delivery.services import dispatch
from apps.delivery.tests.conftest import put_online
from apps.delivery.tests.factories import active_rider
from apps.inventory.models import (
    MovementType,
    ReservationStatus,
    StockMovement,
    StockReservation,
    StoreInventory,
)
from apps.orders import services, store_ops
from apps.orders.choices import Fulfilment
from apps.orders.models import Order, OrderStatusHistory
from apps.stores.models import PricingConfig
from apps.stores.services import grant_store_access

pytestmark = pytest.mark.django_db

D = Decimal
PHONE = "+919812345678"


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
def ops(make_staff):
    return make_staff(roles.OPS)


@pytest.fixture
def store_rider(shop):
    """`store_rider(online=True)`: an ACTIVE rider of the shop's store, at the store."""

    def make(online=True):
        rider = active_rider(preferred_store=shop.store_model)
        return put_online(rider) if online else rider

    return make


@pytest.fixture
def fees(shop):
    """Every fee on: delivery ₹25 under ₹299, small cart ₹15 under ₹149, handling ₹10."""
    return PricingConfig.objects.create(
        store=shop.store_model,
        min_order_value=D("0.00"),
        delivery_fee=D("25.00"),
        free_delivery_threshold=D("299.00"),
        small_cart_fee=D("15.00"),
        small_cart_threshold=D("149.00"),
        handling_fee=D("10.00"),
    )


def inv(shop, variant) -> StoreInventory:
    return StoreInventory.objects.get(store=shop.store_model, variant=variant)


def place_self(by, shop, *, lines=None, phone=PHONE, name="Ravi Kumar", mode="CASH", **kwargs):
    return services.place_staff_order(
        by,
        shop.store_model,
        customer_phone=phone,
        customer_name=name,
        lines=lines or [{"variant_id": shop.canola_1l.pk, "quantity": 2}],
        fulfilment=Fulfilment.SELF,
        payment_mode=mode,
        **kwargs,
    )


def place_rider(by, shop, *, address_id=None, new_address=None, lines=None, **kwargs):
    return services.place_staff_order(
        by,
        shop.store_model,
        customer_phone=kwargs.pop("phone", PHONE),
        customer_name="Ravi Kumar",
        lines=lines or [{"variant_id": shop.canola_1l.pk, "quantity": 2}],
        fulfilment=Fulfilment.RIDER,
        address_id=address_id,
        new_address=new_address,
        **kwargs,
    )


def to_packed(order, by):
    store_ops.accept_order(order.pk, by=by)
    store_ops.start_packing(order.pk, by=by)
    store_ops.mark_packed(order.pk, by=by)
    order.refresh_from_db()
    return order


def new_address_data(**kwargs) -> dict:
    return {
        "label": "home",
        "receiver_name": "Ravi Kumar",
        "receiver_phone": PHONE,
        "house": "H 12",
        "building_street": "Sector 14 Road",
        "city": "Gurugram",
        "state": "Haryana",
        "pincode": "122001",
        "lat": 28.45,
        "lng": 77.05,
        **kwargs,
    }


# --------------------------------------------------------------------------- T2s (SELF)


class TestPlaceSelf:
    def test_self_order_is_placed_with_stock_reserved(self, manager, shop):
        """P8-TC-MO-01: a no-rider order goes straight to PLACED (COD, COD_PENDING, the store
        payment mode recorded), stock reserved (not committed), history by the staff user,
        audit log, the store's own address as the snapshot."""
        before = inv(shop, shop.canola_1l)
        placement = place_self(manager, shop)
        order = placement.order
        assert placement.created
        order.refresh_from_db()
        assert order.status == "PLACED"
        assert order.fulfilment == "SELF"
        assert order.payment_method == "COD"
        assert order.payment_status == "COD_PENDING"
        assert order.store_payment_mode == "CASH"
        assert order.created_by_staff == manager
        assert order.placed_at is not None
        assert order.coupon is None
        assert order.tip == D("0.00")
        after = inv(shop, shop.canola_1l)
        assert after.reserved == before.reserved + 2
        assert after.on_hand == before.on_hand
        reservation = StockReservation.objects.get(order=order)
        assert (reservation.quantity, reservation.status) == (2, ReservationStatus.ACTIVE)
        assert reservation.expires_at is None
        assert not StockMovement.objects.filter(order=order).exists()
        history = OrderStatusHistory.objects.get(order=order)
        assert (history.from_status, history.to_status) == ("", "PLACED")
        assert history.actor == manager
        assert history.actor_type == "store"
        assert history.note.startswith("T2s")
        entry = AuditLog.objects.get(action="order.staff_create", object_id=str(order.pk))
        assert entry.changes["fulfilment"] == "SELF"
        assert entry.changes["new_customer"] is True
        snapshot = order.address_snapshot
        assert snapshot["custom_label"] == "Store pickup"
        assert snapshot["receiver_name"] == "Ravi Kumar"
        assert snapshot["receiver_phone"] == PHONE
        assert snapshot["city"] == shop.store_model.city
        assert order.delivery_location.equals(shop.store_model.location)
        items = list(order.items.values_list("variant_id", "quantity", "selling_price"))
        assert items == [(shop.canola_1l.pk, 2, shop.canola_1l.selling_price)]

    def test_self_order_has_no_fees_and_bill_from_compute_bill(self, manager, shop, fees):
        """P8-TC-MO-02: SELF has no delivery, small-cart or handling fee; the order's bill is
        exactly `compute_bill(..., fulfilment=SELF)`; the same lines with a rider pay them."""
        lines = [{"variant_id": shop.chia.pk, "quantity": 1}]  # ₹119: every fee applies
        rider_bill = services.staff_order_bill(
            manager, shop.store_model, lines, fulfilment="RIDER"
        ).bill
        assert (rider_bill.delivery_fee, rider_bill.small_cart_fee, rider_bill.handling_fee) == (
            D("25.00"),
            D("15.00"),
            D("10.00"),
        )
        order = place_self(manager, shop, lines=lines).order
        order.refresh_from_db()
        assert (order.delivery_fee, order.small_cart_fee, order.handling_fee) == (
            D("0.00"),
            D("0.00"),
            D("0.00"),
        )
        assert order.item_total == D("119.00")
        assert order.grand_total == D("119.00")
        expected = cart_services.compute_bill(
            [
                cart_services.BillLine(
                    variant_id=shop.chia.pk,
                    category_id=shop.chia.product.category_id,
                    mrp=shop.chia.mrp,
                    selling_price=shop.chia.selling_price,
                    quantity=1,
                )
            ],
            cart_services.pricing_rules(shop.store_model.pk),
            fulfilment=Fulfilment.SELF,
        )
        assert order.grand_total == expected.grand_total
        assert order.mrp_total == expected.mrp_total

    def test_bill_preview_saves_nothing(self, manager, shop):
        """P8-TC-MO-03: the live bill for the form: priced lines, stock issues shown, nothing
        reserved or created."""
        state = services.staff_order_bill(
            manager,
            shop.store_model,
            [(shop.canola_1l.pk, 2), (shop.canola_5l.pk, 9)],
            fulfilment="SELF",
        )
        assert state.bill.item_total == D("279.00") * 2 + D("1299.00") * 9
        issues = {line.variant.pk: line.issue for line in state.lines}
        assert issues[shop.canola_1l.pk] is None
        assert issues[shop.canola_5l.pk]["code"] == "QUANTITY_UNAVAILABLE"
        assert inv(shop, shop.canola_1l).reserved == 0
        assert not Order.objects.exists()

    def test_bill_preview_of_an_empty_form(self, manager, shop):
        state = services.staff_order_bill(manager, shop.store_model, [], fulfilment="RIDER")
        assert state.lines == []
        assert state.bill.grand_total == D("0.00")

    def test_repeated_lines_are_added_up(self, manager, shop):
        order = place_self(
            manager,
            shop,
            lines=[(shop.canola_1l.pk, 1), {"variant_id": shop.canola_1l.pk, "quantity": 2}],
        ).order
        assert list(order.items.values_list("quantity", flat=True)) == [3]
        assert inv(shop, shop.canola_1l).reserved == 3


class TestWalkInCustomer:
    def test_new_customer_is_created_without_otp(self, manager, shop):
        """P8-TC-MO-04: an unknown phone creates the customer (name, no password, no staff)."""
        order = place_self(manager, shop, phone="98123 45678").order
        user = User.objects.get(phone=PHONE)
        assert order.user == user
        assert user.name == "Ravi Kumar"
        assert not user.is_staff
        assert not user.has_usable_password()

    def test_existing_customer_is_reused_and_keeps_their_name(self, manager, shop, user):
        """P8-TC-MO-05: the same phone (any format) finds the same user; their name stays;
        the name typed is on the order snapshot."""
        user.name = "Original Name"
        user.save(update_fields=["name"])
        digits = user.phone[3:]
        first = place_self(manager, shop, phone=f"+91 {digits}", name="Typed Name").order
        second = place_self(manager, shop, phone=f"0{digits}", name="Typed Name").order
        assert first.user_id == second.user_id == user.pk
        user.refresh_from_db()
        assert user.name == "Original Name"
        assert first.address_snapshot["receiver_name"] == "Typed Name"
        assert User.objects.filter(phone=user.phone).count() == 1

    @pytest.mark.parametrize("phone", ["12345", "+15551234567", "5812345678", ""])
    def test_invalid_phone_is_refused(self, manager, shop, phone):
        with pytest.raises(ValidationError) as exc:
            place_self(manager, shop, phone=phone)
        assert "customer_phone" in exc.value.message_dict

    def test_name_is_required(self, manager, shop):
        with pytest.raises(ValidationError) as exc:
            place_self(manager, shop, name="   ")
        assert "customer_name" in exc.value.message_dict

    def test_staff_and_blocked_accounts_are_refused(self, manager, shop):
        """P8-TC-MO-06: a staff account's or a blocked customer's phone is refused."""
        StaffUserFactory(phone="+919811111111")
        User.objects.create_user(phone="+919822222222", is_active=False)
        for phone in ("+919811111111", "+919822222222"):
            with pytest.raises(ValidationError) as exc:
                place_self(manager, shop, phone=phone)
            assert "customer_phone" in exc.value.message_dict
        assert not Order.objects.exists()


# --------------------------------------------------------------------------- roles and scope


class TestPermissions:
    def test_manager_of_another_store_is_refused(self, make_staff, shop, manager):
        """P8-TC-MO-07: a store manager only places and completes orders of their own stores
        (another store looks "not found")."""
        stranger = make_staff(roles.STORE_MANAGER, shop.other_store_model)
        with pytest.raises(ValidationError) as exc:
            place_self(stranger, shop)
        assert "store" in exc.value.message_dict
        order = to_packed(place_self(manager, shop).order, manager)
        with pytest.raises(ValidationError):
            services.complete_self_order(stranger, order.pk)
        order.refresh_from_db()
        assert order.status == "PACKED"

    def test_roles_without_the_permission_are_refused(self, make_staff, shop):
        """P8-TC-MO-08: Store Staff, Support and Finance may not create staff orders."""
        for role in (roles.STORE_STAFF, roles.SUPPORT, roles.FINANCE):
            user = make_staff(role, shop.store_model)
            assert not services.can_create_staff_orders(user)
            with pytest.raises(PermissionDenied):
                place_self(user, shop)
            with pytest.raises(PermissionDenied):
                services.staff_order_bill(user, shop.store_model, [], fulfilment="SELF")
            with pytest.raises(PermissionDenied):
                services.complete_self_order(user, 1)

    def test_ops_and_super_admin_may_use_any_store(self, ops, shop):
        assert services.can_create_staff_orders(ops)
        assert services.can_create_staff_orders(SuperUserFactory())
        placement = place_self(ops, shop)
        assert OrderStatusHistory.objects.get(order=placement.order).actor_type == "ops"

    def test_inactive_store_is_refused(self, manager, shop):
        from apps.stores.services import bump_stores_version

        shop.store_model.is_active = False
        shop.store_model.save(update_fields=["is_active"])
        bump_stores_version()
        with pytest.raises(ApiError) as exc:
            place_self(manager, shop)
        assert exc.value.error_code == "STORE_NOT_FOUND"


# --------------------------------------------------------------------------- input guards


class TestGuards:
    @pytest.mark.parametrize(
        ("kwargs", "field"),
        [
            ({"mode": ""}, "payment_mode"),
            ({"mode": "CARD"}, "payment_mode"),
            ({"address_id": 1}, "address"),
            ({"rider_id": 1}, "rider"),
            ({"lines": [(1, 0)]}, "lines"),
            ({"lines": [("x", 1)]}, "lines"),
            ({"lines": [(999999, 1)]}, "lines"),
            ({"lines": ["bad"]}, "lines"),
        ],
    )
    def test_bad_input(self, manager, shop, kwargs, field):
        with pytest.raises(ValidationError) as exc:
            place_self(manager, shop, **kwargs)
        assert field in exc.value.message_dict

    def test_empty_lines(self, manager, shop):
        with pytest.raises(ValidationError) as exc:
            services.place_staff_order(
                manager,
                shop.store_model,
                customer_phone=PHONE,
                customer_name="Ravi",
                lines=[],
                fulfilment="SELF",
                payment_mode="CASH",
            )
        assert "lines" in exc.value.message_dict

    def test_bad_fulfilment(self, manager, shop):
        with pytest.raises(ValidationError) as exc:
            services.staff_order_bill(manager, shop.store_model, [], fulfilment="DRONE")
        assert "fulfilment" in exc.value.message_dict

    def test_stock_short_creates_nothing(self, manager, shop):
        """P8-TC-MO-09: above the stock: 409 STOCK_UNAVAILABLE, no order, no new customer,
        nothing reserved."""
        with pytest.raises(ApiError) as exc:
            place_self(manager, shop, lines=[(shop.canola_5l.pk, 3)])  # 2 in stock
        assert exc.value.error_code == "STOCK_UNAVAILABLE"
        assert not Order.objects.exists()
        assert not User.objects.filter(phone=PHONE).exists()
        assert inv(shop, shop.canola_5l).reserved == 0

    def test_min_order_value_applies(self, manager, shop):
        """PM default ⚠: the store's minimum order value applies to staff orders too."""
        with pytest.raises(ApiError) as exc:
            place_self(manager, shop, lines=[(shop.flax.pk, 1)])  # ₹79 < ₹99
        assert exc.value.error_code == "MIN_ORDER_NOT_MET"

    def test_expected_total_mismatch(self, manager, shop):
        with pytest.raises(ApiError) as exc:
            place_self(manager, shop, expected_grand_total=D("1.00"))
        assert exc.value.error_code == "PRICE_CHANGED"
        placement = place_self(manager, shop, expected_grand_total=D("558.00"))
        assert placement.order.grand_total == D("558.00")

    def test_same_form_token_returns_the_first_order(self, manager, shop):
        """P8-TC-MO-10: a double submit with the form's token creates one order and reserves
        once; the same token with other lines is refused."""
        first = place_self(manager, shop, idempotency_key="form-1")
        again = place_self(manager, shop, idempotency_key="form-1")
        assert first.created
        assert not again.created
        assert again.order.pk == first.order.pk
        assert inv(shop, shop.canola_1l).reserved == 2
        with pytest.raises(ValidationError):
            place_self(manager, shop, idempotency_key="form-1", lines=[(shop.chia.pk, 2)])


# --------------------------------------------------------------------------- T15


class TestCompleteSelfOrder:
    def test_complete_commits_stock_and_collects(self, manager, shop):
        """P8-TC-MO-11: T15 PACKED -> DELIVERED: on_hand and reserved drop, one
        StockMovement(SALE) per variant linked to the order, reservation COMMITTED,
        payment_status COD_COLLECTED, history T15, audit; no rider cash or earnings."""
        start = inv(shop, shop.canola_1l)
        order = place_self(manager, shop, mode="UPI").order
        to_packed(order, manager)
        done = services.complete_self_order(manager, order.pk)
        done.refresh_from_db()
        assert done.status == "DELIVERED"
        assert done.delivered_at is not None
        assert done.payment_status == "COD_COLLECTED"
        assert done.store_payment_mode == "UPI"
        row = inv(shop, shop.canola_1l)
        assert (row.on_hand, row.reserved) == (start.on_hand - 2, start.reserved)
        movement = StockMovement.objects.get(order=order)
        assert (movement.type, movement.delta) == (MovementType.SALE, -2)
        assert movement.on_hand_after == start.on_hand - 2
        assert movement.created_by == manager
        assert "completed at the store" in movement.reason
        assert StockReservation.objects.get(order=order).status == ReservationStatus.COMMITTED
        last = OrderStatusHistory.objects.filter(order=order).latest("created_at")
        assert (last.from_status, last.to_status) == ("PACKED", "DELIVERED")
        assert last.note.startswith("T15")
        assert AuditLog.objects.filter(action="order.complete_self", object_id=str(order.pk))
        assert not RiderCashLedger.objects.filter(order=order).exists()
        assert not RiderEarning.objects.exists()
        assert not DeliveryTask.objects.filter(order=order).exists()

    def test_complete_is_double_click_safe(self, manager, shop):
        """P8-TC-MO-12: a second "Complete order" changes nothing (no second movement)."""
        order = to_packed(place_self(manager, shop).order, manager)
        services.complete_self_order(manager, order.pk)
        again = services.complete_self_order(manager, order.pk)
        assert again.status == "DELIVERED"
        assert StockMovement.objects.filter(order=order).count() == 1
        assert OrderStatusHistory.objects.filter(order=order, to_status="DELIVERED").count() == 1

    def test_payment_mode_can_be_corrected(self, manager, shop):
        order = to_packed(place_self(manager, shop, mode="CASH").order, manager)
        with pytest.raises(ValidationError):
            services.complete_self_order(manager, order.pk, payment_mode="CARD")
        done = services.complete_self_order(manager, order.pk, payment_mode="UPI")
        assert done.store_payment_mode == "UPI"

    def test_not_packed_is_refused(self, manager, shop):
        """P8-TC-MO-13: no shortcut: PLACED, ACCEPTED or PACKING cannot be completed."""
        order = place_self(manager, shop).order
        for step in (None, store_ops.accept_order, store_ops.start_packing):
            if step is not None:
                step(order.pk, by=manager)
            with pytest.raises(ApiError) as exc:
                services.complete_self_order(manager, order.pk)
            assert exc.value.error_code == "INVALID_STATE_TRANSITION"
        assert inv(shop, shop.canola_1l).reserved == 2

    def test_rider_order_cannot_be_completed(self, manager, shop, user, address):
        """P8-TC-MO-14: a RIDER order (app or staff) is never completed at the store, and the
        state machine refuses T15 for it and T9 for a SELF order."""
        rider_order = place_rider(manager, shop, address_id=address.pk, phone=user.phone).order
        to_packed(rider_order, manager)
        with pytest.raises(ApiError) as exc:
            services.complete_self_order(manager, rider_order.pk)
        assert exc.value.error_code == "INVALID_STATE_TRANSITION"
        with transaction.atomic(), pytest.raises(ApiError):
            services.transition(rider_order, "DELIVERED", actor_type="ops")
        self_order = to_packed(place_self(manager, shop, phone="+919833333333").order, manager)
        with transaction.atomic(), pytest.raises(ApiError):
            services.transition(self_order, "OUT_FOR_DELIVERY", actor_type="rider")

    def test_unknown_order(self, manager):
        with pytest.raises(ValidationError):
            services.complete_self_order(manager, 999999)

    def test_complete_emits_delivered_and_invoice(
        self, manager, shop, django_capture_on_commit_callbacks, monkeypatch
    ):
        """P8-TC-MO-15: after commit: the `order.delivered` event and the invoice task."""
        from apps.orders import tasks

        seen = []
        monkeypatch.setattr(tasks.order_event, "delay", lambda event, pk: seen.append(event))
        monkeypatch.setattr(tasks.generate_invoice, "delay", lambda pk: seen.append("invoice"))
        order = to_packed(place_self(manager, shop).order, manager)
        seen.clear()
        with django_capture_on_commit_callbacks(execute=True):
            services.complete_self_order(manager, order.pk)
        assert seen == ["order.delivered", "invoice"]


# --------------------------------------------------------------------------- T12, T8a


class TestCancelAndAdjust:
    def test_cancel_releases_stock(self, manager, shop):
        """P8-TC-MO-16: T12 of a SELF order (even PACKED) releases the reservation; nothing
        is committed; COD "Not paid"."""
        order = to_packed(place_self(manager, shop).order, manager)
        store_ops.cancel_by_staff(order.pk, by=manager, reason="CUSTOMER_REQUEST")
        order.refresh_from_db()
        assert order.status == "CANCELLED"
        assert order.payment_status == "FAILED"
        assert inv(shop, shop.canola_1l).reserved == 0
        assert StockReservation.objects.get(order=order).status == ReservationStatus.RELEASED
        assert not StockMovement.objects.filter(order=order).exists()
        with pytest.raises(ApiError):
            services.complete_self_order(manager, order.pk)

    def test_items_unavailable_keeps_fees_at_zero(self, manager, shop, fees):
        """T8a on a SELF order: the bill is recomputed with the SELF flag (no fee appears)."""
        order = place_self(manager, shop, lines=[(shop.canola_1l.pk, 1), (shop.chia.pk, 1)]).order
        store_ops.accept_order(order.pk, by=manager)
        line = order.items.get(variant=shop.canola_1l)
        store_ops.mark_item_unavailable(order.pk, line.pk, unavailable=1, by=manager)
        order.refresh_from_db()
        assert order.grand_total == order.item_total == D("119.00")
        assert order.delivery_fee == order.small_cart_fee == order.handling_fee == D("0.00")


# --------------------------------------------------------------------------- dispatch


class TestDispatch:
    def test_self_order_is_never_dispatched(
        self,
        manager,
        shop,
        store_rider,
        settings,
        django_capture_on_commit_callbacks,
    ):
        """P8-TC-MO-17: no delivery task for a SELF order: not at PLACED (trigger PLACED), not
        at ACCEPTED (default), not when packed, not by the sweep; manual assign refused."""
        rider = store_rider()
        settings.DISPATCH_TRIGGER = "PLACED"
        with django_capture_on_commit_callbacks(execute=True):
            order = place_self(manager, shop).order
        settings.DISPATCH_TRIGGER = "ACCEPTED"
        with django_capture_on_commit_callbacks(execute=True):
            to_packed(order, manager)
        assert dispatch.dispatch_order(order.pk) == "skipped"
        dispatch.dispatch_sweep()
        with pytest.raises(ApiError) as exc:
            dispatch.manual_assign(order.pk, rider.pk, by=manager)
        assert exc.value.error_code == "INVALID_STATE_TRANSITION"
        assert not DeliveryTask.objects.filter(order=order).exists()

    def test_rider_order_dispatches_as_usual(
        self,
        manager,
        shop,
        store_rider,
        address,
        user,
        django_capture_on_commit_callbacks,
    ):
        """P8-TC-MO-18: a staff RIDER order follows the normal flow: accepting it starts
        dispatch and the rider gets the offer; fees as for any order."""
        rider = store_rider()
        order = place_rider(manager, shop, address_id=address.pk, phone=user.phone).order
        assert order.fulfilment == "RIDER"
        assert order.store_payment_mode == ""
        assert order.user == user
        with django_capture_on_commit_callbacks(execute=True):
            store_ops.accept_order(order.pk, by=manager)
        task = DeliveryTask.objects.get(order=order)
        assert task.status == TS.OFFERED
        assert task.offers.get().rider == rider

    def test_rider_assigned_at_creation(self, manager, shop, store_rider, address, user):
        """P8-TC-MO-19: "assign this rider now" uses manual assign in the same transaction; a
        rider who cannot take it leaves nothing created."""
        rider = store_rider()
        order = place_rider(
            manager, shop, address_id=address.pk, phone=user.phone, rider_id=rider.pk
        ).order
        task = DeliveryTask.objects.get(order=order)
        assert (task.status, task.rider) == (TS.ASSIGNED, rider)
        offline = store_rider(online=False)
        with pytest.raises(ValidationError):
            place_rider(
                manager,
                shop,
                address_id=address.pk,
                phone=user.phone,
                rider_id=offline.pk,
                lines=[(shop.chia.pk, 1)],
            )
        assert Order.objects.count() == 1
        assert inv(shop, shop.chia).reserved == 0


# --------------------------------------------------------------------------- T2s (RIDER)


class TestPlaceRider:
    def test_rider_needs_an_address(self, manager, shop):
        with pytest.raises(ValidationError) as exc:
            place_rider(manager, shop)
        assert "address" in exc.value.message_dict
        with pytest.raises(ValidationError):
            place_rider(manager, shop, address_id=1, new_address=new_address_data())

    def test_rider_refuses_a_store_payment_mode(self, manager, shop, address, user):
        with pytest.raises(ValidationError) as exc:
            place_rider(manager, shop, address_id=address.pk, phone=user.phone, payment_mode="CASH")
        assert "payment_mode" in exc.value.message_dict

    def test_new_address_is_saved_for_the_customer(self, manager, shop):
        """P8-TC-MO-20: a typed address is saved to the (new) customer and snapshotted; the
        rider order pays the normal fees."""
        order = place_rider(manager, shop, new_address=new_address_data()).order
        address = Address.objects.get(user=order.user)
        assert order.address_snapshot["house"] == "H 12"
        assert address.house == "H 12"
        assert order.payment_status == "COD_PENDING"

    def test_invalid_new_address(self, manager, shop):
        with pytest.raises(ValidationError) as exc:
            place_rider(manager, shop, new_address=new_address_data(pincode="1"))
        assert "address.pincode" in exc.value.message_dict

    def test_other_customers_address_is_not_found(self, manager, shop, address):
        """IDOR: an address of another user is "not found" for this customer."""
        with pytest.raises(ValidationError) as exc:
            place_rider(manager, shop, address_id=address.pk)  # PHONE is not its owner
        assert "address" in exc.value.message_dict
        assert not Order.objects.exists()

    def test_not_serviceable(self, manager, shop, user):
        far = make_address(user, OUTSIDE)
        with pytest.raises(ApiError) as exc:
            place_rider(manager, shop, address_id=far.pk, phone=user.phone)
        assert exc.value.error_code == "NOT_SERVICEABLE"

    def test_store_closed(self, manager, shop, address, user):
        shop.store_model.is_accepting_orders = False
        shop.store_model.save(update_fields=["is_accepting_orders"])
        from apps.stores.services import bump_stores_version

        bump_stores_version()
        with pytest.raises(ApiError) as exc:
            place_rider(manager, shop, address_id=address.pk, phone=user.phone)
        assert exc.value.error_code == "STORE_CLOSED"

    def test_cod_rules_apply(self, manager, shop, address, user):
        user.cod_blocked = True
        user.save(update_fields=["cod_blocked"])
        with pytest.raises(ApiError) as exc:
            place_rider(manager, shop, address_id=address.pk, phone=user.phone)
        assert exc.value.error_code == "COD_NOT_AVAILABLE"
        # A no-rider order is paid at the store: the COD block does not apply.
        assert place_self(manager, shop, phone=user.phone).created


# --------------------------------------------------------------------------- free cartons


def test_volume_offer_applies_and_is_committed(manager, shop, water):
    """P8-TC-MO-21: the store's volume offer (ADR 0002) applies to a staff order: the free
    carton is reserved with the paid ones and committed at T15."""
    order = place_self(manager, shop, lines=[(water.one_litre.pk, 10)]).order
    free = order.items.get(is_free=True)
    assert (free.variant_id, free.quantity, free.line_total) == (water.one_litre.pk, 1, 0)
    assert inv(shop, water.one_litre).reserved == 11
    to_packed(order, manager)
    services.complete_self_order(manager, order.pk)
    row = inv(shop, water.one_litre)
    assert (row.on_hand, row.reserved) == (89, 0)
    assert StockMovement.objects.get(order=order).delta == -11


def test_compute_bill_self_flag_zeroes_fees():
    """P8-TC-MO-22: the SELF rule lives in compute_bill()."""
    rules = cart_services.PricingRules(
        min_order_value=D("0"),
        delivery_fee=D("25.00"),
        free_delivery_threshold=D("299.00"),
        small_cart_fee=D("15.00"),
        small_cart_threshold=D("149.00"),
        handling_fee=D("10.00"),
        cod_enabled=True,
        cod_max_order_value=D("2000.00"),
    )
    line = cart_services.BillLine(1, 1, D("120.00"), D("100.00"), 1)
    rider = cart_services.compute_bill([line], rules)
    assert rider.grand_total == D("150.00")
    own = cart_services.compute_bill([line], rules, fulfilment=Fulfilment.SELF)
    assert (own.delivery_fee, own.small_cart_fee, own.handling_fee) == (D("0"),) * 3
    assert own.grand_total == D("100.00")


# --------------------------------------------------------------------------- review fixes


def test_self_order_queues_no_sms(manager, shop, user, address):
    """P8-TC-MO-23: a SELF order never queues an SMS (push / inbox unchanged); a staff RIDER
    order keeps the normal SMS."""
    from apps.notifications import services as notifications
    from apps.notifications.choices import DeliveryStatus

    own = place_self(manager, shop).order
    note = notifications.notify_order_event("order.placed", own.pk)
    assert note is not None
    assert note.sms_status == DeliveryStatus.NONE
    assert note.sms_body == ""
    assert notifications.notify_order(own, "order.delivered").sms_status == DeliveryStatus.NONE
    ridden = place_rider(manager, shop, address_id=address.pk, phone=user.phone).order
    assert (
        notifications.notify_order_event("order.placed", ridden.pk).sms_status
        == DeliveryStatus.PENDING
    )


@pytest.mark.parametrize("busy", [False, True])
def test_failed_rider_assignment_creates_nothing(manager, shop, store_rider, busy):
    """P8-TC-MO-24: `rider_id` with a rider manual assign refuses (offline, or on another
    delivery): no order, no new walk-in customer, no reservation, no saved address."""
    if busy:
        rider = store_rider()
        other = place_rider(manager, shop, new_address=new_address_data(), phone="+919844444444")
        dispatch.manual_assign(other.order.pk, rider.pk, by=manager)
    else:
        rider = store_rider(online=False)
    orders_before = Order.objects.count()
    reserved_before = inv(shop, shop.chia).reserved
    with pytest.raises(ValidationError):
        place_rider(
            manager,
            shop,
            new_address=new_address_data(),
            rider_id=rider.pk,
            lines=[(shop.chia.pk, 1)],
        )
    assert Order.objects.count() == orders_before
    assert not User.objects.filter(phone=PHONE).exists()
    assert not Address.objects.filter(user__phone=PHONE).exists()
    assert inv(shop, shop.chia).reserved == reserved_before


class TestPlacementRace:
    def test_concurrent_same_token_returns_the_winner(self, manager, shop, monkeypatch):
        """P8-TC-MO-25: the unique (user, key) race: the loser's IntegrityError returns the
        winner's order (`created=False`)."""
        from django.db import IntegrityError

        winner = place_self(manager, shop, idempotency_key="race-1").order
        real_replay = services._staff_replay
        calls = []

        def replay(customer, key, fingerprint):
            calls.append(key)
            return None if len(calls) == 1 else real_replay(customer, key, fingerprint)

        def collide(*args, **kwargs):
            raise IntegrityError("order_user_idempotency_key_unique")

        monkeypatch.setattr(services, "_staff_replay", replay)
        monkeypatch.setattr(services, "_place_staff", collide)
        again = place_self(manager, shop, idempotency_key="race-1")
        assert not again.created
        assert again.order.pk == winner.pk
        assert len(calls) == 2

    def test_integrity_error_without_a_winner_is_raised(self, manager, shop, monkeypatch):
        from django.db import IntegrityError

        def collide(*args, **kwargs):
            raise IntegrityError("something else")

        monkeypatch.setattr(services, "_place_staff", collide)
        with pytest.raises(IntegrityError):
            place_self(manager, shop, idempotency_key="race-2")
        assert not Order.objects.exists()
