"""Cost snapshots (ADR 0005, 08 §10): order lines get `unit_cost` at placement (T1, T2, T2s),
paid lines and free cartons alike, null when no cost exists; DAMAGE and AUDIT_ADJUSTMENT stock
movements get it when written. Bills and prices are unchanged, and no API shows a cost.
Test case ids P8-TC-PL-nn."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.db import transaction
from django.utils import timezone

from apps.accounts import roles
from apps.accounts.tests.factories import StaffUserFactory
from apps.catalog.models import VariantCost
from apps.inventory import services as inventory
from apps.inventory.models import MovementType, StockMovement
from apps.orders import services
from apps.orders.choices import Fulfilment
from apps.orders.models import Order
from apps.stores.services import grant_store_access

pytestmark = pytest.mark.django_db
D = Decimal


def cost(variant, amount, when=None):
    return VariantCost.objects.create(
        variant=variant,
        unit_cost=D(amount),
        effective_from=when or timezone.now() - timedelta(days=1),
    )


def costs_of(order) -> list[tuple]:
    return [(item.variant_id, item.is_free, item.unit_cost) for item in order.items.order_by("id")]


@pytest.fixture
def manager(shop):
    user = StaffUserFactory()
    user.groups.add(Group.objects.get(name=roles.STORE_MANAGER))
    grant_store_access(user, shop.store_model)
    return user


class TestOrderSnapshot:
    def test_cod_order_snapshots_cost_and_missing_cost(self, checkout, shop):
        """P8-TC-PL-06: T2 snapshots each line's cost at placement; a size without a cost is
        null (cost missing), never 0. The bill is the same as without costs."""
        cost(shop.canola_1l, "180.00", timezone.now() - timedelta(days=10))
        cost(shop.canola_1l, "190.00")  # the current one
        cost(shop.chia, "60.00", timezone.now() + timedelta(days=1))  # not yet in force
        checkout.fill((shop.canola_1l, 2), (shop.chia, 1))
        bill = checkout.cart()["bill"]
        placement = checkout.place("COD")
        order = Order.objects.get(pk=placement["order"]["id"])
        assert costs_of(order) == [
            (shop.canola_1l.pk, False, D("190.00")),
            (shop.chia.pk, False, None),
        ]
        assert str(order.grand_total) == bill["grand_total"]
        assert "unit_cost" not in str(placement)
        detail = checkout.client.get(f"/api/v1/orders/{order.pk}/").json()
        assert "unit_cost" not in str(detail)
        assert "190.00" not in str(detail)

    def test_later_cost_change_keeps_the_snapshot(self, checkout, shop):
        """P8-TC-PL-06: a new cost never changes a placed order's snapshot."""
        cost(shop.canola_1l, "180.00")
        checkout.fill((shop.canola_1l, 1))
        order = Order.objects.get(pk=checkout.place("COD")["order"]["id"])
        cost(shop.canola_1l, "250.00", timezone.now())
        assert order.items.get().unit_cost == D("180.00")

    def test_online_order_snapshots_at_t1(self, checkout, shop):
        """P8-TC-PL-06: T1 takes the cost at placement; T3 (capture) does not re-snapshot."""
        cost(shop.canola_1l, "180.00")
        checkout.fill((shop.canola_1l, 1))
        placement = checkout.place("ONLINE")
        order = Order.objects.get(pk=placement["order"]["id"])
        assert order.items.get().unit_cost == D("180.00")
        cost(shop.canola_1l, "200.00", timezone.now())
        checkout.verify(placement)
        assert order.items.get().unit_cost == D("180.00")

    def test_free_cartons_get_the_cost_too(self, checkout, shop, water):
        """P8-TC-PL-07: free cartons (ADR 0002) carry the cost: they are a real cost."""
        cost(water.one_litre, "70.00")
        checkout.fill((water.one_litre, 10))
        order = Order.objects.get(pk=checkout.place("COD")["order"]["id"])
        assert costs_of(order) == [
            (water.one_litre.pk, False, D("70.00")),
            (water.one_litre.pk, True, D("70.00")),
        ]

    def test_staff_orders_snapshot_cost(self, manager, shop):
        """P8-TC-PL-08: T2s orders (SELF and RIDER) snapshot like app orders."""
        cost(shop.canola_1l, "175.00")
        order = services.place_staff_order(
            manager,
            shop.store_model,
            customer_phone="+919812345678",
            customer_name="Ravi Kumar",
            lines=[
                {"variant_id": shop.canola_1l.pk, "quantity": 2},
                {"variant_id": shop.flax.pk, "quantity": 1},
            ],
            fulfilment=Fulfilment.SELF,
            payment_mode="CASH",
        ).order
        assert costs_of(order) == [
            (shop.canola_1l.pk, False, D("175.00")),
            (shop.flax.pk, False, None),
        ]


