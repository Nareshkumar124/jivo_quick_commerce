"""Staff order extras (08 §2.2, owner decisions 2026-12-10, DL-87): custom unit price, optional
vehicle details, pay later (PAYMENT_PENDING, `mark_staff_order_paid`) and the "All orders"
helper. Test case ids P8-TC-SX-nn."""
# ruff: noqa: F811 (fixtures shared with test_manual_orders)

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts import roles
from apps.cart import services as cart_services
from apps.core.exceptions import ApiError
from apps.core.models import AuditLog
from apps.delivery.choices import DeliveryTaskStatus as TS
from apps.delivery.models import DeliveryTask, RiderCashLedger
from apps.delivery.services import history as rider_history
from apps.delivery.services import presenters as rider_presenters
from apps.delivery.services import tasks as rider_tasks
from apps.orders import presenters, services
from apps.orders.choices import AppPaymentStatus, Fulfilment, OrderSource, PaymentStatus
from apps.orders.models import Order, OrderItem, OrderStatusHistory
from apps.orders.serializers import OrderSerializer, OrderSummarySerializer
from apps.orders.tests.test_manual_orders import (  # noqa: F401 (fixtures)
    PHONE,
    fees,
    make_staff,
    manager,
    ops,
    place_rider,
    place_self,
    store_rider,
    to_packed,
)
from apps.realtime.services import order_status_data
from apps.stores.models import PricingConfig

pytestmark = pytest.mark.django_db

D = Decimal


def priced(shop, price, quantity=2):
    return [{"variant_id": shop.canola_1l.pk, "quantity": quantity, "unit_price": price}]


# --------------------------------------------------------------------------- custom unit price


