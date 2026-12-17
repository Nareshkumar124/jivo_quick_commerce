"""Ops Console staff order extras (08 §2.2, owner decisions 2026-12-10): custom unit price,
vehicle details, pay later and "Mark paid". Test ids P8-TC-SOX-UI-nn. Real backend services."""

from decimal import Decimal

import pytest
from django.urls import reverse

from apps.accounts import roles
from apps.cart.tests.conftest import shop, water  # noqa: F401 - shared fixtures
from apps.core.models import AuditLog
from apps.ops_console.tests.helpers import login_with_stores, staff_in_role
from apps.ops_console.tests.test_manual_orders import (  # noqa: F401 - fixtures
    HX,
    NEW,
    form_data,
    manager,
    ops,
    place_self,
    to_packed,
)
from apps.orders import services
from apps.orders.choices import Fulfilment, OrderStatus, PaymentStatus
from apps.orders.models import Order

pytestmark = pytest.mark.django_db

BILL = "/ops/orders/new/bill/"


def chia_data(shop, price=None, **extra):  # noqa: F811
    data = form_data(
        shop,
        **{f"qty_{shop.canola_1l.pk}": None, f"qty_{shop.chia.pk}": "2"},
        **{f"price_default_{shop.chia.pk}": "119.00"},
        **extra,
    )
    if price is not None:
        data[f"price_{shop.chia.pk}"] = price
    return data


# --------------------------------------------------------------------------- custom price


def test_price_input_editable_only_with_permission(client, shop, manager, ops):  # noqa: F811
    """P8-TC-SOX-UI-01: Store Manager (orders.set_custom_price) gets an input prefilled with the
    normal price and the MRP hint; Ops (no permission) sees the price as text."""
    client.force_login(manager)
    html = client.post(BILL, chia_data(shop), **HX).content.decode()
    assert f'name="price_{shop.chia.pk}" value="119.00"' in html
    assert f'name="price_default_{shop.chia.pk}" value="119.00"' in html
    assert "MRP ₹150.00 (max)" in html

    client.force_login(ops)
    html = client.post(BILL, chia_data(shop), **HX).content.decode()
    assert f'name="price_{shop.chia.pk}"' not in html
    assert f'data-testid="price-text-{shop.chia.sku}">₹119.00' in html


def test_custom_price_bill_matches_the_service(client, shop, manager):  # noqa: F811
    client.force_login(manager)
    response = client.post(BILL, chia_data(shop, "100"), **HX)
    state = response.context["state"]
    expected = services.staff_order_bill(
        manager,
        shop.store_model,
        [{"variant_id": shop.chia.pk, "quantity": 2, "unit_price": "100"}],
        fulfilment="SELF",
    )
    assert state.bill == expected.bill
    assert state.bill.item_total == Decimal("200.00")
    html = response.content.decode()
    assert f'name="expected_total" value="{expected.bill.grand_total}"' in html
    assert "normal ₹119.00" in html


def test_unchanged_prefilled_price_is_no_override(client, shop, ops):  # noqa: F811
    """A role without the permission posting the prefilled (normal) price is fine."""
    client.force_login(ops)
    response = client.post(BILL, chia_data(shop, "119.00"), **HX)
    assert response.context["state"].bill.item_total == Decimal("238.00")
    assert not response.context["bill_error"]


def test_custom_price_refused_without_permission(client, shop, ops):  # noqa: F811
    """P8-TC-SOX-UI-02: a crafted price from Ops is refused by the server (bill and place)."""
    client.force_login(ops)
    bill = client.post(BILL, chia_data(shop, "50"), **HX)
    assert "permission to change prices" in bill.content.decode()
    assert bill.context["state"].bill.item_total == Decimal("238.00")  # normal prices shown
    placed = client.post(NEW, chia_data(shop, "50"))
    assert placed.status_code == 403
    assert not Order.objects.exists()


def test_price_above_mrp_error_on_the_line(client, shop, manager):  # noqa: F811
    """P8-TC-SOX-UI-03: above MRP: the message sits on the line, the typed value stays, no
    expected_total (the bill shown is at normal prices), placement refused."""
    client.force_login(manager)
    response = client.post(BILL, chia_data(shop, "151"), **HX)
    html = response.content.decode()
    assert f'data-testid="price-error-{shop.chia.sku}"' in html
    assert "cannot be above its MRP" in html
    assert f'name="price_{shop.chia.pk}" value="151"' in html
    assert 'name="expected_total"' not in html
    placed = client.post(NEW, chia_data(shop, "151"))
    assert placed.status_code == 400
    assert "cannot be above its MRP" in placed.content.decode()
    assert not Order.objects.exists()


