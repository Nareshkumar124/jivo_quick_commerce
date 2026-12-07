"""Purchase price at stock inward in the admin (ADR 0005 §8, owner decision 2026-12-07).

- Bulk inward (CSV / paste): optional `unit_cost,bill_no` columns, a "Supplier bill no." once
  per inward, an editable price per line in the preview, pre-filled from the file or else the
  size's last purchase price; a price at or above the selling price shows a warning and is
  still saved. The CSV template has every column.
- Per-row "Adjust stock": inward takes a price (pre-filled) and a bill number; damage ignores
  the pre-filled price.
- Store Managers (not owners) do all of this; the price goes through `inventory.services`.
"""

import re
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accounts import roles
from apps.catalog.models import CostSource, VariantCost
from apps.catalog.tests.factories import VariantFactory
from apps.inventory.models import MovementType, StockMovement
from apps.inventory.tests.factories import stock
from apps.ops_console.tests.helpers import staff_in_role
from apps.stores.services import grant_store_access
from apps.stores.tests.factories import DarkStoreFactory

pytestmark = pytest.mark.django_db
D = Decimal
INWARD_URL = "admin:inventory_storeinventory_inward"


@pytest.fixture(autouse=True)
def _roles_synced():
    roles.sync_roles()


@pytest.fixture
def shop():
    own = DarkStoreFactory(code="PP-01")
    oil = VariantFactory(sku="PP-OIL", selling_price=D("200.00"), mrp=D("250.00"))
    chia = VariantFactory(sku="PP-CHIA", selling_price=D("90.00"), mrp=D("100.00"))
    return {"own": own, "oil": oil, "chia": chia, "oil_row": stock(own, oil, 10)}


def manager_of(store):
    user = staff_in_role(roles.STORE_MANAGER)
    grant_store_access(user, store)
    return user


def upload(text: str) -> SimpleUploadedFile:
    return SimpleUploadedFile("inward.csv", text.encode("utf-8-sig"), content_type="text/csv")


def past_inward(store, variant, price):
    """An earlier priced inward (a ledger row; the ledger is append-only)."""
    return StockMovement.objects.create(
        store=store,
        variant=variant,
        delta=1,
        type=MovementType.INWARD,
        reason="old GRN",
        on_hand_after=1,
        unit_cost=D(price),
    )


def inward_rows(store):
    """The inward rows the test itself posted (not the fixtures' stock or earlier inward)."""
    return StockMovement.objects.filter(
        store=store, type=MovementType.INWARD, reason__startswith="GRN "
    )


class TestBulkInwardPrices:
    def test_preview_prefills_last_price_and_keeps_the_files(self, client, shop):
        past_inward(shop["own"], shop["oil"], "120.00")
        client.force_login(manager_of(shop["own"]))
        response = client.post(
            reverse(INWARD_URL),
            {
                "store": shop["own"].pk,
                "file": upload("sku,quantity,unit_cost\nPP-OIL,5,\nPP-CHIA,4,40.50\n"),
                "reason": "GRN 1",
                "bill_no": "INV-77",
            },
        )
        assert response.status_code == 200
        preview = {row.sku: row for row in response.context["preview"]}
        assert preview["PP-OIL"].unit_cost == D("120.00")
        assert not preview["PP-OIL"].from_file
        assert preview["PP-CHIA"].unit_cost == D("40.50")
        assert preview["PP-CHIA"].from_file
        page = response.content.decode()
        assert 'name="unit_cost_1"' in page
        assert 'value="120.00"' in page
        assert 'name="unit_cost_2"' in page
        assert 'value="40.50"' in page
        assert "Last purchase price" in page
        assert 'data-testid="inward-bill-no"' in page
        assert "INV-77" in page
        # A dry run: nothing saved, no new cost.
        assert not inward_rows(shop["own"]).exists()
        assert not VariantCost.objects.filter(source=CostSource.INWARD).exists()

    def test_confirm_saves_edited_prices_and_bill_no(self, client, shop):
        client.force_login(manager_of(shop["own"]))
        response = client.post(
            reverse(INWARD_URL),
            {
                "confirm": "yes",
                "store": shop["own"].pk,
                "reason": "GRN 2",
                "bill_no": "INV-9",
                "payload": "sku,quantity,unit_cost,bill_no\nPP-OIL,5,100.00,\nPP-CHIA,4,,\n",
                "unit_cost_1": "111.25",
                "unit_cost_2": "",
            },
        )
        assert response.status_code == 302
        oil = inward_rows(shop["own"]).get(variant=shop["oil"])
        chia = inward_rows(shop["own"]).get(variant=shop["chia"])
        assert (oil.delta, oil.unit_cost, oil.bill_no) == (5, D("111.25"), "INV-9")
        assert (chia.unit_cost, chia.bill_no) == (None, "INV-9")
        cost = VariantCost.objects.get(variant=shop["oil"], source=CostSource.INWARD)
        assert cost.unit_cost == D("111.25")
        assert not VariantCost.objects.filter(variant=shop["chia"]).exists()

    def test_price_at_or_above_selling_price_warns_and_still_saves(self, client, shop):
        client.force_login(manager_of(shop["own"]))
        preview = client.post(
            reverse(INWARD_URL),
            {"store": shop["own"].pk, "pasted": "PP-CHIA,2,95.00", "reason": "GRN 3"},
        )
        assert preview.status_code == 200
        assert preview.context["preview"][0].warning
        assert 'data-testid="inward-warning-1"' in preview.content.decode()
        response = client.post(
            reverse(INWARD_URL),
            {
                "confirm": "yes",
                "store": shop["own"].pk,
                "reason": "GRN 3",
                "payload": "sku,quantity,unit_cost\nPP-CHIA,2,95.00\n",
                "unit_cost_1": "95.00",
            },
            follow=True,
        )
        assert inward_rows(shop["own"]).get().unit_cost == D("95.00")
        texts = [str(message) for message in response.context["messages"]]
        assert any(text.startswith("Saved, but check:") for text in texts)

    def test_bad_price_is_reported_per_line_and_nothing_saved(self, client, shop):
        client.force_login(manager_of(shop["own"]))
        response = client.post(
            reverse(INWARD_URL),
            {
                "confirm": "yes",
                "store": shop["own"].pk,
                "reason": "GRN 4",
                "payload": "sku,quantity\nPP-OIL,5\n",
                "unit_cost_1": "12.345",
            },
        )
        assert response.status_code == 200
        assert "line 1: Use at most 2 decimals." in response.content.decode()
        assert not inward_rows(shop["own"]).exists()

    def test_preview_round_trip_with_prefilled_price(self, client, shop):
        """The rendered preview's inputs are exactly what the confirm needs; the pre-filled
        price is saved."""
        import html

        past_inward(shop["own"], shop["oil"], "130.00")
        client.force_login(manager_of(shop["own"]))
        page = client.post(
            reverse(INWARD_URL),
            {"store": shop["own"].pk, "pasted": "PP-OIL,3", "reason": "GRN 5", "bill_no": "B1"},
        ).content.decode()
        form = page[page.index('data-testid="inward-preview"') :]
        data = {
            name: html.unescape(value)
            for name, value in re.findall(
                r'<input type="hidden" name="(\w+)" value="([^"]*)"', form
            )
        }
        data.update(re.findall(r'name="(unit_cost_\d+)"\s+value="([^"]*)"', form))
        data["payload"] = html.unescape(
            re.search(r'<textarea name="payload"[^>]*>(.*?)</textarea>', form, re.S).group(1)
        )
        assert client.post(reverse(INWARD_URL), data).status_code == 302
        row = inward_rows(shop["own"]).get()
        assert (row.unit_cost, row.bill_no) == (D("130.00"), "B1")

    def test_csv_template_lists_every_column(self, client, shop):
        client.force_login(manager_of(shop["own"]))
        response = client.get(reverse(INWARD_URL), {"template": "csv"})
        assert response.status_code == 200
        assert response["Content-Type"].startswith("text/csv")
        body = response.content.decode("utf-8-sig")
        assert body.strip() == "sku,quantity,unit_cost,bill_no"
        page = client.get(reverse(INWARD_URL)).content.decode()
        assert "unit_cost" in page
        assert "bill_no" in page
        assert 'data-testid="inward-template-link"' in page

    def test_template_is_refused_to_roles_without_inward(self, client, shop):
        user = staff_in_role(roles.STORE_STAFF)
        grant_store_access(user, shop["own"])
        client.force_login(user)
        assert client.get(reverse(INWARD_URL), {"template": "csv"}).status_code == 403


