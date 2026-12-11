# ruff: noqa: F811 - pytest fixtures imported from the shared test modules
"""Ops Console customer ledger (08 §2.2, owner decisions 2026-12-11, DL-88): saved customers,
the ledger page, payments on pay-later orders (record, overpay, reversal, refund) and the saved
customer picker on "New order". Test ids P8-TC-LG-UI-nn. Real backend services."""

from decimal import Decimal

import pytest
from django.urls import reverse

from apps.accounts import roles
from apps.cart.tests.conftest import shop  # noqa: F401 - shared fixture
from apps.ops_console import new_order
from apps.ops_console.tests.helpers import login_with_stores, staff_in_role
from apps.ops_console.tests.test_manual_orders import (  # noqa: F401 - fixtures
    HX,
    NEW,
    PHONE,
    form_data,
    manager,
    ops,
    place_self,
)
from apps.orders import customer_book, staff_payments, store_ops
from apps.orders.models import Order, OrderPayment, StaffCustomer

pytestmark = pytest.mark.django_db

D = Decimal
CUSTOMERS = "/ops/customers/"


def pay_url(order) -> str:
    return reverse("ops:order-payments", args=[order.pk])


def ledger_url(customer) -> str:
    return reverse("ops:customer-ledger", args=[customer.pk])


def pay_data(amount, **extra) -> dict:
    return {"amount": str(amount), "method": "UPI", "token": new_order.new_token(), **extra}


@pytest.fixture
def pay_later(manager, shop):
    return place_self(manager, shop, mode="PAY_LATER")


@pytest.fixture
def saved(manager, shop, pay_later):
    """place_staff_order auto-saves the customer in the store's book."""
    return StaffCustomer.objects.get(store=shop.store_model, user=pay_later.user)


# --------------------------------------------------------------------------- access


@pytest.mark.parametrize(
    ("role", "can_view", "can_edit"),
    [
        (roles.SUPER_ADMIN, True, True),
        (roles.OPS, True, True),
        (roles.STORE_MANAGER, True, True),
        (roles.STORE_STAFF, False, False),
        (roles.SUPPORT, False, False),
        (roles.CATALOG_MANAGER, False, False),
        (roles.FINANCE, True, False),  # view only (owner decision 2026-12-11)
    ],
)
def test_role_matrix(client, shop, pay_later, saved, role, can_view, can_edit):
    """P8-TC-LG-UI-01: customers, ledger, CSV and payments pages need `view_ledger`
    (`orders.create_staff_order` or Finance's view permissions); add / edit need
    `orders.create_staff_order`."""
    login_with_stores(client, role, shop.store_model)
    csv_url = reverse("ops:customer-ledger-csv", args=[saved.pk])
    for url in (CUSTOMERS, ledger_url(saved), csv_url, pay_url(pay_later)):
        assert client.get(url).status_code == (200 if can_view else 403), url
    edit_url = reverse("ops:customer-edit", args=[saved.pk])
    for url in ("/ops/customers/new/", edit_url):
        assert client.get(url).status_code == (200 if can_edit else 403), url
    if can_view:  # the sidebar link follows the same capability
        assert 'href="/ops/customers/"' in client.get(CUSTOMERS).content.decode()


def test_other_store_is_404(client, shop, pay_later, saved):
    """P8-TC-LG-UI-02 (IDOR): another store's manager gets 404 on every page and POST."""
    login_with_stores(client, roles.STORE_MANAGER, shop.other_store_model)
    payment = staff_payments.record_staff_payment(
        staff_in_role(roles.SUPER_ADMIN), pay_later.pk, amount="1", method="CASH"
    ).payment
    assert client.get(ledger_url(saved)).status_code == 404
    assert client.get(reverse("ops:customer-edit", args=[saved.pk])).status_code == 404
    assert client.get(reverse("ops:customer-ledger-csv", args=[saved.pk])).status_code == 404
    assert client.get(pay_url(pay_later)).status_code == 404
    assert client.post(pay_url(pay_later), pay_data("1")).status_code == 404
    reverse_url = reverse("ops:order-payment-reverse", args=[pay_later.pk, payment.pk])
    assert client.post(reverse_url, {"reason": "x"}).status_code == 404
    assert f"customer-{saved.pk}" not in client.get(CUSTOMERS).content.decode()
    assert OrderPayment.objects.count() == 1


