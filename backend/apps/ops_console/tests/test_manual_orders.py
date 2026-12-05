"""Ops Console manual orders (08 §2.2 T2s / T15; 05 §1.6, §3 "Manual orders"): the "New order"
screen, "Complete order" on the packing console and the order page, the store-sale badges and the
slip's GSTIN. Test case ids P8-TC-MO-UI-nn. The backend services are the real ones."""

import re
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.accounts import roles
from apps.accounts.models import Address, User
from apps.cart.tests.conftest import make_address, shop  # noqa: F401 - shared fixture
from apps.ops_console import new_order
from apps.ops_console.tests.helpers import (
    ANONYMOUS,
    NON_STAFF,
    PRINCIPALS,
    STORE_SCOPED,
    SUPERUSER,
    expected_status,
    login_with_stores,
    staff_in_role,
)
from apps.orders import services, store_ops
from apps.orders.choices import Fulfilment, OrderStatus, PaymentStatus
from apps.orders.models import Order
from apps.stores.models import PricingConfig
from apps.stores.services import grant_store_access

pytestmark = pytest.mark.django_db

HX = {"HTTP_HX_REQUEST": "true"}
PHONE = "+919812345678"
NEW_ORDER_ROLES = frozenset({roles.SUPER_ADMIN, SUPERUSER, roles.OPS, roles.STORE_MANAGER})
NEW = "/ops/orders/new/"


@pytest.fixture
def fees(shop):  # noqa: F811
    """Every fee on: delivery ₹25 under ₹299, small cart ₹15 under ₹149, handling ₹10."""
    return PricingConfig.objects.create(
        store=shop.store_model,
        min_order_value=Decimal("0.00"),
        delivery_fee=Decimal("25.00"),
        free_delivery_threshold=Decimal("299.00"),
        small_cart_fee=Decimal("15.00"),
        small_cart_threshold=Decimal("149.00"),
        handling_fee=Decimal("10.00"),
    )


@pytest.fixture
def manager(shop):  # noqa: F811
    user = staff_in_role(roles.STORE_MANAGER)
    grant_store_access(user, shop.store_model)
    return user


@pytest.fixture
def ops():
    return staff_in_role(roles.OPS)


def form_data(shop, **overrides) -> dict:  # noqa: F811
    data = {
        "store": str(shop.store_model.pk),
        "customer_phone": "98123 45678",
        "customer_name": "Ravi Kumar",
        "fulfilment": "SELF",
        "payment_mode": "CASH",
        "token": new_order.new_token(),
        f"qty_{shop.canola_1l.pk}": "2",
    }
    data.update(overrides)
    return {key: value for key, value in data.items() if value is not None}


def place_self(by, shop, **kwargs) -> Order:  # noqa: F811
    return services.place_staff_order(
        by,
        shop.store_model,
        customer_phone=PHONE,
        customer_name="Ravi Kumar",
        lines=[{"variant_id": shop.canola_1l.pk, "quantity": 2}],
        fulfilment=Fulfilment.SELF,
        payment_mode=kwargs.pop("mode", "CASH"),
        **kwargs,
    ).order


def place_rider(by, shop) -> Order:  # noqa: F811
    customer = User.objects.filter(phone=PHONE).first() or User.objects.create_user(
        phone=PHONE, name="Ravi Kumar"
    )
    address = make_address(customer)
    return services.place_staff_order(
        by,
        shop.store_model,
        customer_phone=PHONE,
        customer_name="Ravi Kumar",
        lines=[{"variant_id": shop.canola_1l.pk, "quantity": 2}],
        fulfilment=Fulfilment.RIDER,
        address_id=address.pk,
    ).order


def to_packed(order, by) -> Order:
    store_ops.accept_order(order.pk, by=by)
    store_ops.start_packing(order.pk, by=by)
    store_ops.mark_packed(order.pk, by=by)
    order.refresh_from_db()
    return order


# --------------------------------------------------------------------------- access (05 §3)


@pytest.mark.parametrize("principal", PRINCIPALS)
def test_new_order_role_matrix(client, shop, principal):  # noqa: F811
    """P8-TC-MO-UI-01: Super Admin, Ops and Store Manager (own) open "New order"; the rest
    are refused (403), signed-out and non-staff users go to the login."""
    login_with_stores(client, principal, shop.store_model)
    response = client.get(NEW)
    assert response.status_code == expected_status(principal, NEW_ORDER_ROLES), principal