class TestAdjustInwardPrice:
    def url(self, row):
        return reverse("admin:inventory_storeinventory_adjust", args=[row.pk])

    def test_form_prefills_last_purchase_price(self, client, shop):
        past_inward(shop["own"], shop["oil"], "118.40")
        client.force_login(manager_of(shop["own"]))
        response = client.get(self.url(shop["oil_row"]))
        assert response.status_code == 200
        assert response.context["form"].initial["unit_cost"] == "118.40"
        page = response.content.decode()
        assert 'data-testid="inward-price-fields"' in page
        assert 'value="118.40"' in page

    def test_inward_with_price_and_bill_saves_both(self, client, shop):
        client.force_login(manager_of(shop["own"]))
        response = client.post(
            self.url(shop["oil_row"]),
            {
                "kind": "inward",
                "quantity": "6",
                "reason": "GRN 6",
                "unit_cost": "121.00",
                "bill_no": "S-55",
            },
        )
        assert response.status_code == 302
        row = inward_rows(shop["own"]).get()
        assert (row.delta, row.unit_cost, row.bill_no) == (6, D("121.00"), "S-55")
        assert VariantCost.objects.get(source=CostSource.INWARD).unit_cost == D("121.00")

    def test_damage_ignores_the_prefilled_price(self, client, shop):
        client.force_login(manager_of(shop["own"]))
        response = client.post(
            self.url(shop["oil_row"]),
            {"kind": "damage", "quantity": "1", "reason": "broken", "unit_cost": "121.00"},
        )
        assert response.status_code == 302
        damage = StockMovement.objects.get(store=shop["own"], type=MovementType.DAMAGE)
        assert damage.bill_no == ""
        assert not VariantCost.objects.filter(source=CostSource.INWARD).exists()

    def test_bad_price_shows_on_the_field(self, client, shop):
        client.force_login(manager_of(shop["own"]))
        response = client.post(
            self.url(shop["oil_row"]),
            {"kind": "inward", "quantity": "2", "reason": "GRN 7", "unit_cost": "abc"},
        )
        assert response.status_code == 200
        assert response.context["form"].errors["unit_cost"]
        assert not inward_rows(shop["own"]).exists()

    def test_warning_when_price_not_below_selling_price(self, client, shop):
        client.force_login(manager_of(shop["own"]))
        response = client.post(
            self.url(shop["oil_row"]),
            {"kind": "inward", "quantity": "1", "reason": "GRN 8", "unit_cost": "200.00"},
            follow=True,
        )
        assert inward_rows(shop["own"]).get().unit_cost == D("200.00")
        texts = [str(message) for message in response.context["messages"]]
        assert any(text.startswith("Saved, but check:") for text in texts)
