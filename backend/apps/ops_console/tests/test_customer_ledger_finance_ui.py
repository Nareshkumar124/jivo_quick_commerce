# ruff: noqa: F811 - pytest fixtures imported from the shared test modules
"""Finance views the customer ledger, view only (owner decision 2026-12-11): the customers and
dues list, ledgers (print, CSV) and an order's payment history; no record payment, reverse,
refund, add / edit customer or New order (crafted POSTs are 403). Test ids P8-TC-LG-FIN-nn."""

import pytest
from django.core.exceptions import PermissionDenied
from django.urls import reverse

from apps.accounts import roles
from apps.cart.tests.conftest import shop  # noqa: F401 - shared fixture
from apps.ops_console.tests.helpers import login_with_stores, staff_in_role
from apps.ops_console.tests.test_customer_ledger_ui import (  # noqa: F401 - fixtures
    CUSTOMERS,
    ledger_url,
    pay_data,
    pay_later,
    pay_url,
    saved,
)
from apps.ops_console.tests.test_manual_orders import PHONE, manager  # noqa: F401 - fixtures
from apps.orders import customer_book, ledger, staff_payments
from apps.orders.models import OrderPayment, StaffCustomer

pytestmark = pytest.mark.django_db


@pytest.fixture
def payment(pay_later):
    return staff_payments.record_staff_payment(
        staff_in_role(roles.SUPER_ADMIN), pay_later.pk, amount="10", method="CASH"
    ).payment


def test_finance_reads_list_ledger_csv_and_history(client, shop, pay_later, saved, payment):
    """P8-TC-LG-FIN-01: every read page loads, with no write links or forms; phones masked."""
    login_with_stores(client, roles.FINANCE, shop.store_model)
    html = client.get(CUSTOMERS).content.decode()
    assert f'data-testid="customer-{saved.pk}"' in html
    assert 'data-testid="add-customer"' not in html
    assert f'data-testid="edit-{saved.pk}"' not in html
    assert PHONE not in html  # Finance has limited PII (05 §3)
    rows = client.get(reverse("ops:customer-list-rows"), {"q": "Ravi"})
    assert rows.status_code == 200

    page = client.get(ledger_url(saved))
    assert page.status_code == 200
    body = page.content.decode()
    assert page.context["ledger"].total_received == payment.amount
    assert 'data-testid="ledger-print"' in body
    assert 'data-testid="ledger-csv"' in body
    assert 'data-testid="edit-customer"' not in body
    assert "Record payment" not in body
    assert PHONE not in body

    csv = client.get(reverse("ops:customer-ledger-csv", args=[saved.pk]))
    assert csv.status_code == 200
    assert pay_later.order_number in csv.content.decode()

    history = client.get(pay_url(pay_later))
    assert history.status_code == 200
    text = history.content.decode()
    assert f'data-testid="payment-{payment.pk}"' in text
    assert 'data-testid="record-payment-form"' not in text
    assert 'data-testid="view-only"' in text
    assert f'data-testid="reverse-{payment.pk}"' not in text
    assert 'data-testid="refund-form"' not in text
    assert 'data-testid="ledger-link"' in text
    assert PHONE not in text


def test_finance_posts_are_refused(client, shop, pay_later, saved, payment):
    """P8-TC-LG-FIN-02: crafted POSTs for record, reverse, refund, add and edit are 403 and
    change nothing; New order stays closed."""
    login_with_stores(client, roles.FINANCE, shop.store_model)
    assert client.post(pay_url(pay_later), pay_data("1")).status_code == 403
    reverse_url = reverse("ops:order-payment-reverse", args=[pay_later.pk, payment.pk])
    assert client.post(reverse_url, {"reason": "x"}).status_code == 403
    refund_url = reverse("ops:order-payment-refund", args=[pay_later.pk])
    assert client.post(refund_url, pay_data("1", reason="x")).status_code == 403
    new = {"store": shop.store_model.pk, "phone": "9811122233", "name": "Asha"}
    assert client.post("/ops/customers/new/", new).status_code == 403
    edit_url = reverse("ops:customer-edit", args=[saved.pk])
    assert client.post(edit_url, {"name": "Hacked"}).status_code == 403
    assert client.get(reverse("ops:new-order")).status_code == 403
    assert OrderPayment.objects.count() == 1
    saved.refresh_from_db()
    assert saved.name != "Hacked"
    assert not StaffCustomer.objects.filter(name="Asha").exists()


def test_finance_sees_every_store(client, shop, manager, pay_later, saved):
    """P8-TC-LG-FIN-03: Finance is a global role (stores_for: every store), so another
    store's saved customer is listed too; a Store Manager of the first store does not see it."""
    from apps.stores.services import grant_store_access

    other_manager = staff_in_role(roles.STORE_MANAGER)
    grant_store_access(other_manager, shop.other_store_model)
    other = customer_book.create_saved_customer(
        other_manager, shop.other_store_model, phone="9800000077", name="Other Store Co"
    )
    login_with_stores(client, roles.FINANCE, shop.store_model)
    html = client.get(CUSTOMERS).content.decode()
    assert f'data-testid="customer-{other.pk}"' in html
    assert client.get(ledger_url(other)).status_code == 200
    client.force_login(manager)
    assert f'data-testid="customer-{other.pk}"' not in client.get(CUSTOMERS).content.decode()
    assert client.get(ledger_url(other)).status_code == 404


def test_services_read_yes_write_no(shop, pay_later, saved):
    """P8-TC-LG-FIN-04: the services: Finance reads (list, one entry, ledger), never writes."""
    finance = staff_in_role(roles.FINANCE)
    assert ledger.can_view_ledger(finance)
    assert customer_book.saved_customers(finance, include_inactive=True).filter(pk=saved.pk)
    assert customer_book.get_saved_customer(finance, saved.pk) == saved
    assert ledger.customer_ledger(finance, saved.pk).customer == saved
    with pytest.raises(PermissionDenied):
        customer_book.update_saved_customer(finance, saved.pk, name="Hacked")
    with pytest.raises(PermissionDenied):
        customer_book.create_saved_customer(finance, shop.store_model, phone=PHONE, name="X")
    with pytest.raises(PermissionDenied):
        customer_book.saved_for_order(finance, shop.store_model, saved.pk)
    with pytest.raises(PermissionDenied):
        staff_payments.record_staff_payment(finance, pay_later.pk, amount="1", method="CASH")
    for role in (roles.SUPPORT, roles.STORE_STAFF, roles.CATALOG_MANAGER):
        assert not ledger.can_view_ledger(staff_in_role(role))