class TestStockMovementSnapshot:
    def test_damage_and_audit_rows_get_the_cost(self, shop):
        """P8-TC-PL-09: DAMAGE and AUDIT_ADJUSTMENT rows snapshot the cost; INWARD does not."""
        cost(shop.canola_1l, "180.00")
        store, variant = shop.store_model, shop.canola_1l
        inward = inventory.adjust_stock(
            store=store, variant=variant, delta=5, movement_type=MovementType.INWARD, reason="in"
        )
        damage = inventory.adjust_stock(
            store=store, variant=variant, delta=-2, movement_type=MovementType.DAMAGE, reason="leak"
        )
        audit = inventory.set_counted_stock(store=store, variant=variant, counted=10, reason="cnt")
        assert inward.unit_cost is None
        assert damage.unit_cost == D("180.00")
        assert audit.unit_cost == D("180.00")
        missing = inventory.adjust_stock(
            store=store, variant=shop.chia, delta=-1, movement_type=MovementType.DAMAGE, reason="x"
        )
        assert missing.unit_cost is None

    def test_damaged_returned_units_get_the_cost(self, shop):
        """P8-TC-PL-09: T14 damaged units (RETURN then DAMAGE) carry the cost on the DAMAGE."""
        cost(shop.canola_1l, "180.00")
        order = _picked_up_order(shop)
        with transaction.atomic():
            inventory.receive_returned_units(order, [(shop.canola_1l.pk, 1, 1)])
        rows = StockMovement.objects.filter(order=order).exclude(type=MovementType.SALE)
        assert {(row.type, row.delta, row.unit_cost) for row in rows} == {
            (MovementType.RETURN, 2, None),
            (MovementType.DAMAGE, -1, D("180.00")),
        }


def _picked_up_order(shop):
    """An order whose 2 units of canola 1 L were committed (SALE), as after T9."""
    from apps.orders.tests.factories import OrderFactory

    order = OrderFactory(store=shop.store_model)
    reserve = inventory.ReservationLine(shop.canola_1l.pk, 2, 5, 1)
    with transaction.atomic():
        inventory.reserve(order, shop.store_model.pk, [reserve])
        inventory.commit_reservations(order)
    return order


def test_damaged_returns_look_costs_up_once(shop):
    """Review fix: T14 damaged units of several sizes get their costs from one batched lookup."""
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    cost(shop.canola_1l, "180.00")
    cost(shop.chia, "60.00")
    from apps.orders.tests.factories import OrderFactory

    order = OrderFactory(store=shop.store_model)
    lines = [
        inventory.ReservationLine(shop.canola_1l.pk, 2, 5, 1),
        inventory.ReservationLine(shop.chia.pk, 2, 5, 1),
    ]
    with transaction.atomic():
        inventory.reserve(order, shop.store_model.pk, lines)
        inventory.commit_reservations(order)
    with CaptureQueriesContext(connection) as queries, transaction.atomic():
        inventory.receive_returned_units(order, [(shop.canola_1l.pk, 0, 1), (shop.chia.pk, 0, 2)])
    cost_queries = [q for q in queries.captured_queries if "catalog_variantcost" in q["sql"]]
    assert len(cost_queries) == 1
    damaged = StockMovement.objects.filter(order=order, type=MovementType.DAMAGE)
    assert {(row.variant_id, row.unit_cost) for row in damaged} == {
        (shop.canola_1l.pk, D("180.00")),
        (shop.chia.pk, D("60.00")),
    }


class TestInwardPurchasePrice:
    def test_order_after_inward_uses_the_purchase_price(self, checkout, shop):
        """P8-TC-PL-27 (ADR 0005 §8): a priced inward becomes the size's cost from that moment,
        so an order placed after it snapshots the purchase price (and the P&L's history lookup
        gives the same); an order placed before keeps its old cost."""
        from apps.catalog.costs import CostBook

        cost(shop.canola_1l, "180.00")
        checkout.fill((shop.canola_1l, 1))
        before = Order.objects.get(pk=checkout.place("COD")["order"]["id"])
        inventory.adjust_stock(
            store=shop.store_model,
            variant=shop.canola_1l,
            delta=24,
            movement_type=MovementType.INWARD,
            reason="GRN 5",
            unit_cost="172.40",
            bill_no="B-5",
        )
        checkout.fill((shop.canola_1l, 1))
        after = Order.objects.get(pk=checkout.place("COD")["order"]["id"])
        assert before.items.get().unit_cost == D("180.00")
        assert after.items.get().unit_cost == D("172.40")
        assert CostBook([shop.canola_1l.pk]).at(shop.canola_1l.pk, after.placed_at) == D("172.40")