class TestCustomPrice:
    def test_custom_price_is_billed_and_stored(self, manager, shop):
        """P8-TC-SX-01: a store manager sets ₹200 (normal ₹279, MRP ₹349): the line is billed at
        it, stores `price_overridden` + `default_price`, MRP kept; audit and history show it."""
        order = place_self(manager, shop, lines=priced(shop, "200")).order
        line = order.items.get()
        assert (line.selling_price, line.line_total, line.mrp) == (D("200"), D("400"), D("349"))
        assert (line.price_overridden, line.default_price) == (True, D("279.00"))
        assert (order.item_total, order.grand_total) == (D("400.00"), D("400.00"))
        assert order.product_discount == D("698.00") - D("400.00")
        log = AuditLog.objects.get(action="order.staff_create", object_id=str(order.pk))
        assert log.changes["custom_prices"] == [
            {
                "variant_id": shop.canola_1l.pk,
                "sku": shop.canola_1l.sku,
                "default_price": "279.00",
                "price": "200.00",
            }
        ]
        assert "at 200.00 (was 279.00)" in OrderStatusHistory.objects.get(order=order).note

    def test_preview_equals_order(self, manager, shop, fees):
        """P8-TC-SX-02: the bill preview (`staff_order_bill`) and the placed order have the same
        totals with custom prices (RIDER-free SELF and fees both from compute_bill)."""
        lines = [*priced(shop, "150.50"), {"variant_id": shop.chia.pk, "quantity": 1}]
        state = services.staff_order_bill(manager, shop.store_model, lines, fulfilment="SELF")
        order = place_self(
            manager, shop, lines=lines, expected_grand_total=state.bill.grand_total
        ).order
        for field in ("mrp_total", "item_total", "product_discount", "grand_total"):
            assert getattr(order, field) == getattr(state.bill, field)
        assert state.bill.item_total == D("301.00") + D("119.00")
        billed = {line.variant.pk: line.billed_price for line in state.lines}
        assert billed == {shop.canola_1l.pk: D("150.50"), shop.chia.pk: D("119.00")}
        assert [b.selling_price for b in state.billed_lines] == [D("150.50"), D("119.00")]
        assert not order.items.get(variant=shop.chia).price_overridden

    def test_price_bounds(self, manager, shop):
        """P8-TC-SX-03: 0 and the MRP are allowed; above MRP is PRICE_ABOVE_MRP; negative,
        3 decimals or text are PRICE_INVALID; nothing is created."""
        with pytest.raises(ValidationError) as exc:
            place_self(manager, shop, lines=priced(shop, "349.01"))
        assert exc.value.error_dict["lines"][0].code == services.PRICE_ABOVE_MRP
        for bad in ("-1", "10.005", "abc", 1.5):
            with pytest.raises(ValidationError) as exc:
                place_self(manager, shop, lines=priced(shop, bad))
            assert exc.value.error_dict["lines"][0].code == services.PRICE_INVALID
        assert not Order.objects.exists()
        at_mrp = place_self(manager, shop, lines=priced(shop, "349")).order
        assert at_mrp.items.get().selling_price == D("349.00")
        PricingConfig.objects.create(store=shop.store_model, min_order_value=D("0"))
        free = place_self(manager, shop, lines=priced(shop, "0"), phone="+919800000011").order
        assert (free.item_total, free.items.get().price_overridden) == (D("0.00"), True)

    def test_compute_bill_guard(self):
        """P8-TC-SX-04: compute_bill itself refuses a price outside 0..MRP."""
        line = cart_services.BillLine(1, 1, D("100"), D("80"), 1)
        rules = cart_services.PricingRules.from_config(cart_services.PricingConfig())
        bill = cart_services.compute_bill([line], rules, price_overrides={1: D("60")})
        assert bill.item_total == D("60.00")
        with pytest.raises(ValueError, match="outside"):
            cart_services.compute_bill([line], rules, price_overrides={1: D("100.01")})

    def test_permission(self, make_staff, ops, shop):
        """P8-TC-SX-05: Ops (no `orders.set_custom_price`) gets PermissionDenied for a different
        price, but may send the normal price; the explicit permission is enough."""
        with pytest.raises(PermissionDenied):
            place_self(ops, shop, lines=priced(shop, "200"))
        with pytest.raises(PermissionDenied):
            services.staff_order_bill(ops, shop.store_model, priced(shop, "200"), fulfilment="SELF")
        order = place_self(ops, shop, lines=priced(shop, "279.00")).order
        assert not order.items.get().price_overridden
        ops.user_permissions.add(
            Permission.objects.get(content_type__app_label="orders", codename="set_custom_price")
        )
        ops = type(ops).objects.get(pk=ops.pk)  # fresh permission cache
        order = place_self(ops, shop, lines=priced(shop, "200"), phone="+919800000012").order
        assert order.items.get().price_overridden

    def test_role_sync(self):
        """P8-TC-SX-06: only Super Admin and Store Manager get `orders.set_custom_price`."""
        roles.sync_roles()
        with_perm = set(
            Permission.objects.get(codename="set_custom_price").group_set.values_list(
                "name", flat=True
            )
        )
        assert with_perm == {roles.SUPER_ADMIN, roles.STORE_MANAGER}

    def test_same_variant_two_prices(self, manager, shop):
        lines = [*priced(shop, "200", 1), *priced(shop, "210", 1)]
        with pytest.raises(ValidationError):
            place_self(manager, shop, lines=lines)

    def test_volume_offer_uses_the_normal_price(self, manager, shop, water):
        """P8-TC-SX-07: a custom price never changes the volume offer: custom-priced units count
        as paid units and the cheapest size is chosen by the normal price (500 ml at a custom
        ₹50 does not become the free carton; 1 L at ₹110 does); free cartons stay ₹0."""
        lines = [
            {"variant_id": water.one_litre.pk, "quantity": 5},
            {"variant_id": water.half.pk, "quantity": 5, "unit_price": "50"},
        ]
        order = place_self(manager, shop, lines=lines).order
        free = order.items.get(is_free=True)
        assert (free.variant_id, free.quantity, free.line_total) == (water.one_litre.pk, 1, 0)
        assert not free.price_overridden
        assert order.item_total == D("550.00") + D("250.00")

    def test_items_unavailable_keeps_the_custom_price(self, manager, shop):
        """P8-TC-SX-08: T8a recalculates from the stored custom price."""
        from apps.orders import store_ops

        order = place_self(manager, shop, lines=priced(shop, "200", 3)).order
        store_ops.accept_order(order.pk, by=manager)
        item = order.items.get()
        store_ops.mark_item_unavailable(order.pk, item.pk, unavailable=1, by=manager)
        order.refresh_from_db()
        assert order.item_total == D("400.00")

    def test_db_constraint(self, manager, shop):
        order = place_self(manager, shop).order
        item = order.items.get()
        item.price_overridden = True  # no default price
        with transaction.atomic(), pytest.raises(IntegrityError):
            item.save()