def test_place_with_custom_price(client, shop, manager):  # noqa: F811
    client.force_login(manager)
    response = client.post(NEW, chia_data(shop, "100"))
    assert response.status_code == 302
    order = Order.objects.get()
    item = order.items.get(variant=shop.chia)
    assert item.price_overridden
    assert item.selling_price == Decimal("100.00")
    assert item.default_price == Decimal("119.00")
    assert order.item_total == Decimal("200.00")
    page = client.get(reverse("admin:orders_order_change", args=[order.pk])).content.decode()
    assert "Custom price (normal ₹119.00)" in page


# --------------------------------------------------------------------------- vehicle


def test_vehicle_optional_and_saved(client, shop, ops):  # noqa: F811
    client.force_login(ops)
    assert client.post(NEW, form_data(shop)).status_code == 302
    plain = Order.objects.get()
    assert plain.vehicle_number == plain.driver_name == plain.driver_phone == ""

    extra = {
        "vehicle_number": "hr 26 ab 1234",
        "driver_name": "Sunil",
        "driver_phone": "9812312345",
    }
    assert client.post(NEW, form_data(shop, **extra)).status_code == 302
    order = Order.objects.exclude(pk=plain.pk).get()
    assert order.vehicle_number == "HR 26 AB 1234"
    assert order.driver_name == "Sunil"
    assert order.driver_phone == "+919812312345"
    page = client.get(reverse("admin:orders_order_change", args=[order.pk])).content.decode()
    assert "HR 26 AB 1234" in page
    assert "+919812312345" in page


def test_bad_driver_phone_shown_on_the_field(client, shop, ops):  # noqa: F811
    client.force_login(ops)
    response = client.post(NEW, form_data(shop, driver_phone="12"))
    assert response.status_code == 400
    assert "driver_phone" in response.context["form"].errors
    assert not Order.objects.exists()


def test_driver_phone_masked_for_limited_roles(client, shop, manager):  # noqa: F811
    order = place_self(manager, shop, driver_phone="9812312345")
    client.force_login(manager)
    page = client.get(reverse("admin:orders_order_change", args=[order.pk])).content.decode()
    assert "+919812312345" not in page
    assert "XXXXXX2345" in page


# --------------------------------------------------------------------------- pay later


def test_pay_later_self_and_rider(client, shop, ops):  # noqa: F811
    """P8-TC-SOX-UI-04: "Pay later" works for a store sale and a rider order."""
    from apps.accounts.models import User
    from apps.cart.tests.conftest import make_address

    client.force_login(ops)
    assert client.post(NEW, form_data(shop, payment_mode="PAY_LATER")).status_code == 302
    order = Order.objects.get()
    assert order.pay_later
    assert order.payment_status == PaymentStatus.PAYMENT_PENDING

    customer = User.objects.get(phone="+919812345678")
    address = make_address(customer)
    rider = form_data(shop, fulfilment="RIDER", payment_mode="PAY_LATER", address=str(address.pk))
    response = client.post(NEW, rider)
    assert response.status_code == 302, response.content.decode()[:500]
    rider_order = Order.objects.exclude(pk=order.pk).get()
    assert rider_order.fulfilment == Fulfilment.RIDER
    assert rider_order.pay_later
    assert rider_order.payment_status == PaymentStatus.PAYMENT_PENDING


def test_new_order_page_offers_pay_later_and_vehicle(client, shop, ops):  # noqa: F811
    client.force_login(ops)
    html = client.get(NEW).content.decode()
    assert 'data-testid="payment-PAY_LATER"' in html
    assert 'data-testid="rider-payment-PAY_LATER"' in html
    assert 'name="vehicle_number"' in html
    assert 'name="driver_phone"' in html


def delivered_pay_later(by, shop) -> Order:  # noqa: F811
    order = to_packed(place_self(by, shop, mode="PAY_LATER"), by)
    services.complete_self_order(by, order.pk)
    order.refresh_from_db()
    assert order.status == OrderStatus.DELIVERED
    assert order.payment_status == PaymentStatus.PAYMENT_PENDING
    return order


def test_complete_pay_later_without_money(client, shop, manager):  # noqa: F811
    order = to_packed(place_self(manager, shop, mode="PAY_LATER"), manager)
    client.force_login(manager)
    url = reverse("admin:orders_order_complete_order", args=[order.pk])
    assert 'data-testid="mode-"' in client.get(url).content.decode()
    response = client.post(url, {"payment_mode": ""})
    assert response.status_code == 302
    order.refresh_from_db()
    assert order.status == OrderStatus.DELIVERED
    assert order.payment_status == PaymentStatus.PAYMENT_PENDING


