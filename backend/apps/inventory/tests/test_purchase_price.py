"""Purchase price at stock inward (ADR 0005 §8, 08 §10, owner option A): an INWARD may carry the
purchase price per unit and the supplier bill number; the price becomes the size's cost from that
moment. Test case ids P8-TC-PL-20 onwards (continuing the cost feature's P8-TC-PL-nn)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.accounts import roles
from apps.accounts.tests.factories import StaffUserFactory, SuperUserFactory
from apps.catalog import costs
from apps.catalog.models import CostSource, VariantCost
from apps.catalog.tests.factories import VariantFactory
from apps.core.models import AuditLog
from apps.inventory import services
from apps.inventory.models import MovementType, StockMovement, StoreInventory
from apps.inventory.services import InwardRow
from apps.inventory.tests.factories import stock
from apps.stores.services import grant_store_access
from apps.stores.tests.factories import DarkStoreFactory

pytestmark = pytest.mark.django_db
D = Decimal
INWARD, DAMAGE = MovementType.INWARD, MovementType.DAMAGE


def role_user(role, *stores):
    user = StaffUserFactory()
    user.groups.add(Group.objects.get(name=role))
    for store in stores:
        grant_store_access(user, store)
    return user


@pytest.fixture
def store():
    return DarkStoreFactory()


@pytest.fixture
def variant():
    return VariantFactory(selling_price=D("200.00"), mrp=D("250.00"))


@pytest.fixture
def owner():
    return role_user(roles.SUPER_ADMIN)


def inward(store, variant, quantity=10, **kwargs):
    return services.adjust_stock(
        store=store,
        variant=variant,
        delta=quantity,
        movement_type=INWARD,
        reason="GRN 1",
        **kwargs,
    )


class TestSingleInward:
    def test_price_creates_cost_and_movement(self, store, variant):
        """P8-TC-PL-20: an inward with a price stores it (and the bill) on the movement and adds
        a VariantCost (source INWARD) effective now, audited like a cost change."""
        actor = role_user(roles.STORE_MANAGER, store)
        before = timezone.now()
        movement = inward(store, variant, 12, unit_cost="150.50", bill_no=" B-77 ", actor=actor)
        assert (movement.unit_cost, movement.bill_no, movement.cost_warning) == (
            D("150.50"),
            "B-77",
            "",
        )
        row = VariantCost.objects.get(variant=variant)
        assert row.unit_cost == D("150.50")
        assert row.source == CostSource.INWARD
        assert row.note == f"Inward {store.code} bill B-77"
        assert row.created_by == actor
        assert before <= row.effective_from <= timezone.now()
        assert costs.cost_at(variant.pk, timezone.now()) == D("150.50")
        log = AuditLog.objects.get(action="catalog.cost_set")
        assert log.actor == actor
        assert log.changes["source"] == "INWARD"
        assert log.changes["cost_id"] == row.pk
        assert "B-77" not in str(log.changes)  # no free text in the audit

    def test_no_price_changes_no_cost(self, store, variant):
        """P8-TC-PL-20: without a price the inward works as before (no cost row)."""
        movement = inward(store, variant, 5, unit_cost="", bill_no="B-1")
        assert movement.unit_cost is None
        assert movement.bill_no == "B-1"
        assert movement.cost_warning == ""
        assert not VariantCost.objects.exists()
        assert StoreInventory.objects.get(store=store, variant=variant).on_hand == 5

    def test_note_without_bill_and_decimal_price(self, store, variant):
        inward(store, variant, unit_cost=D("99.9"))
        row = VariantCost.objects.get()
        assert (row.unit_cost, row.note, row.created_by) == (
            D("99.90"),
            f"Inward {store.code}",
            None,
        )

    def test_newest_inward_becomes_the_cost(self, store, variant):
        """P8-TC-PL-20: each priced inward replaces the cost from its moment; old rows stay."""
        inward(store, variant, unit_cost="140.00")
        inward(DarkStoreFactory(), variant, unit_cost="145.00")
        assert VariantCost.objects.filter(variant=variant).count() == 2
        assert costs.cost_at(variant.pk, timezone.now()) == D("145.00")

    @pytest.mark.parametrize(
        ("value", "message"),
        [
            ("abc", "Enter the cost as a number"),
            ("0", "above 0"),
            ("-5", "Enter the cost as a number"),
            ("1.234", "at most 2 decimals"),
            ("2000000", "at most"),
        ],
    )
    def test_bad_price_rejected(self, store, variant, value, message):
        """P8-TC-PL-23: a bad price is a form error; no stock, movement or cost is written."""
        with pytest.raises(ValidationError) as error:
            inward(store, variant, unit_cost=value)
        assert message.lower() in str(error.value.message_dict["unit_cost"]).lower()
        assert not StockMovement.objects.exists()
        assert not VariantCost.objects.exists()

    def test_bill_no_too_long(self, store, variant):
        with pytest.raises(ValidationError) as error:
            inward(store, variant, bill_no="X" * 65)
        assert "bill_no" in error.value.message_dict
        assert not StockMovement.objects.exists()

    def test_price_only_for_inward(self, store, variant):
        stock(store, variant, 10)
        for kwargs in ({"unit_cost": "10.00"}, {"bill_no": "B-1"}):
            with pytest.raises(ValidationError) as error:
                services.adjust_stock(
                    store=store,
                    variant=variant,
                    delta=-1,
                    movement_type=DAMAGE,
                    reason="broken",
                    **kwargs,
                )
            assert "unit_cost" in error.value.message_dict
        assert not VariantCost.objects.exists()

    def test_price_at_or_above_selling_price_warns(self, store, variant):
        """P8-TC-PL-24: a price at or above the selling price is saved, with a warning."""
        movement = inward(store, variant, unit_cost="200.00")
        assert "not below the selling price 200.00" in movement.cost_warning
        assert VariantCost.objects.get().unit_cost == D("200.00")
        assert inward(store, variant, unit_cost="250").cost_warning
        assert inward(store, variant, unit_cost="199.99").cost_warning == ""

    def test_damage_rows_keep_the_loss_cost(self, store, variant):
        """DAMAGE rows still snapshot the cost (now the inward price) and carry no bill."""
        inward(store, variant, unit_cost="120.00")
        movement = services.adjust_stock(
            store=store, variant=variant, delta=-2, movement_type=DAMAGE, reason="broken"
        )
        assert (movement.unit_cost, movement.bill_no, movement.cost_warning) == (
            D("120.00"),
            "",
            "",
        )


class TestBatchInward:
    def test_per_line_prices_dict_and_bill(self, store):
        """P8-TC-PL-21: CSV-style rows with and without a price; a line's price wins over the
        dict; the batch bill number fills lines without one."""
        one, two, three = (VariantFactory(selling_price=D("100.00")) for _ in range(3))
        movements = services.apply_inward_batch(
            store=store,
            rows=[
                InwardRow(one.sku, 5, unit_cost="40.00", bill_no="B-9"),
                InwardRow(two.sku, 6),
                InwardRow(three.sku, 7, unit_cost=""),
            ],
            reason="GRN 2",
            unit_costs={two.pk: "55.50", one.pk: "1.00"},
            bill_no="B-1",
        )
        by_variant = {m.variant_id: m for m in movements}
        assert (by_variant[one.pk].unit_cost, by_variant[one.pk].bill_no) == (D("40.00"), "B-9")
        assert (by_variant[two.pk].unit_cost, by_variant[two.pk].bill_no) == (D("55.50"), "B-1")
        assert (by_variant[three.pk].unit_cost, by_variant[three.pk].bill_no) == (None, "B-1")
        assert dict(VariantCost.objects.values_list("variant_id", "unit_cost")) == {
            one.pk: D("40.00"),
            two.pk: D("55.50"),
        }
        assert set(VariantCost.objects.values_list("source", flat=True)) == {CostSource.INWARD}
        assert all(m.cost_warning == "" for m in movements)

    def test_without_prices_as_before(self, store, variant):
        """P8-TC-PL-21: `sku,quantity` rows only: stock in, no cost."""
        movements = services.apply_inward_batch(
            store=store, rows=[InwardRow(variant.sku, 3)], reason="GRN"
        )
        assert movements[0].unit_cost is None
        assert movements[0].bill_no == ""
        assert not VariantCost.objects.exists()

    def test_bad_price_rejects_the_whole_batch(self, store):
        """P8-TC-PL-23: every bad line is reported; nothing is saved."""
        one, two = VariantFactory(), VariantFactory()
        with pytest.raises(ValidationError) as error:
            services.apply_inward_batch(
                store=store,
                rows=[
                    InwardRow(one.sku, 1, unit_cost="12.345"),
                    InwardRow(two.sku, 1, unit_cost="0"),
                    InwardRow(one.sku, 1, bill_no="Y" * 70),
                ],
                reason="GRN",
            )
        messages = error.value.message_dict["rows"]
        assert messages[0].startswith("line 1:")
        assert "2 decimals" in messages[0]
        assert messages[1].startswith("line 2:")
        assert "above 0" in messages[1]
        assert messages[2].startswith("line 3:")
        assert "bill number" in messages[2]
        assert not StockMovement.objects.exists()
        assert not VariantCost.objects.exists()

    def test_bad_dict_price_and_batch_bill(self, store, variant):
        with pytest.raises(ValidationError) as error:
            services.apply_inward_batch(
                store=store,
                rows=[InwardRow(variant.sku, 1)],
                reason="GRN",
                unit_costs={variant.pk: "free"},
            )
        assert error.value.message_dict["rows"][0].startswith("line 1:")
        with pytest.raises(ValidationError) as error:
            services.apply_inward_batch(
                store=store, rows=[InwardRow(variant.sku, 1)], reason="GRN", bill_no="Z" * 65
            )
        assert "bill_no" in error.value.message_dict

    def test_same_size_twice_later_line_wins(self, store, variant):
        services.apply_inward_batch(
            store=store,
            rows=[
                InwardRow(variant.sku, 1, unit_cost="100.00"),
                InwardRow(variant.sku, 1, unit_cost="110.00"),
            ],
            reason="GRN",
        )
        assert costs.cost_at(variant.pk, timezone.now()) == D("110.00")

    def test_warning_in_batch(self, store, variant):
        """P8-TC-PL-24: the batch saves a price above the selling price and flags that line."""
        movements = services.apply_inward_batch(
            store=store, rows=[InwardRow(variant.sku, 1, unit_cost="300")], reason="GRN"
        )
        assert movements[0].cost_warning
        assert VariantCost.objects.get().unit_cost == D("300.00")


class TestCsv:
    def test_old_header_still_works(self):
        """P8-TC-PL-22: `sku,quantity` with or without the header row."""
        assert services.parse_inward_csv("sku,quantity\nJV-1,5\r\nJV-2,7\n") == [
            InwardRow("JV-1", 5),
            InwardRow("JV-2", 7),
        ]
        assert services.parse_inward_csv("JV-1,5") == [InwardRow("JV-1", 5)]

    def test_price_and_bill_columns(self):
        """P8-TC-PL-22: optional `unit_cost,bill_no` columns, by header (any order) or by
        position; empty cells mean not given."""
        text = '﻿SKU,Quantity,unit_cost,bill_no\nJV-1,5,"1,250.50",B-1\nJV-2,3,,\n'
        assert services.parse_inward_csv(text) == [
            InwardRow("JV-1", 5, D("1250.50"), "B-1"),
            InwardRow("JV-2", 3, None, ""),
        ]
        assert services.parse_inward_csv("bill_no,quantity,sku\nB-5,2,JV-3\n") == [
            InwardRow("JV-3", 2, None, "B-5")
        ]
        assert services.parse_inward_csv("JV-1,5,10\nJV-2,1,11.5,B-2\n") == [
            InwardRow("JV-1", 5, D("10.00"), ""),
            InwardRow("JV-2", 1, D("11.50"), "B-2"),
        ]

    def test_csv_rows_apply(self, store, variant):
        """P8-TC-PL-22: parsed rows go through the batch and set the cost."""
        rows = services.parse_inward_csv(f"sku,quantity,unit_cost\n{variant.sku},4,80\n")
        services.apply_inward_batch(store=store, rows=rows, reason="GRN")
        assert VariantCost.objects.get().unit_cost == D("80.00")
        assert StockMovement.objects.get().unit_cost == D("80.00")

    @pytest.mark.parametrize(
        ("text", "message"),
        [
            ("", "no rows"),
            ("sku,quantity\n", "no rows"),
            ("sku,qty\nJV,1\n", "first row must name"),
            ("sku,quantity,price\nJV,1,2\n", "first row must name"),
            ("sku,quantity,quantity\nJV,1,2\n", "first row must name"),
            ("sku,quantity\nJV,1,2\n", "line 1: expected 2 values"),
            ("JV\n", "line 1: expected 2 to 4 values"),
            ("JV,1,2,3,4\n", "line 1: expected 2 to 4 values"),
            (",4\n", "line 1: the SKU is empty"),
            ("JV,-4\n", "line 1: the quantity"),
            ("JV,4,abc\n", "line 1: Enter the cost"),
            ("JV,4,0\n", "line 1: The cost must be above 0"),
            ("JV,4,1.555\n", "line 1: Use at most 2 decimals"),
            (f"JV,4,1,{'B' * 65}\n", "line 1: The bill number"),
        ],
    )
    def test_bad_csv(self, text, message):
        """P8-TC-PL-23: bad files and bad prices are reported per line."""
        with pytest.raises(ValidationError) as error:
            services.parse_inward_csv(text)
        assert message.lower() in " ".join(error.value.messages).lower()

    def test_unreadable_csv(self):
        with pytest.raises(ValidationError, match="could not be read"):
            services.parse_inward_csv('"' + "A" * 200_000 + '",1')

    def test_row_limit(self):
        with pytest.raises(ValidationError, match="At most 2 rows"):
            services.parse_inward_csv("A,1\nB,1\nC,1\n", max_rows=2)

    def test_round_trip(self):
        rows = [InwardRow("JV-1", 5, D("10.5"), "B,1"), InwardRow("JV-2", 1)]
        text = services.inward_rows_to_csv(rows)
        assert text.splitlines()[0] == "sku,quantity,unit_cost,bill_no"
        assert services.parse_inward_csv(text) == [
            InwardRow("JV-1", 5, D("10.50"), "B,1"),
            InwardRow("JV-2", 1, None, ""),
        ]


class TestLastPurchasePrices:
    def test_latest_inward_else_cost_now(self, store, variant):
        """P8-TC-PL-25: the newest priced inward (any store), else the current cost; sizes with
        neither are left out."""
        fallback, nothing = VariantFactory(), VariantFactory()
        VariantCost.objects.create(
            variant=fallback, unit_cost=D("33.00"), effective_from=timezone.now()
        )
        inward(store, variant, unit_cost="70.00")
        inward(DarkStoreFactory(), variant, unit_cost="75.00")
        inward(store, variant)  # no price: does not hide the last one
        found = costs.last_purchase_prices([variant.pk, fallback.pk, nothing.pk, variant.pk])
        assert found == {variant.pk: D("75.00"), fallback.pk: D("33.00")}
        assert costs.last_purchase_prices([]) == {}

    def test_two_queries_at_most(self, django_assert_max_num_queries, variant):
        with django_assert_max_num_queries(2):
            costs.last_purchase_prices([variant.pk])


class TestPurchaseHistory:
    def test_owner_sees_priced_inward_rows(self, store, variant, owner):
        """P8-TC-PL-26: only INWARD rows with a price, newest first, with filters."""
        other_store, other_variant = DarkStoreFactory(), VariantFactory()
        first = inward(store, variant, unit_cost="10.00", bill_no="B-1")
        inward(store, variant)  # no price: not a purchase row
        services.adjust_stock(
            store=store, variant=variant, delta=-1, movement_type=DAMAGE, reason="broken"
        )
        second = inward(other_store, other_variant, unit_cost="20.00")
        rows = services.purchase_history(owner)
        assert list(rows) == [second, first]
        assert list(services.purchase_history(owner, store=store)) == [first]
        assert list(services.purchase_history(owner, store=other_store.pk)) == [second]
        assert list(services.purchase_history(owner, variant=other_variant)) == [second]
        today = timezone.localdate()
        assert list(services.purchase_history(owner, date_from=today, date_to=today)) == [
            second,
            first,
        ]
        assert not services.purchase_history(owner, date_to=today - timedelta(days=1)).exists()
        assert not services.purchase_history(owner, date_from=today + timedelta(days=1)).exists()
        now = timezone.now()
        assert services.purchase_history(owner, date_from=now - timedelta(hours=1), date_to=now)
        assert not services.purchase_history(
            owner, date_from=date(2000, 1, 1), date_to=now - timedelta(hours=1)
        )

    def test_superuser_sees_all(self, store, variant):
        inward(store, variant, unit_cost="10.00")
        assert services.purchase_history(SuperUserFactory()).count() == 1

    @pytest.mark.parametrize(
        "role",
        [
            roles.STORE_MANAGER,
            roles.STORE_STAFF,
            roles.OPS,
            roles.CATALOG_MANAGER,
            roles.FINANCE,
            roles.SUPPORT,
        ],
    )
    def test_other_roles_denied(self, store, role):
        """P8-TC-PL-26: everyone but owners gets PermissionDenied (viewing stays owner-only)."""
        with pytest.raises(PermissionDenied):
            services.purchase_history(role_user(role, store))

    def test_anonymous_and_customer_denied(self):
        from django.contrib.auth.models import AnonymousUser

        from apps.accounts.tests.factories import UserFactory

        for user in (AnonymousUser(), UserFactory(), None):
            with pytest.raises(PermissionDenied):
                services.purchase_history(user)

    def test_store_scoped_owner(self, store, variant):
        """P8-TC-PL-26: a cost viewer who is also in a store-scoped role sees only their
        stores (the stricter role wins, like every store list)."""
        other = DarkStoreFactory()
        mine = inward(store, variant, unit_cost="10.00")
        inward(other, variant, unit_cost="11.00")
        user = role_user(roles.SUPER_ADMIN, store)
        user.groups.add(Group.objects.get(name=roles.STORE_MANAGER))
        assert list(services.purchase_history(user)) == [mine]
        assert not services.purchase_history(user, store=other).exists()