# --------------------------------------------------------------------------- vehicle details


class TestVehicle:
    def test_optional_vehicle_details(self, manager, shop):
        """P8-TC-SX-09: without vehicle details the order is created with blanks; with them they
        are stored (phone normalised, number upper-cased)."""
        plain = place_self(manager, shop).order
        assert (plain.vehicle_number, plain.driver_name, plain.driver_phone) == ("", "", "")
        order = place_self(
            manager,
            shop,
            phone="+919800000013",
            vehicle_number=" hr 26  ab 1234 ",
            driver_name=" Ram  Singh ",
            driver_phone="98765 43210",
        ).order
        assert (order.vehicle_number, order.driver_name, order.driver_phone) == (
            "HR 26 AB 1234",
            "Ram Singh",
            "+919876543210",
        )

    def test_bad_driver_phone(self, manager, shop):
        with pytest.raises(ValidationError) as exc:
            place_self(manager, shop, driver_phone="12345")
        assert "driver_phone" in exc.value.error_dict
        assert not Order.objects.exists()


# --------------------------------------------------------------------------- pay later


class TestPayLaterSelf:
    def test_self_pay_later_flow(self, manager, shop):
        """P8-TC-SX-10: SELF pay later: PAYMENT_PENDING at placement, still PAYMENT_PENDING after
        T15 (stock committed), then marked paid (UPI): COD_COLLECTED, mode and time set, audit;
        a repeat changes nothing."""
        order = place_self(manager, shop, mode="PAY_LATER").order
        assert (order.pay_later, order.payment_status, order.store_payment_mode) == (
            True,
            "PAYMENT_PENDING",
            "",
        )
        to_packed(order, manager)
        done = services.complete_self_order(manager, order.pk)
        done.refresh_from_db()
        assert (done.status, done.payment_status) == ("DELIVERED", "PAYMENT_PENDING")
        paid = services.mark_staff_order_paid(manager, order.pk, mode="UPI")
        paid.refresh_from_db()
        assert (paid.payment_status, paid.store_payment_mode) == ("COD_COLLECTED", "UPI")
        assert paid.paid_later_at is not None
        assert paid.pay_later
        first = paid.paid_later_at
        again = services.mark_staff_order_paid(manager, order.pk, mode="CASH")
        again.refresh_from_db()
        assert (again.store_payment_mode, again.paid_later_at) == ("UPI", first)
        assert AuditLog.objects.filter(action="order.mark_paid").count() == 1
        assert not RiderCashLedger.objects.exists()

    def test_paid_at_handover_after_all(self, manager, shop):
        """P8-TC-SX-11: a payment mode given at T15 marks a pay-later order paid at once."""
        order = to_packed(place_self(manager, shop, mode="PAY_LATER").order, manager)
        done = services.complete_self_order(manager, order.pk, payment_mode="CASH")
        done.refresh_from_db()
        assert (done.payment_status, done.store_payment_mode) == ("COD_COLLECTED", "CASH")
        assert done.paid_later_at is not None

    def test_mark_paid_guards(self, make_staff, manager, shop):
        """P8-TC-SX-12: not pay later: INVALID_STATE_TRANSITION; bad mode refused; another
        store's manager gets "not found" (IDOR); roles without the permission get
        PermissionDenied. (DL-88: marking paid before delivery is allowed, see
        test_staff_ledger.)"""
        order = place_self(manager, shop, mode="PAY_LATER").order
        normal = place_self(manager, shop, phone="+919800000014").order
        with pytest.raises(ApiError) as exc:
            services.mark_staff_order_paid(manager, normal.pk, mode="CASH")
        assert exc.value.error_code == "INVALID_STATE_TRANSITION"
        with pytest.raises(ValidationError):
            services.mark_staff_order_paid(manager, order.pk, mode="CARD")
        other = make_staff(roles.STORE_MANAGER, shop.other_store_model)
        with pytest.raises(ValidationError) as exc:
            services.mark_staff_order_paid(other, order.pk, mode="CASH")
        assert services.MSG_NOT_FOUND in str(exc.value)
        staff = make_staff(roles.STORE_STAFF, shop.store_model)
        with pytest.raises(PermissionDenied):
            services.mark_staff_order_paid(staff, order.pk, mode="CASH")
        order.refresh_from_db()
        assert order.payment_status == "PAYMENT_PENDING"

    def test_cancel_sets_not_paid(self, manager, shop):
        from apps.orders import store_ops

        order = place_self(manager, shop, mode="PAY_LATER").order
        store_ops.cancel_by_staff(order.pk, by=manager, reason="CUSTOMER_REQUEST")
        order.refresh_from_db()
        assert (order.status, order.payment_status) == ("CANCELLED", "FAILED")