# --------------------------------------------------------------------------- payments


def test_record_partial_then_full(client, manager, pay_later):
    """P8-TC-LG-UI-03: the form is prefilled with what is due; a part payment makes the order
    "Partly paid"; the rest pays it; the All orders row shows received / due."""
    client.force_login(manager)
    total = pay_later.grand_total
    page = client.get(pay_url(pay_later))
    assert page.context["form"].initial["amount"] == total
    assert 'data-testid="record-payment-form"' in page.content.decode()

    response = client.post(pay_url(pay_later), pay_data("100", reference="UTR1"))
    assert response.status_code == 302
    pay_later.refresh_from_db()
    assert pay_later.payment_status == "PARTIALLY_PAID"
    assert pay_later.amount_received == D("100.00")
    listing = client.get("/ops/orders/?payment_status=PARTIALLY_PAID").content.decode()
    assert pay_later.order_number in listing
    assert "Partly paid" in listing
    assert f'data-testid="record-payment-{pay_later.order_number}"' in listing

    rest = total - D("100.00")
    assert client.post(pay_url(pay_later), pay_data(rest, method="CHEQUE")).status_code == 302
    pay_later.refresh_from_db()
    assert pay_later.payment_status == "COD_COLLECTED"
    html = client.get(pay_url(pay_later)).content.decode()
    assert 'data-testid="nothing-due"' in html
    assert "UTR1" in html


def test_overpay_and_bad_input_inline(client, manager, pay_later):
    """P8-TC-LG-UI-04: overpayment and bad amounts are refused with the message on the field."""
    client.force_login(manager)
    over = pay_later.grand_total + D("0.01")
    response = client.post(pay_url(pay_later), pay_data(over))
    assert response.status_code == 400
    assert "more than what is still due" in response.content.decode()
    assert response.context["form"].errors["amount"]
    bad = client.post(pay_url(pay_later), pay_data("abc"))
    assert bad.status_code == 400
    assert client.post(pay_url(pay_later), pay_data("10", method="CARD")).status_code == 400
    assert not OrderPayment.objects.exists()


def test_double_submit_records_once(client, manager, pay_later):
    client.force_login(manager)
    data = pay_data("50")
    assert client.post(pay_url(pay_later), data).status_code == 302
    assert client.post(pay_url(pay_later), data).status_code == 302
    assert OrderPayment.objects.count() == 1


def test_reversal_only_for_permitted_roles(client, shop, manager, ops, pay_later):
    """P8-TC-LG-UI-05: Store Manager sees and uses "Reverse"; Ops (no orders.reverse_payment)
    sees no button and a crafted POST is refused (403)."""
    payment = staff_payments.record_staff_payment(
        manager, pay_later.pk, amount="100", method="CASH"
    ).payment
    url = reverse("ops:order-payment-reverse", args=[pay_later.pk, payment.pk])
    client.force_login(ops)
    assert (
        f'data-testid="reverse-{payment.pk}"' not in client.get(pay_url(pay_later)).content.decode()
    )
    assert client.post(url, {"reason": "mistake"}).status_code == 403
    client.force_login(manager)
    assert f'data-testid="reverse-{payment.pk}"' in client.get(pay_url(pay_later)).content.decode()
    assert client.post(url, {"reason": "mistake"}).status_code == 302
    pay_later.refresh_from_db()
    assert pay_later.amount_received == D("0.00")
    assert pay_later.payment_status == "PAYMENT_PENDING"
    assert OrderPayment.objects.filter(kind="REVERSAL").count() == 1