# --------------------------------------------------------------------------- mark paid


def mark_url(order) -> str:
    return reverse("admin:orders_order_mark_paid", args=[order.pk])


def test_mark_paid_flow_and_idempotent(client, shop, manager):  # noqa: F811
    """P8-TC-SOX-UI-05: the order page offers "Mark paid" and the All orders row "Record
    payment" (DL-88); it records the method, audits, and a repeat changes nothing."""
    order = delivered_pay_later(manager, shop)
    client.force_login(manager)
    change = client.get(reverse("admin:orders_order_change", args=[order.pk])).content.decode()
    assert mark_url(order) in change
    assert "Payment pending" in change
    listing = client.get("/ops/orders/").content.decode()
    assert f'data-testid="record-payment-{order.order_number}"' in listing
    assert reverse("ops:order-payments", args=[order.pk]) in listing

    response = client.post(mark_url(order), {"mode": "UPI"})
    assert response.status_code == 302
    order.refresh_from_db()
    assert order.payment_status == PaymentStatus.COD_COLLECTED
    assert order.store_payment_mode == "UPI"
    paid_at = order.paid_later_at
    assert paid_at is not None
    assert AuditLog.objects.filter(action="order.mark_paid").count() == 1

    again = client.post(mark_url(order), {"mode": "CASH"})
    assert again.status_code == 302
    order.refresh_from_db()
    assert order.store_payment_mode == "UPI"
    assert order.paid_later_at == paid_at
    assert AuditLog.objects.filter(action="order.mark_paid").count() == 1
    listing = client.get("/ops/orders/").content.decode()
    assert f'data-testid="record-payment-{order.order_number}"' not in listing


def test_mark_paid_bad_mode_and_before_delivery(client, shop, manager):  # noqa: F811
    client.force_login(manager)
    order = delivered_pay_later(manager, shop)
    response = client.post(mark_url(order), {"mode": "CARD"})
    assert response.status_code == 400
    order.refresh_from_db()
    assert order.payment_status == PaymentStatus.PAYMENT_PENDING

    # DL-88: paying before delivery is allowed (pays what is due).
    pending = place_self(manager, shop, mode="PAY_LATER")  # placed, not delivered
    assert client.post(mark_url(pending), {"mode": "CASH"}).status_code == 302
    pending.refresh_from_db()
    assert pending.payment_status == PaymentStatus.COD_COLLECTED


def test_mark_paid_scope_and_roles(client, shop, ops):  # noqa: F811
    """IDOR: another store's manager gets 404; roles without staff orders get 403."""
    order = delivered_pay_later(ops, shop)
    login_with_stores(client, roles.STORE_MANAGER, shop.other_store_model)
    assert client.get(mark_url(order)).status_code == 404
    assert client.post(mark_url(order), {"mode": "CASH"}).status_code == 404
    for role in (roles.SUPPORT, roles.FINANCE):
        client.force_login(staff_in_role(role))
        assert client.post(mark_url(order), {"mode": "CASH"}).status_code == 403
        assert "record-payment-" not in client.get("/ops/orders/").content.decode()
    login_with_stores(client, roles.STORE_STAFF, shop.store_model)
    assert client.post(mark_url(order), {"mode": "CASH"}).status_code == 403
    order.refresh_from_db()
    assert order.payment_status == PaymentStatus.PAYMENT_PENDING


# --------------------------------------------------------------------------- remove offer


def water_data(shop, water, **extra):  # noqa: F811
    return form_data(
        shop, **{f"qty_{shop.canola_1l.pk}": None, f"qty_{water.one_litre.pk}": "10"}, **extra
    )


def test_remove_offer_checkbox_only_with_permission(client, shop, water, manager, ops):  # noqa: F811
    """P8-TC-SOX-UI-RO-01: Store Manager sees "Remove offer"; Ops does not."""
    client.force_login(manager)
    html = client.post(BILL, water_data(shop, water), **HX).content.decode()
    assert 'data-testid="remove-offer"' in html
    assert "Remove offer (no free cartons)" in html
    assert f'data-testid="free-{water.one_litre.sku}"' in html

    client.force_login(ops)
    html = client.post(BILL, water_data(shop, water), **HX).content.decode()
    assert 'data-testid="remove-offer"' not in html
    assert f'data-testid="free-{water.one_litre.sku}"' in html
    html = client.post(BILL, water_data(shop, water, remove_offer="1"), **HX).content.decode()
    assert 'data-testid="bill-error"' in html  # refused by the service