class TestPayLaterRider:
    def test_rider_collects_nothing(self, manager, shop, store_rider, address, user, settings):
        """P8-TC-SX-13: RIDER pay later: the rider sees PREPAID and no COD amount, delivery needs
        no collection, T10 leaves PAYMENT_PENDING and writes no cash ledger entry; the COD
        limits are skipped (store COD off)."""
        PricingConfig.objects.update_or_create(
            store=shop.store_model, defaults={"cod_enabled": False, "min_order_value": D("0")}
        )
        rider = store_rider()
        order = place_rider(
            manager,
            shop,
            address_id=address.pk,
            phone=user.phone,
            rider_id=rider.pk,
            payment_mode="PAY_LATER",
        ).order
        assert (order.payment_method, order.payment_status) == ("COD", "PAYMENT_PENDING")
        assert not order.rider_collects_cash
        assert rider_presenters._payment_type(order) == "PREPAID"
        assert rider_presenters._cod_amount(order) is None
        order = to_packed(order, manager)
        task = DeliveryTask.objects.get(order=order)
        # Audit 2026-12-10: the additive `pay_later` flag; payment_type stays PREPAID.
        body = rider_presenters.task_body(task)
        assert (body["payment_type"], body["pay_later"]) == ("PREPAID", True)
        with transaction.atomic():
            locked = Order.objects.select_for_update().get(pk=order.pk)
            services.transition(locked, "OUT_FOR_DELIVERY", actor_type="rider")
            rider_tasks._check_collection(locked, task, None)
            with pytest.raises(ApiError):
                rider_tasks._check_collection(locked, task, {"mode": "CASH", "amount": "1"})
            task.status = TS.AT_CUSTOMER
            task.save()
            rider_tasks._complete(rider, locked, task, None, timezone.now())
        order.refresh_from_db()
        assert (order.status, order.payment_status) == ("DELIVERED", "PAYMENT_PENDING")
        assert not RiderCashLedger.objects.filter(order=order).exists()
        detail = rider_history.detail(rider, task.pk)
        assert (detail["payment_type"], detail["pay_later"]) == ("PREPAID", True)
        paid = services.mark_staff_order_paid(manager, order.pk, mode="CASH")
        paid.refresh_from_db()
        assert (paid.payment_status, paid.store_payment_mode) == ("COD_COLLECTED", "CASH")

    def test_rider_refuses_cash_mode(self, manager, shop, address, user):
        with pytest.raises(ValidationError):
            place_rider(manager, shop, address_id=address.pk, phone=user.phone, payment_mode="CASH")