@pytest.mark.parametrize("principal", PRINCIPALS)
def test_new_order_partials_and_complete_refused_without_the_role(client, shop, principal):  # noqa: F811
    if principal in NEW_ORDER_ROLES:
        pytest.skip("allowed roles are covered by the flow tests")
    login_with_stores(client, principal, shop.store_model)
    store = {"store": shop.store_model.pk}
    responses = [
        client.post(reverse("ops:new-order-bill"), store, **HX),
        client.get(reverse("ops:new-order-products"), store, **HX),
        client.post(reverse("ops:new-order-customer"), {"customer_phone": PHONE}, **HX),
        client.get(reverse("ops:new-order-riders"), store, **HX),
        client.post(reverse("ops:order-complete", args=[1]), {}, **HX),
        client.post(NEW, form_data(shop)),
    ]
    expected = 401 if principal in (NON_STAFF, ANONYMOUS) else 403
    for response in responses[:-1]:
        assert response.status_code == expected, (principal, response.wsgi_request.path)
    assert responses[-1].status_code == (302 if expected == 401 else 403)
    assert not Order.objects.exists()


def test_sidebar_link_follows_the_role(client, shop):  # noqa: F811
    login_with_stores(client, roles.STORE_MANAGER, shop.store_model)
    assert NEW in client.get(reverse("ops:dashboard")).content.decode()
    client.force_login(staff_in_role(roles.STORE_STAFF))
    assert NEW not in client.get(reverse("ops:dashboard")).content.decode()


def test_manager_sees_only_own_stores_and_cannot_order_for_another(client, shop):  # noqa: F811
    """P8-TC-MO-UI-02: a manager of another store gets no choice, no products, no bill and no
    order for this store."""
    login_with_stores(client, roles.STORE_MANAGER, shop.other_store_model)
    response = client.get(NEW)
    choices = [value for value, _label in response.context["form"].fields["store"].choices]
    assert choices == [shop.other_store_model.pk]

    hits = client.get(reverse("ops:new-order-products"), {"store": shop.store_model.pk}, **HX)
    assert hits.context["store"] is None
    assert "Choose a store first" in hits.content.decode()

    bill = client.post(reverse("ops:new-order-bill"), form_data(shop), **HX)
    assert bill.context["state"] is None
    assert bill.context["bill_error"]

    placed = client.post(NEW, form_data(shop))
    assert placed.status_code == 400
    assert "store" in placed.context["form"].errors
    assert not Order.objects.exists()


# --------------------------------------------------------------------------- the form


def test_new_order_page_renders_a_fresh_token_and_store_choice(client, shop, ops):  # noqa: F811
    client.force_login(ops)
    response = client.get(NEW)
    assert response.status_code == 200
    token = response.context["form"]["token"].value()
    assert new_order.TOKEN_RE.match(token)
    assert client.get(NEW).context["form"]["token"].value() != token
    html = response.content.decode()
    assert 'data-testid="new-order-form"' in html
    assert 'name="fulfilment"' in html


def test_product_search_is_scoped_to_the_store(client, shop, ops):  # noqa: F811
    client.force_login(ops)
    url = reverse("ops:new-order-products")
    response = client.get(url, {"store": shop.store_model.pk, "q": "chia"}, **HX)
    skus = [hit.sku for hit in response.context["hits"]]
    assert skus == [shop.chia.sku]
    everything = client.get(url, {"store": shop.store_model.pk}, **HX).context["hits"]
    assert shop.unsold.sku not in [hit.sku for hit in everything]  # no stock row at the store
    assert {hit.sku for hit in everything} >= {shop.canola_1l.sku, shop.flax.sku}


def test_product_search_query_count_is_fixed(client, shop, ops, django_assert_max_num_queries):  # noqa: F811
    client.force_login(ops)
    with django_assert_max_num_queries(12):
        client.get(reverse("ops:new-order-products"), {"store": shop.store_model.pk}, **HX)


def test_bill_is_the_servers_and_self_has_no_fees(client, shop, fees, ops):  # noqa: F811
    """P8-TC-MO-UI-03: the live bill comes from staff_order_bill; a store sale has zero fees,
    a rider order the store's fees."""
    client.force_login(ops)
    url = reverse("ops:new-order-bill")
    data = form_data(shop, **{f"qty_{shop.canola_1l.pk}": None}, add=str(shop.chia.pk))
    response = client.post(url, data, **HX)
    state = response.context["state"]
    expected = services.staff_order_bill(
        ops, shop.store_model, [{"variant_id": shop.chia.pk, "quantity": 1}], fulfilment="SELF"
    )
    assert state.bill == expected.bill
    assert state.bill.delivery_fee == state.bill.handling_fee == state.bill.small_cart_fee == 0
    html = response.content.decode()
    assert f'name="qty_{shop.chia.pk}" value="1"' in html
    assert f'name="expected_total" value="{expected.bill.grand_total}"' in html

    rider = client.post(url, {**data, "fulfilment": "RIDER"}, **HX).context["state"]
    assert rider.bill.delivery_fee == Decimal("25.00")
    assert rider.bill.handling_fee == Decimal("10.00")