def test_cancelled_with_payment_needs_settlement_and_refund(client, manager, pay_later, saved):
    """P8-TC-LG-UI-06: cancelled after a payment: warnings on the payments and ledger pages and
    the list; a refund settles it."""
    staff_payments.record_staff_payment(manager, pay_later.pk, amount="100", method="CASH")
    store_ops.cancel_by_staff(pay_later.pk, by=manager, reason="CUSTOMER_REQUEST")
    client.force_login(manager)
    html = client.get(pay_url(pay_later)).content.decode()
    assert 'data-testid="needs-settlement"' in html
    assert 'data-testid="refund-form"' in html
    assert 'data-testid="needs-settlement"' in client.get(ledger_url(saved)).content.decode()
    listing = client.get("/ops/orders/").content.decode()
    assert f'data-testid="needs-settlement-{pay_later.order_number}"' in listing
    change = client.get(reverse("admin:orders_order_change", args=[pay_later.pk])).content.decode()
    assert 'data-testid="needs-settlement"' in change

    refund_url = reverse("ops:order-payment-refund", args=[pay_later.pk])
    refused = client.post(refund_url, pay_data("100.01", reason="cancelled", method="CASH"))
    assert refused.status_code == 400
    done = client.post(refund_url, pay_data("100", reason="cancelled", method="CASH"))
    assert done.status_code == 302
    pay_later.refresh_from_db()
    assert not staff_payments.needs_settlement(pay_later)


def test_not_pay_later_order_has_no_form(client, shop, manager):
    order = place_self(manager, shop, mode="CASH")
    client.force_login(manager)
    html = client.get(pay_url(order)).content.decode()
    assert 'data-testid="not-pay-later"' in html
    response = client.post(pay_url(order), pay_data("1"))
    assert response.status_code == 409
    assert not OrderPayment.objects.exists()


def test_admin_order_page_links_and_mark_paid_before_delivery(client, manager, pay_later):
    """The admin order page shows received / due and links to the payments page; "Mark paid"
    now works before delivery (pays the rest)."""
    client.force_login(manager)
    change = client.get(reverse("admin:orders_order_change", args=[pay_later.pk])).content.decode()
    assert pay_url(pay_later) in change
    payments_action = reverse("admin:orders_order_record_payment", args=[pay_later.pk])
    assert client.get(payments_action)["Location"] == pay_url(pay_later)
    mark = reverse("admin:orders_order_mark_paid", args=[pay_later.pk])
    assert client.post(mark, {"mode": "CASH"}).status_code == 302
    pay_later.refresh_from_db()
    assert pay_later.payment_status == "COD_COLLECTED"


# --------------------------------------------------------------------------- ledger, customers


def test_ledger_totals_and_csv(client, manager, pay_later, saved):
    """P8-TC-LG-UI-07: the ledger shows the service's totals; CSV has the entries."""
    staff_payments.record_staff_payment(manager, pay_later.pk, amount="100", method="UPI")
    client.force_login(manager)
    response = client.get(ledger_url(saved))
    assert response.status_code == 200
    ledger = response.context["ledger"]
    assert ledger.total_billed == pay_later.grand_total
    assert ledger.total_received == D("100.00")
    assert ledger.outstanding == pay_later.grand_total - D("100.00")
    html = response.content.decode()
    assert f'data-testid="record-{pay_later.order_number}"' in html
    assert len(ledger.entries) == 2
    csv = client.get(reverse("ops:customer-ledger-csv", args=[saved.pk])).content.decode()
    assert "Payment received" in csv
    assert pay_later.order_number in csv
    future = client.get(ledger_url(saved), {"date_from": "2099-01-01"})
    assert future.context["ledger"].entries == []


def test_customers_list_filter_and_masking(client, shop, manager, ops, pay_later, saved):
    """P8-TC-LG-UI-08: outstanding per customer, "has dues" filter, masked phone for the
    Store Manager, full for Ops."""
    customer_book.create_saved_customer(ops, shop.store_model, phone="9800000011", name="No Dues")
    client.force_login(manager)
    html = client.get(CUSTOMERS, {"dues": "dues"}).content.decode()
    assert f'data-testid="customer-{saved.pk}"' in html
    assert "No Dues" not in html
    assert PHONE not in html
    assert "XXXXXX5678" in html
    client.force_login(ops)
    assert PHONE in client.get(CUSTOMERS).content.decode()


