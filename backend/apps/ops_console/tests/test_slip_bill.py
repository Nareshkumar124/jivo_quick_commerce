"""The printed slip's order bill (05 §1.3 "Print"): store header, payment line, bill to /
deliver to with the packing console's PII rule (full roles: full phone and address; limited
roles: masked phone and locality), items with free cartons and unavailable lines, the bill
summary exactly from the stored order amounts, remarks and the footer. The bag label part is
covered in test_packing / test_free_cartons."""

from decimal import Decimal

import pytest
from django.urls import reverse

from apps.accounts import roles
from apps.accounts.tests.factories import UserFactory
from apps.ops_console import packing
from apps.ops_console.tests.helpers import login_with_stores
from apps.ops_console.tests.orders_support import make_order
from apps.orders.choices import (
    FreeSource,
    Fulfilment,
    OrderStatus,
    PaymentMethod,
    PaymentStatus,
    StorePaymentMode,
)
from apps.orders.models import Order, OrderItem
from apps.stores.tests.factories import DarkStoreFactory

pytestmark = pytest.mark.django_db

FULL_PHONE = "+919876543210"  # the factory snapshot's receiver phone
CUSTOMER_PHONE = "+919811122233"


@pytest.fixture
def store():
    return DarkStoreFactory(
        code="GGN-01",
        name="Jivo Sector 14",
        address="Plot 7, Udyog Vihar",
        city="Gurugram",
        state="Haryana",
        pincode="122016",
        phone="+911244000000",
        gstin="06AAACJ1234F1Z5",
        fssai_license_no="10019022000123",
    )


def slip(client, store, order) -> str:
    response = client.get(reverse("ops:packing-slip", args=[store.code, order.pk]))
    assert response.status_code == 200
    return response.content.decode()


@pytest.mark.parametrize("role", [roles.SUPER_ADMIN, roles.OPS])
def test_full_role_sees_full_address_and_phone(client, store, role):
    order = make_order(
        store,
        OrderStatus.PACKING,
        order_number="JV-BILL-0001",
        pickup_code="K7Q2",
        instructions={"note": "Ring twice"},
    )
    login_with_stores(client, role, store)
    html = slip(client, store, order)
    assert f"Asha Verma, {FULL_PHONE}" in html
    for shown in ("Flat 402", "Sunshine Apartments", "Sector 14, Gurugram", "Haryana 122001"):
        assert shown in html, shown
    assert "Ring twice" in html
    assert 'data-qr="K7Q2"' in html  # the bag label stays


@pytest.mark.parametrize("role", [roles.STORE_MANAGER, roles.STORE_STAFF])
def test_limited_role_sees_masked_phone_and_locality(client, store, role):
    order = make_order(
        store,
        OrderStatus.PACKING,
        order_number="JV-BILL-0002",
        instructions={"note": "Gate code 4411"},
    )
    login_with_stores(client, role, store)
    html = slip(client, store, order)
    assert "Asha Verma, +91 XXXXXX3210" in html
    assert "Sector 14, Gurugram" in html
    for hidden in (FULL_PHONE, "Flat 402", "Sunshine Apartments", "Gate code 4411"):
        assert hidden not in html, hidden
    assert 'data-testid="bill-note"' not in html


def test_staff_remarks_on_the_bill_for_a_limited_role(client, store):
    order = make_order(
        store,
        OrderStatus.PACKING,
        instructions={"note": "Deliver after 6 pm"},
        created_by_staff=UserFactory(is_staff=True),
    )
    login_with_stores(client, roles.STORE_STAFF, store)
    assert "Deliver after 6 pm" in slip(client, store, order)


@pytest.mark.parametrize(
    ("role", "phone"),
    [(roles.OPS, CUSTOMER_PHONE), (roles.STORE_STAFF, "+91 XXXXXX2233")],
)
def test_store_sale_shows_customer_and_store_sale(client, store, role, phone):
    customer = UserFactory(name="Ravi Kumar", phone=CUSTOMER_PHONE)
    order = make_order(
        store,
        OrderStatus.PACKING,
        user=customer,
        fulfilment=Fulfilment.SELF,
        store_payment_mode=StorePaymentMode.CASH,
    )
    login_with_stores(client, role, store)
    html = slip(client, store, order)
    assert f'data-testid="bill-customer">Ravi Kumar, {phone}<' in html
    assert 'data-testid="bill-store-sale">Store sale<' in html
    assert 'data-testid="bill-address-line"' not in html
    assert "Flat 402" not in html
    assert 'data-testid="pickup-code"' not in html


def test_bill_summary_is_the_stored_amounts(client, store):
    order = make_order(
        store,
        OrderStatus.PACKED,
        mrp_total=Decimal("1000.00"),
        item_total=Decimal("900.00"),
        product_discount=Decimal("100.00"),
        coupon_discount=Decimal("50.00"),
        coupon_code="JIVO50",
        delivery_fee=Decimal("25.00"),
        handling_fee=Decimal("10.00"),
        tip=Decimal("20.00"),
        grand_total=Decimal("905.00"),
        offer_removed=True,
    )
    login_with_stores(client, roles.STORE_MANAGER, store)
    html = slip(client, store, order)
    rows = {
        "mrp_total": 'MRP total</th><td class="num">₹1,000.00',
        "product_discount": 'Product discount</th><td class="num">-₹100.00',
        "coupon_discount": 'Coupon discount (JIVO50)</th><td class="num">-₹50.00',
        "delivery_fee": 'Delivery fee</th><td class="num">₹25.00',
        "handling_fee": 'Handling fee</th><td class="num">₹10.00',
        "tip": 'Tip</th><td class="num">₹20.00',
        "grand_total": 'Grand total</th><td class="num">₹905.00',
    }
    for key, text in rows.items():
        assert f'data-testid="bill-row-{key}"><th scope="row">{text}<' in html, key
    assert 'data-testid="bill-row-small_cart_fee"' not in html  # zero rows are hidden
    assert 'data-testid="bill-offer-removed"' in html
    assert "Cash on delivery - collect ₹905.00" in html