def test_bill_minus_removes_a_line(client, shop, ops):  # noqa: F811
    client.force_login(ops)
    data = form_data(shop, **{f"qty_{shop.canola_1l.pk}": "1"}, minus=str(shop.canola_1l.pk))
    response = client.post(reverse("ops:new-order-bill"), data, **HX)
    assert response.context["lines"] == []
    assert 'data-testid="lines-empty"' in response.content.decode()


def test_customer_lookup_masks_for_limited_roles(client, shop, manager, ops):  # noqa: F811
    customer = User.objects.create_user(phone=PHONE, name="Ravi Kumar")
    address = make_address(customer, house="Flat 9", building_street="Rose Street")
    url = reverse("ops:new-order-customer")

    client.force_login(manager)
    html = client.post(url, {"customer_phone": "9812345678"}, **HX).content.decode()
    assert "XXXXXX5678" in html
    assert PHONE not in html
    assert "Rose Street" not in html
    assert f'value="{address.pk}"' in html

    client.force_login(ops)
    html = client.post(url, {"customer_phone": "9812345678"}, **HX).content.decode()
    assert PHONE in html
    assert "Rose Street" in html

    bad = client.post(url, {"customer_phone": "12345"}, **HX).content.decode()
    assert "valid 10-digit" in bad


# --------------------------------------------------------------------------- placing


@pytest.mark.parametrize("who", ["ops", "manager"])
def test_store_sale_is_placed_and_opens_the_order(client, shop, fees, ops, manager, who):  # noqa: F811
    """P8-TC-MO-UI-04: no rider, UPI at the store, zero fees; redirect to the order page."""
    client.force_login({"ops": ops, "manager": manager}[who])
    response = client.post(NEW, form_data(shop, payment_mode="UPI"))
    order = Order.objects.get()
    assert response.status_code == 302
    assert response["Location"] == reverse("admin:orders_order_change", args=[order.pk])
    assert order.fulfilment == Fulfilment.SELF
    assert order.store_payment_mode == "UPI"
    assert order.status == OrderStatus.PLACED
    assert order.delivery_fee == order.handling_fee == order.small_cart_fee == 0
    assert order.user.phone == PHONE
    assert order.created_by_staff_id is not None


def test_double_submit_places_one_order(client, shop, ops):  # noqa: F811
    """P8-TC-MO-UI-05: the same form token twice: one order, both answers open it."""
    client.force_login(ops)
    data = form_data(shop)
    first = client.post(NEW, data)
    second = client.post(NEW, data)
    order = Order.objects.get()
    assert first["Location"] == second["Location"]
    assert first["Location"].endswith(f"/{order.pk}/change/")


def test_bad_token_is_refused(client, shop, ops):  # noqa: F811
    client.force_login(ops)
    response = client.post(NEW, form_data(shop, token="not-a-token"))
    assert response.status_code == 400
    assert not Order.objects.exists()


def test_rider_order_with_a_new_address(client, shop, ops):  # noqa: F811
    """P8-TC-MO-UI-06: rider delivery, typed address (saved to the customer), no rider yet."""
    client.force_login(ops)
    data = form_data(
        shop,
        fulfilment="RIDER",
        payment_mode=None,
        address="new",
        house="H 12",
        building_street="Sector 14 Road",
        city="Gurugram",
        state="Haryana",
        pincode="122001",
        pin="28.45, 77.05",
    )
    response = client.post(NEW, data)
    assert response.status_code == 302, response.context and response.context["form"].errors
    order = Order.objects.get()
    assert order.fulfilment == Fulfilment.RIDER
    assert order.store_payment_mode == ""
    assert Address.objects.filter(user=order.user, house="H 12").exists()


def test_rider_order_with_a_saved_address(client, shop, ops):  # noqa: F811
    customer = User.objects.create_user(phone=PHONE, name="Ravi Kumar")
    address = make_address(customer)
    client.force_login(ops)
    data = form_data(shop, fulfilment="RIDER", payment_mode="CASH", address=str(address.pk))
    response = client.post(NEW, data)
    assert response.status_code == 302
    order = Order.objects.get()
    assert order.fulfilment == Fulfilment.RIDER
    assert order.address_snapshot["house"] == address.house