# --------------------------------------------------------------------------- apps never see it


def test_apps_never_see_payment_pending(manager, shop):
    """P8-TC-SX-14: the customer API and the order socket publish PAYMENT_PENDING as
    COD_PENDING; the API enum has no PAYMENT_PENDING."""
    order = place_self(manager, shop, mode="PAY_LATER").order
    order = Order.objects.select_related("store").get(pk=order.pk)
    assert presenters.order_body(order)["payment_status"] == "COD_PENDING"
    assert presenters.summary_body(order)["payment_status"] == "COD_PENDING"
    assert order_status_data(order)["payment_status"] == "COD_PENDING"
    assert "PAYMENT_PENDING" not in AppPaymentStatus.values
    assert "PAYMENT_PENDING" in PaymentStatus.values
    for serializer in (OrderSerializer, OrderSummarySerializer):
        choices = serializer().fields["payment_status"].choices
        assert "PAYMENT_PENDING" not in choices


def test_schema_enum_unchanged():
    """P8-TC-SX-15: the exported contract's PaymentStatusEnum has no PAYMENT_PENDING."""
    from pathlib import Path

    import yaml
    from django.conf import settings

    schema = yaml.safe_load(
        (Path(settings.BASE_DIR) / "openapi" / "schema.yaml").read_text(encoding="utf-8")
    )
    values = schema["components"]["schemas"]["PaymentStatusEnum"]["enum"]
    assert "PAYMENT_PENDING" not in values
    assert "COD_PENDING" in values


# --------------------------------------------------------------------------- reports


def test_sales_summary_payment_pending(manager, shop):
    """P8-TC-SX-16: the sales summary counts a pay-later order in GMV and shows it as
    payment_pending until it is marked paid."""
    from apps.reports import registry
    from apps.stores.models import DarkStore

    order = place_self(manager, shop, mode="PAY_LATER").order
    day = timezone.localdate(timezone.now(), registry.ist())
    query = registry.ReportQuery(
        stores=DarkStore.objects.filter(pk=shop.store_model.pk), start=day, end=day
    )
    spec = registry.REPORTS["sales_summary"]

    def row():
        return dict(zip(spec.columns, next(iter(spec.build(query))), strict=True))

    assert row()["payment_pending"] == order.grand_total
    assert row()["gmv"] == order.grand_total
    to_packed(order, manager)
    services.complete_self_order(manager, order.pk)
    services.mark_staff_order_paid(manager, order.pk, mode="CASH")
    assert row()["payment_pending"] == D("0.00")


# --------------------------------------------------------------------------- all orders helper


