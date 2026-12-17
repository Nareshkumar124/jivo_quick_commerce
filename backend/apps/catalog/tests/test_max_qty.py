"""Per-variant maximum per order (`max_qty_per_order`, raised 2026-12-17; 07 ProductVariant):
default 30,000, at most 1,00,000, and a staff (Ops Console) bulk order of 80,000 units goes
through when the variant allows it and the store has the stock."""
# ruff: noqa: F811 (fixtures shared with test_manual_orders)

import pytest
from django.core.exceptions import ValidationError

from apps.cart.tests.conftest import shop  # noqa: F401 - shared fixture
from apps.catalog.models import ProductVariant
from apps.catalog.tests.factories import VariantFactory
from apps.inventory.models import StoreInventory
from apps.inventory.tests.factories import stock
from apps.ops_console.new_order import MAX_QUANTITY, parse_lines
from apps.orders import services
from apps.orders.choices import Fulfilment
from apps.orders.tests.test_manual_orders import PHONE, make_staff, manager  # noqa: F401 (fixtures)

pytestmark = pytest.mark.django_db


def test_default_is_30000():
    assert ProductVariant().max_qty_per_order == 30000
    assert ProductVariant._meta.get_field("max_qty_per_order").help_text == "At most 1,00,000."


def test_100000_accepted_and_saved():
    variant = VariantFactory(max_qty_per_order=100_000)
    variant.full_clean()
    variant.refresh_from_db()
    assert variant.max_qty_per_order == 100_000


def test_100001_rejected_by_full_clean():
    variant = VariantFactory()
    variant.max_qty_per_order = 100_001
    with pytest.raises(ValidationError) as exc:
        variant.full_clean()
    assert "max_qty_per_order" in exc.value.message_dict


def test_staff_new_order_caps_at_100000():
    assert MAX_QUANTITY == 100_000
    assert parse_lines({"qty_7": "100001"}) == [{"variant_id": 7, "quantity": 100_000}]


def test_staff_order_of_80000_units(shop, manager):
    """A staff bulk order of 80,000 units is placed and reserved when the variant's maximum is
    1,00,000 and the store has the stock (it no longer overflows a small-integer column)."""
    variant = shop.chia
    variant.max_qty_per_order = 100_000
    variant.save(update_fields=["max_qty_per_order"])
    stock(shop.store_model, variant, 80_000)

    order = services.place_staff_order(
        manager,
        shop.store_model,
        customer_phone=PHONE,
        customer_name="Ravi Kumar",
        lines=[{"variant_id": variant.pk, "quantity": 80_000}],
        fulfilment=Fulfilment.SELF,
        payment_mode="CASH",
    ).order

    assert order.items.get(variant=variant).quantity == 80_000
    inventory = StoreInventory.objects.get(store=shop.store_model, variant=variant)
    assert inventory.reserved == 80_000