def test_rider_order_without_an_address_shows_the_error(client, shop, ops):  # noqa: F811
    client.force_login(ops)
    response = client.post(NEW, form_data(shop, fulfilment="RIDER", payment_mode=None))
    assert response.status_code == 400
    assert response.context["form"].errors["address"]
    assert 'data-testid="address-error"' in response.content.decode()
    assert not Order.objects.exists()


def test_bad_pin_is_a_field_error(client, shop, ops):  # noqa: F811
    client.force_login(ops)
    data = form_data(shop, fulfilment="RIDER", address="new", pin="north")
    response = client.post(NEW, data)
    assert response.status_code == 400
    assert response.context["form"].errors["pin"]


def test_stock_refusal_keeps_the_form(client, shop, ops):  # noqa: F811
    """A business refusal (more than the store has) renders the form again, lines kept."""
    client.force_login(ops)
    response = client.post(NEW, form_data(shop, **{f"qty_{shop.canola_5l.pk}": "3"}))
    assert response.status_code in (400, 409)
    assert not Order.objects.exists()
    html = response.content.decode()
    assert 'data-testid="form-errors"' in html
    assert f'name="qty_{shop.canola_5l.pk}"' in html


def test_price_change_since_the_preview_is_refused(client, shop, ops):  # noqa: F811
    client.force_login(ops)
    response = client.post(NEW, form_data(shop, expected_total="1.00"))
    assert response.status_code == 409
    assert not Order.objects.exists()


# --------------------------------------------------------------------------- complete (T15)


def complete_url(order) -> str:
    return reverse("ops:order-complete", args=[order.pk])


def packing_html(client, shop) -> str:  # noqa: F811
    return client.get(reverse("ops:packing", args=[shop.store_model.code])).content.decode()


def test_complete_button_only_for_packed_store_sales(client, shop, manager):  # noqa: F811
    """P8-TC-MO-UI-07: "Complete order" shows on a PACKED SELF ticket only; a rider order
    and an unpacked store sale have none; the store sale has no pickup code and its badge."""
    packed_self = to_packed(place_self(manager, shop), manager)
    accepted_self = place_self(manager, shop)
    store_ops.accept_order(accepted_self.pk, by=manager)
    packed_rider = to_packed(place_rider(manager, shop), manager)
    client.force_login(manager)
    html = packing_html(client, shop)
    assert f'data-testid="complete-{packed_self.order_number}"' in html
    assert f'data-testid="complete-{accepted_self.order_number}"' not in html
    assert f'data-testid="complete-{packed_rider.order_number}"' not in html
    assert f'data-testid="store-sale-{packed_self.order_number}"' in html
    assert "Store sale / No rider" in html


def test_store_staff_sees_no_complete_button(client, shop, manager):  # noqa: F811
    order = to_packed(place_self(manager, shop), manager)
    login_with_stores(client, roles.STORE_STAFF, shop.store_model)
    html = packing_html(client, shop)
    assert f'data-testid="complete-{order.order_number}"' not in html
    assert f'data-testid="complete-note-{order.order_number}"' in html
    response = client.post(complete_url(order), {"payment_mode": "CASH"}, **HX)
    assert response.status_code == 403


def test_complete_from_the_packing_console(client, shop, manager):  # noqa: F811
    """P8-TC-MO-UI-08: T15 through the service: DELIVERED, paid, the mode corrected; a
    second press changes nothing."""
    order = to_packed(place_self(manager, shop), manager)
    client.force_login(manager)
    response = client.post(complete_url(order), {"payment_mode": "UPI"}, **HX)
    assert response.status_code == 204, response.content
    assert "ops:toast" in response["HX-Trigger"]
    order.refresh_from_db()
    assert order.status == OrderStatus.DELIVERED
    assert order.payment_status == PaymentStatus.COD_COLLECTED
    assert order.store_payment_mode == "UPI"
    again = client.post(complete_url(order), {"payment_mode": "UPI"}, **HX)
    assert again.status_code == 204


def test_complete_refuses_rider_orders_and_unpacked(client, shop, manager):  # noqa: F811
    rider = to_packed(place_rider(manager, shop), manager)
    unpacked = place_self(manager, shop)
    client.force_login(manager)
    for order in (rider, unpacked):
        response = client.post(complete_url(order), {"payment_mode": "CASH"}, **HX)
        assert response.status_code == 409
        order.refresh_from_db()
        assert order.status != OrderStatus.DELIVERED