def test_all_orders_filters_and_scope(make_staff, manager, shop, address, user):
    """P8-TC-SX-17: `all_orders` is store-scoped and filters by source, payment status,
    status, dates and search; `source` is annotated."""
    from apps.orders.tests.factories import OrderFactory

    staff_order = place_self(manager, shop, mode="PAY_LATER").order
    app_order = OrderFactory(store=shop.store_model, user=user, placed_at=timezone.now())
    OrderFactory(store=shop.other_store_model, placed_at=timezone.now())
    rows = list(services.all_orders(manager))
    assert {o.pk for o in rows} == {staff_order.pk, app_order.pk}
    sources = {o.pk: o.source for o in rows}
    assert sources == {staff_order.pk: OrderSource.STAFF, app_order.pk: OrderSource.APP}
    assert [o.pk for o in services.all_orders(manager, source="STAFF")] == [staff_order.pk]
    assert [o.pk for o in services.all_orders(manager, source="APP")] == [app_order.pk]
    pending = services.all_orders(manager, payment_status="PAYMENT_PENDING")
    assert [o.pk for o in pending] == [staff_order.pk]
    assert [o.pk for o in services.all_orders(manager, q=staff_order.order_number)] == [
        staff_order.pk
    ]
    assert [o.pk for o in services.all_orders(manager, q=PHONE[-6:])] == [staff_order.pk]
    today = timezone.localdate()
    assert services.all_orders(manager, date_from=today, date_to=today).count() == 2
    tomorrow = today + timedelta(days=1)
    assert not services.all_orders(manager, date_from=tomorrow).exists()
    assert services.all_orders(manager, status="PLACED").filter(pk=staff_order.pk).exists()
    assert not OrderItem.objects.filter(order=staff_order, price_overridden=True).exists()
    assert staff_order.fulfilment == Fulfilment.SELF


# --------------------------------------------------------------------------- remove offer


class TestRemoveOffer:
    """08 §2.2 "remove offer" (owner decision 2026-12-10): no free cartons on a staff order."""

    def test_default_keeps_the_free_carton(self, manager, shop, water):
        """P8-TC-SX-RO-01: without `remove_offer` the volume offer applies as before."""
        lines = [(water.one_litre.pk, 10)]
        state = services.staff_order_bill(manager, shop.store_model, lines, fulfilment="SELF")
        assert len(state.free_lines) == 1
        order = place_self(manager, shop, lines=lines).order
        assert order.items.filter(is_free=True).count() == 1
        assert not order.offer_removed

    def test_free_lines_go_in_preview_and_order(self, manager, shop, water):
        """P8-TC-SX-RO-02: preview and order have no free line, the paid lines and every total
        are unchanged, preview == order, only paid units reserved; recorded on the order, the
        creation history and the audit."""
        from apps.orders.tests.test_manual_orders import inv

        lines = [(water.one_litre.pk, 10)]
        normal = services.staff_order_bill(manager, shop.store_model, lines, fulfilment="SELF")
        state = services.staff_order_bill(
            manager, shop.store_model, lines, fulfilment="SELF", remove_offer=True
        )
        assert state.free_lines == []
        assert state.free_offer is None
        assert state.bill.free_items_value == D("0.00")
        for field in ("mrp_total", "item_total", "product_discount", "grand_total"):
            assert getattr(state.bill, field) == getattr(normal.bill, field)
        order = place_self(
            manager,
            shop,
            lines=lines,
            remove_offer=True,
            expected_grand_total=state.bill.grand_total,
        ).order
        assert order.offer_removed
        assert not order.items.filter(is_free=True).exists()
        assert order.items.get().quantity == 10
        for field in ("mrp_total", "item_total", "product_discount", "grand_total"):
            assert getattr(order, field) == getattr(state.bill, field)
        assert inv(shop, water.one_litre).reserved == 10
        assert "offer removed" in OrderStatusHistory.objects.get(order=order).note
        log = AuditLog.objects.get(action="order.staff_create", object_id=str(order.pk))
        assert log.changes["offer_removed"] is True

    def test_permission(self, ops, shop, water):
        """P8-TC-SX-RO-03: Ops (no `orders.set_custom_price`) is refused, preview and placement;
        nothing is created."""
        lines = [(water.one_litre.pk, 10)]
        with pytest.raises(PermissionDenied):
            services.staff_order_bill(
                ops, shop.store_model, lines, fulfilment="SELF", remove_offer=True
            )
        with pytest.raises(PermissionDenied):
            place_self(ops, shop, lines=lines, remove_offer=True)
        assert not Order.objects.exists()
        assert not place_self(ops, shop, lines=lines, remove_offer=False).order.offer_removed

    def test_items_unavailable_keeps_it_removed(self, manager, shop, water):
        """P8-TC-SX-RO-04: T8a recalculates from the stored lines: still no free carton."""
        from apps.orders import store_ops

        order = place_self(manager, shop, lines=[(water.one_litre.pk, 12)], remove_offer=True).order
        store_ops.accept_order(order.pk, by=manager)
        item = order.items.get()
        store_ops.mark_item_unavailable(order.pk, item.pk, unavailable=1, by=manager)
        order.refresh_from_db()
        assert not order.items.filter(is_free=True).exists()
        assert order.item_total == D("110.00") * 11
        assert order.offer_removed

    def test_same_token_other_offer_choice_is_refused(self, manager, shop, water):
        """P8-TC-SX-RO-05: the form token replays only the same request."""
        lines = [(water.one_litre.pk, 10)]
        place_self(manager, shop, lines=lines, idempotency_key="tok-ro-1")
        with pytest.raises(ValidationError):
            place_self(manager, shop, lines=lines, idempotency_key="tok-ro-1", remove_offer=True)