def test_customers_list_query_count(client, shop, manager, django_assert_max_num_queries):
    for n in range(8):
        customer_book.create_saved_customer(
            manager, shop.store_model, phone=f"98000000{n:02d}", name=f"C{n}"
        )
    client.force_login(manager)
    client.get(CUSTOMERS)  # warm caches (session, permissions)
    with django_assert_max_num_queries(14):
        response = client.get(CUSTOMERS)
    assert response.status_code == 200


def test_add_and_edit_customer(client, shop, manager):
    client.force_login(manager)
    data = {"store": shop.store_model.pk, "phone": "98111 22233", "name": "Asha", "gstin": "bad"}
    bad = client.post("/ops/customers/new/", data)
    assert bad.status_code == 400
    assert "GSTIN" in bad.content.decode()
    data["gstin"] = ""
    assert client.post("/ops/customers/new/", data).status_code == 302
    customer = StaffCustomer.objects.get(name="Asha")
    again = client.post("/ops/customers/new/", data)
    assert again.status_code == 400
    assert 'data-testid="duplicate-link"' in again.content.decode()
    edit = reverse("ops:customer-edit", args=[customer.pk])
    response = client.post(edit, {"name": "Asha V", "business_name": "Verma Stores"})
    assert response.status_code == 302
    customer.refresh_from_db()
    assert (customer.name, customer.business_name, customer.is_active) == (
        "Asha V",
        "Verma Stores",
        False,
    )


# --------------------------------------------------------------------------- new order picker


def test_new_order_with_saved_customer(client, shop, manager, ops, saved):
    """P8-TC-LG-UI-09: search finds the saved customer (by name; phone digits only for full-PII
    roles); picking fills the panel; the order is placed for them without a phone."""
    search = reverse("ops:new-order-saved-customers")
    client.force_login(manager)
    hits = client.post(search, {"store": shop.store_model.pk, "saved_q": "Ravi"}, **HX)
    assert f'data-testid="saved-hit-{saved.pk}"' in hits.content.decode()
    by_phone = client.post(search, {"store": shop.store_model.pk, "saved_q": "5678"}, **HX)
    assert f"saved-hit-{saved.pk}" not in by_phone.content.decode()  # masked role
    client.force_login(ops)
    by_phone = client.post(search, {"store": shop.store_model.pk, "saved_q": "5678"}, **HX)
    assert f"saved-hit-{saved.pk}" in by_phone.content.decode()
    other = client.post(search, {"store": shop.other_store_model.pk, "saved_q": "Ravi"}, **HX)
    assert f"saved-hit-{saved.pk}" not in other.content.decode()

    panel = client.post(
        reverse("ops:new-order-customer"),
        {"store": shop.store_model.pk, "saved_customer": saved.pk},
        **HX,
    ).content.decode()
    assert f'name="saved_customer" value="{saved.pk}"' in panel

    data = form_data(shop, customer_phone="", customer_name="", saved_customer=str(saved.pk))
    response = client.post(NEW, data)
    assert response.status_code == 302, response.content.decode()[:500]
    order = Order.objects.latest("pk")
    assert order.user_id == saved.user_id


def test_new_order_save_checkbox(client, shop, ops):
    client.force_login(ops)
    html = client.get(NEW).content.decode()
    assert 'data-testid="saved-search-input"' in html
    assert 'name="save_customer" value="1" checked' in html
    assert client.post(NEW, form_data(shop)).status_code == 302  # box unticked: not saved
    assert not StaffCustomer.objects.exists()
    data = form_data(shop, customer_phone="98111 00000", save_customer="1")
    assert client.post(NEW, data).status_code == 302
    assert StaffCustomer.objects.filter(store=shop.store_model).count() == 1
    missing = client.post(NEW, form_data(shop, customer_phone=""))
    assert missing.status_code == 400