@pytest.mark.parametrize("role", sorted(STORE_SCOPED - {roles.STORE_STAFF}))
def test_complete_another_stores_order_is_404(client, shop, ops, role):  # noqa: F811
    order = to_packed(place_self(ops, shop), ops)
    login_with_stores(client, role, shop.other_store_model)
    response = client.post(complete_url(order), {"payment_mode": "CASH"}, **HX)
    assert response.status_code == 404
    order.refresh_from_db()
    assert order.status == OrderStatus.PACKED


def test_complete_rejects_a_crafted_mode(client, shop, manager):  # noqa: F811
    order = to_packed(place_self(manager, shop), manager)
    client.force_login(manager)
    assert client.post(complete_url(order), {"payment_mode": "CARD"}, **HX).status_code == 404


# --------------------------------------------------------------------------- the order page


def change_url(order) -> str:
    return reverse("admin:orders_order_change", args=[order.pk])


def admin_complete_url(order) -> str:
    return reverse("admin:orders_order_complete_order", args=[order.pk])


def test_order_page_shows_complete_for_packed_store_sale_only(client, shop, manager):  # noqa: F811
    packed_self = to_packed(place_self(manager, shop), manager)
    unpacked_self = place_self(manager, shop)
    packed_rider = to_packed(place_rider(manager, shop), manager)
    client.force_login(manager)
    html = client.get(change_url(packed_self)).content.decode()
    assert admin_complete_url(packed_self) in html
    assert "Store sale / No rider" in html
    for order in (unpacked_self, packed_rider):
        assert admin_complete_url(order) not in client.get(change_url(order)).content.decode()


def test_order_page_complete_action(client, shop, manager):  # noqa: F811
    order = to_packed(place_self(manager, shop), manager)
    client.force_login(manager)
    page = client.get(admin_complete_url(order))
    assert page.status_code == 200
    assert 'data-testid="mode-UPI"' in page.content.decode()
    response = client.post(admin_complete_url(order), {"payment_mode": "UPI"})
    assert response.status_code == 302
    assert response["Location"] == change_url(order)
    order.refresh_from_db()
    assert order.status == OrderStatus.DELIVERED
    assert order.store_payment_mode == "UPI"


def test_order_page_complete_refused_for_roles_and_other_stores(client, shop, ops):  # noqa: F811
    order = to_packed(place_self(ops, shop), ops)
    login_with_stores(client, roles.STORE_STAFF, shop.store_model)
    assert client.get(admin_complete_url(order)).status_code == 403
    assert admin_complete_url(order) not in client.get(change_url(order)).content.decode()
    login_with_stores(client, roles.STORE_MANAGER, shop.other_store_model)
    assert client.get(admin_complete_url(order)).status_code == 404
    response = client.post(admin_complete_url(order), {"payment_mode": "CASH"})
    assert response.status_code == 404
    order.refresh_from_db()
    assert order.status == OrderStatus.PACKED


def test_order_list_shows_the_store_sale_badge(client, shop, ops):  # noqa: F811
    place_self(ops, shop)
    client.force_login(ops)
    html = client.get(reverse("admin:orders_order_changelist")).content.decode()
    assert "Store sale / No rider" in html


def test_live_board_card_shows_the_store_sale_badge(client, shop, ops):  # noqa: F811
    order = place_self(ops, shop)
    client.force_login(ops)
    html = client.get(reverse("ops:live-board")).content.decode()
    assert f'data-testid="store-sale-{order.order_number}"' in html


# --------------------------------------------------------------------------- the slip


def slip_html(client, shop, order) -> str:  # noqa: F811
    url = reverse("ops:packing-slip", args=[shop.store_model.code, order.pk])
    return client.get(url).content.decode()


def test_slip_shows_the_store_gstin_when_set(client, shop, manager):  # noqa: F811
    """P8-TC-MO-UI-09: GSTIN next to the store name only when the store has one."""
    order = to_packed(place_rider(manager, shop), manager)
    client.force_login(manager)
    assert "GSTIN" not in slip_html(client, shop, order)
    shop.store_model.gstin = "06AAACJ1234F1Z5"
    shop.store_model.save(update_fields=["gstin"])
    html = slip_html(client, shop, order)
    assert re.search(r'data-testid="store-gstin">GSTIN 06AAACJ1234F1Z5<', html)
    assert 'data-testid="pickup-code"' in html


def test_slip_labels_a_store_sale(client, shop, manager):  # noqa: F811
    order = to_packed(place_self(manager, shop), manager)
    client.force_login(manager)
    html = slip_html(client, shop, order)
    assert 'data-testid="store-sale"' in html
    assert 'data-testid="pickup-code"' not in html
    assert "Store sale: pay at the store" in html