def test_remove_offer_rerenders_the_bill_and_places(client, shop, water, manager):  # noqa: F811
    """P8-TC-SOX-UI-RO-02: ticked, the bill has no free carton (same total, checkbox stays
    ticked); placement carries it; the admin order page says "Offer removed"."""
    client.force_login(manager)
    html = client.post(BILL, water_data(shop, water, remove_offer="1"), **HX).content.decode()
    assert f'data-testid="free-{water.one_litre.sku}"' not in html
    assert 'value="1" checked' in html
    state = services.staff_order_bill(
        manager, shop.store_model, [(water.one_litre.pk, 10)], fulfilment="SELF", remove_offer=True
    )
    response = client.post(
        NEW,
        water_data(shop, water, remove_offer="1", expected_total=str(state.bill.grand_total)),
    )
    assert response.status_code == 302
    order = Order.objects.get()
    assert order.offer_removed
    assert not order.items.filter(is_free=True).exists()
    page = client.get(reverse("admin:orders_order_change", args=[order.pk])).content.decode()
    assert "Offer removed" in page


def test_parse_lines_keeps_quantities_above_999():
    """A staff line of 1,200 units is kept as typed (it used to be cut to 999)."""
    from apps.ops_console.new_order import MAX_QUANTITY, parse_lines

    assert parse_lines({"qty_7": "1200"}) == [{"variant_id": 7, "quantity": 1200}]
    assert parse_lines({"qty_7": str(MAX_QUANTITY + 5)})[0]["quantity"] == MAX_QUANTITY


# --------------------------------------------------------------------------- remarks


def test_remarks_box_is_under_the_customer_details(client, shop, ops):  # noqa: F811
    """P8-TC-SOX-UI-RM-01: the Remarks textarea sits in section 1 (store and customer), before
    section 2 and the vehicle details."""
    client.force_login(ops)
    html = client.get(NEW).content.decode()
    box = html.index('data-testid="order-remarks"')
    assert '<textarea name="remarks"' in html
    assert 'maxlength="500"' in html[html.rindex("<textarea", 0, box) : box + 200]
    assert html.index('id="new-order-customer-title"') < box
    assert box < html.index('id="new-order-delivery-title"')
    assert box < html.index('data-testid="vehicle-details"')


def test_remarks_saved_and_blank_is_fine(client, shop, ops):  # noqa: F811
    """P8-TC-SOX-UI-RM-02: remarks are trimmed and saved as `instructions.note`; none is fine."""
    client.force_login(ops)
    assert client.post(NEW, form_data(shop)).status_code == 302
    plain = Order.objects.get()
    assert plain.instructions == {"chips": [], "note": ""}
    data = form_data(shop, remarks="  Customer will collect at 6 pm  ")
    assert client.post(NEW, data).status_code == 302
    order = Order.objects.exclude(pk=plain.pk).get()
    assert order.instructions == {"chips": [], "note": "Customer will collect at 6 pm"}


def test_remarks_over_500_is_a_form_error(client, shop, ops):  # noqa: F811
    """P8-TC-SOX-UI-RM-03: more than 500 characters: 400 with the error on the field."""
    client.force_login(ops)
    response = client.post(NEW, form_data(shop, remarks="x" * 501))
    assert response.status_code == 400
    assert "remarks" in response.context["form"].errors
    assert not Order.objects.exists()
    assert client.post(NEW, form_data(shop, remarks="x" * 500)).status_code == 302


def test_remarks_on_order_detail_and_all_orders(client, shop, manager):  # noqa: F811
    """P8-TC-SOX-UI-RM-04: staff remarks show on the order page and, cut short, in All orders,
    also for a limited role (staff text, not a customer's); no remarks: no row, no line."""
    long_text = "Deliver after lunch, ask for Mr Sharma at the back office. " * 3
    order = place_self(manager, shop, remarks=long_text)
    plain = place_self(manager, shop, idempotency_key="tok-plain")
    client.force_login(manager)
    page = client.get(reverse("admin:orders_order_change", args=[order.pk])).content.decode()
    assert 'data-testid="order-remarks-display"' in page
    assert long_text.strip() in page
    plain_page = client.get(reverse("admin:orders_order_change", args=[plain.pk])).content
    assert b'data-testid="order-remarks-display"' not in plain_page

    listing = client.get("/ops/orders/").content.decode()
    assert f'data-testid="remarks-{order.order_number}"' in listing
    assert "Deliver after lunch, ask for Mr Sharma" in listing
    assert long_text.strip() not in listing.replace(f'title="{long_text.strip()}"', "")
    assert f'data-testid="remarks-{plain.order_number}"' not in listing