def test_zero_fees_still_show_the_grand_total(client, store):
    order = make_order(
        store,
        OrderStatus.PACKING,
        mrp_total=Decimal("300.00"),
        item_total=Decimal("300.00"),
        product_discount=Decimal("0.00"),
        grand_total=Decimal("300.00"),
    )
    login_with_stores(client, roles.STORE_STAFF, store)
    html = slip(client, store, order)
    assert 'data-testid="bill-row-grand_total"' in html
    for key in ("product_discount", "coupon_discount", "delivery_fee", "tip"):
        assert f'data-testid="bill-row-{key}"' not in html, key


def test_items_free_carton_and_unavailable_lines(client, store):
    order = make_order(store, OrderStatus.PACKING, lines=2)
    paid, gone = order.items.order_by("id")
    gone.quantity_unavailable = 2
    gone.line_total = Decimal("0.00")
    gone.save(update_fields=["quantity_unavailable", "line_total"])
    free = OrderItem.objects.create(
        order=order,
        variant=paid.variant,
        product=paid.product,
        product_name=paid.product_name,
        variant_name=paid.variant_name,
        sku=paid.sku,
        mrp=paid.mrp,
        selling_price=Decimal("0.00"),
        quantity=1,
        line_total=Decimal("0.00"),
        is_free=True,
        free_source=FreeSource.VOLUME_OFFER,
    )
    login_with_stores(client, roles.STORE_STAFF, store)
    html = slip(client, store, order)
    free_key = f"{free.sku}-free-volume_offer"
    assert f'data-testid="slip-free-{free_key}">FREE: VOLUME OFFER<' in html
    assert f'data-testid="slip-total-{free_key}">₹0.00<' in html
    assert f'data-testid="slip-total-{paid.sku}">{packing.inr(paid.line_total)}<' in html
    assert f'data-testid="slip-gone-{gone.sku}"' in html
    assert "Not supplied" in html


def test_store_header_and_footer(client, store):
    order = make_order(store, OrderStatus.PACKING)
    login_with_stores(client, roles.STORE_STAFF, store)
    html = slip(client, store, order)
    assert "Plot 7, Udyog Vihar, Gurugram, Haryana 122016" in html
    assert 'data-testid="bill-store-phone">Phone +911244000000<' in html
    assert 'data-testid="bill-store-gstin">GSTIN 06AAACJ1234F1Z5<' in html
    assert 'data-testid="bill-store-fssai">FSSAI Lic. No. 10019022000123<' in html
    assert "This is not a tax invoice" in html
    assert "Thank you for shopping with Jivo" in html
    assert " IST<" in html


def test_header_skips_missing_store_details(client):
    store = DarkStoreFactory(code="GGN-02", phone="", gstin="", fssai_license_no="")
    order = make_order(store, OrderStatus.PACKING)
    login_with_stores(client, roles.STORE_STAFF, store)
    html = slip(client, store, order)
    for testid in ("bill-store-phone", "bill-store-gstin", "bill-store-fssai"):
        assert f'data-testid="{testid}"' not in html


@pytest.mark.parametrize(
    ("fields", "text"),
    [
        (
            {"payment_method": PaymentMethod.ONLINE, "payment_status": PaymentStatus.PAID},
            "Paid online",
        ),
        (
            {"payment_method": PaymentMethod.ONLINE, "payment_status": PaymentStatus.REFUNDED},
            "Online payment - Refunded",
        ),
        ({"payment_status": PaymentStatus.COD_PENDING}, "Cash on delivery - collect ₹700.00"),
        ({"payment_status": PaymentStatus.COD_COLLECTED}, "Cash on delivery - paid"),
        (
            {"pay_later": True, "payment_status": PaymentStatus.PAYMENT_PENDING},
            "Pay later - Payment pending",
        ),
        ({"pay_later": True, "payment_status": PaymentStatus.COD_COLLECTED}, "Pay later - Paid"),
        (
            {"fulfilment": Fulfilment.SELF, "payment_status": PaymentStatus.COD_PENDING},
            "Store sale - pay ₹700.00 at the store",
        ),
        (
            {
                "fulfilment": Fulfilment.SELF,
                "payment_status": PaymentStatus.COD_COLLECTED,
                "store_payment_mode": StorePaymentMode.UPI,
            },
            "Store sale - paid at the store (UPI)",
        ),
    ],
)
def test_payment_text(fields, text):
    defaults = {"payment_method": PaymentMethod.COD, "fulfilment": Fulfilment.RIDER}
    order = Order(grand_total=Decimal("700.00"), **{**defaults, **fields})
    assert packing.payment_text(order) == text