# --------------------------------------------------------------------------- remarks


class TestRemarks:
    """Staff remarks on the New order form, saved as `instructions.note` (no new field)."""

    def test_remarks_saved_as_the_note(self, manager, shop):
        """P8-TC-SX-RM-01: remarks are trimmed and saved as `{"chips": [], "note": ...}`."""
        order = place_self(manager, shop, remarks="  Call before coming, gate 2  ").order
        assert order.instructions == {"chips": [], "note": "Call before coming, gate 2"}
        log = AuditLog.objects.get(action="order.staff_create", object_id=str(order.pk))
        assert log.changes["remarks"] is True

    def test_blank_remarks_are_fine(self, manager, shop):
        """P8-TC-SX-RM-02: no remarks (or only spaces) keep the empty instructions shape."""
        plain = place_self(manager, shop).order
        assert plain.instructions == {"chips": [], "note": ""}
        spaces = place_self(manager, shop, phone="+919800000014", remarks="   ").order
        assert spaces.instructions == {"chips": [], "note": ""}

    def test_rider_order_keeps_remarks(self, manager, shop, address, user):
        """P8-TC-SX-RM-03: a rider order stores the remarks the same way."""
        order = place_rider(
            manager, shop, address_id=address.pk, phone=user.phone, remarks="Leave with guard"
        ).order
        assert order.instructions["note"] == "Leave with guard"

    def test_too_long_is_refused(self, manager, shop):
        """P8-TC-SX-RM-04: more than 500 characters is a `remarks` error; nothing is created."""
        place_self(manager, shop, phone="+919800000015", remarks="x" * 500)
        with pytest.raises(ValidationError) as exc:
            place_self(manager, shop, remarks="x" * 501)
        assert "remarks" in exc.value.error_dict
        assert Order.objects.count() == 1

    def test_same_token_other_remarks_is_refused(self, manager, shop):
        """P8-TC-SX-RM-05: the form token replays only the same request (remarks included);
        the same remarks replay the first order."""
        first = place_self(manager, shop, idempotency_key="tok-rm-1", remarks="One").order
        again = place_self(manager, shop, idempotency_key="tok-rm-1", remarks="One")
        assert (again.order.pk, again.created) == (first.pk, False)
        with pytest.raises(ValidationError):
            place_self(manager, shop, idempotency_key="tok-rm-1", remarks="Two")

    def test_blank_remarks_keep_the_old_fingerprint(self):
        """P8-TC-SX-RM-06: no remarks: the fingerprint is the one before remarks existed."""
        args = (1, "+919800000001", "SELF", "CASH", None, [])
        assert services.staff_request_fingerprint(*args) == services.staff_request_fingerprint(
            *args, remarks=""
        )
        assert services.staff_request_fingerprint(*args) != services.staff_request_fingerprint(
            *args, remarks="Hi"
        )
