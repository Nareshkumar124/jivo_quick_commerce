"""New customers (user request 2026-12-18): `/ops/customers/new-customers/`.

- Access: `accounts.view_customer` (05 §3 "Customers (PII)": Super Admin, Ops, Support,
  superusers). Every other role gets 403 (page, HTMX region, download) and no sidebar link;
  non-staff and signed-out visitors go to the login.
- Sign-ups (`User.created_at`) between two IST dates, both included, default today. Staff,
  superusers, riders and anonymised accounts are not listed.
- Orders placed / first order / delivered value: stored order values at the viewer's stores.
- Excel: title row, bold filled frozen header, IST dates as real dates, ₹ amounts, phone as
  text, totals row; file name `new_customers_<from>_to_<to>.xlsx`.
- Range validation: "to" before "from", more than `REPORT_MAX_RANGE_DAYS` days.
"""

import io
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.contrib.gis.geos import Point
from django.urls import reverse
from django.utils import timezone
from freezegun import freeze_time
from openpyxl import load_workbook

from apps.accounts import roles
from apps.accounts.models import Address, User
from apps.accounts.tests.factories import StaffUserFactory, UserFactory
from apps.delivery.tests.factories import RiderFactory
from apps.ops_console import navigation
from apps.ops_console.tests.helpers import (
    ANONYMOUS,
    CUSTOMER_ROLES,
    NON_STAFF,
    PRINCIPALS,
    STAFF_PRINCIPALS,
    expected_status,
    login_as,
)
from apps.orders.choices import OrderStatus
from apps.orders.tests.factories import OrderFactory
from apps.stores.tests.factories import DarkStoreFactory

pytestmark = pytest.mark.django_db


def _money(amount: str) -> dict:
    """Order totals that satisfy the bill check constraints (no fees, no discount)."""
    value = D(amount)
    return {
        "mrp_total": value,
        "item_total": value,
        "product_discount": D("0"),
        "grand_total": value,
    }


D = Decimal
IST = ZoneInfo("Asia/Kolkata")
URL = reverse("ops:new-customers")
HX_REGION = {"HTTP_HX_REQUEST": "true", "HTTP_HX_TARGET": "new-customers-region"}
RANGE = {"date_from": "2026-12-10", "date_to": "2026-12-12"}


def joined(user, when: datetime):
    User.objects.filter(pk=user.pk).update(created_at=when)
    user.refresh_from_db()
    return user


def ist(*args) -> datetime:
    return datetime(*args, tzinfo=IST)


def customer(name, phone, when, **kwargs):
    return joined(UserFactory(name=name, phone=phone, **kwargs), when)


def add_address(user, **kwargs):
    data = {
        "label": "home",
        "receiver_name": user.name,
        "receiver_phone": user.phone,
        "house": "Flat 402",
        "building_street": "Sunshine Apartments",
        "area": "Sector 45",
        "city": "Gurugram",
        "state": "Haryana",
        "pincode": "122003",
        "lat": D("28.45"),
        "lng": D("77.05"),
        "location": Point(77.05, 28.45, srid=4326),
        **kwargs,
    }
    return Address.objects.create(user=user, **data)


@pytest.fixture(autouse=True)
def _frozen():
    with freeze_time("2026-12-18 06:30:00"):  # 12:00 IST
        yield


@pytest.fixture
def people():
    """Sign-ups around the 10-12 Dec (IST) range, plus people who must never be listed."""
    store = DarkStoreFactory(code="NCA")
    other = DarkStoreFactory(code="NCB")
    asha = customer("Asha Verma", "+919811100001", ist(2026, 12, 10, 0, 0))  # first IST minute
    asha.email = "asha@example.com"
    asha.save(update_fields=["email"])
    add_address(asha, area="Old area", pincode="110001")
    add_address(asha, is_default=True)
    ravi = customer("Ravi Kumar", "+919811100002", ist(2026, 12, 12, 23, 59, 59))  # last second
    before = customer("Too Early", "+919811100003", ist(2026, 12, 9, 23, 59, 59))
    after = customer("Too Late", "+919811100004", ist(2026, 12, 13, 0, 0))
    rider = RiderFactory(user=UserFactory(name="Rider Raj", phone="+919811100005")).user
    joined(rider, ist(2026, 12, 11, 10, 0))
    staff = joined(StaffUserFactory(name="Staff Sam"), ist(2026, 12, 11, 10, 0))
    gone = customer("Gone User", "+919811100006", ist(2026, 12, 11, 10, 0))
    User.objects.filter(pk=gone.pk).update(anonymised_at=timezone.now())
    # Asha: two delivered orders and one cancelled at her store, one delivered elsewhere.
    OrderFactory(
        user=asha,
        store=store,
        status=OrderStatus.DELIVERED,
        **_money("249.50"),
        placed_at=ist(2026, 12, 10, 20, 15),
    )
    OrderFactory(
        user=asha,
        store=store,
        status=OrderStatus.DELIVERED,
        **_money("100.25"),
        placed_at=ist(2026, 12, 14, 9, 0),
    )
    OrderFactory(user=asha, store=store, status=OrderStatus.CANCELLED, **_money("50.00"))
    OrderFactory(
        user=asha,
        store=other,
        status=OrderStatus.DELIVERED,
        **_money("1000.00"),
        placed_at=ist(2026, 12, 15, 9, 0),
    )
    # Ravi: an online order that never got paid (not placed).
    OrderFactory(user=ravi, store=store, status=OrderStatus.PAYMENT_FAILED, placed_at=None)
    return {
        "store": store,
        "other": other,
        "asha": asha,
        "ravi": ravi,
        "before": before,
        "after": after,
        "rider": rider,
        "staff": staff,
        "gone": gone,
    }


def xlsx(response):
    return load_workbook(io.BytesIO(response.content))


# --------------------------------------------------------------------------- access


@pytest.mark.parametrize("principal", PRINCIPALS)
def test_page_access_per_role(client, principal):
    login_as(client, principal)
    response = client.get(URL)
    if principal in (ANONYMOUS, NON_STAFF):
        assert response.status_code == 302
        return
    assert response.status_code == expected_status(principal, CUSTOMER_ROLES)


@pytest.mark.parametrize("principal", sorted(STAFF_PRINCIPALS - CUSTOMER_ROLES))
def test_region_and_download_refused_for_other_roles(client, people, principal):
    login_as(client, principal)
    assert client.get(URL, RANGE, **HX_REGION).status_code == 403
    response = client.get(URL, {**RANGE, "export": "xlsx"})
    assert response.status_code == 403
    assert b"Asha" not in response.content


@pytest.mark.parametrize("principal", sorted(STAFF_PRINCIPALS))
def test_sidebar_link_only_for_customer_roles(principal):
    from apps.ops_console.tests.helpers import make_principal

    user = make_principal(principal)
    items = [item for section in navigation.MODULES for item in section.items if item.url_name]
    link = next(item for item in items if item.url_name == "ops:new-customers")
    assert link.allowed(user) is (principal in CUSTOMER_ROLES)


# --------------------------------------------------------------------------- page


@pytest.mark.parametrize("principal", sorted(CUSTOMER_ROLES))
def test_lists_only_customers_signed_up_in_the_ist_range(client, people, principal):
    login_as(client, principal)
    response = client.get(URL, RANGE)
    assert response.status_code == 200
    body = response.content.decode()
    assert "Asha Verma" in body
    assert "Ravi Kumar" in body
    for absent in ("Too Early", "Too Late", "Rider Raj", "Staff Sam", "Gone User"):
        assert absent not in body
    assert "2 customers" in body
    assert "+919811100001" in body  # full phone: these roles see customers in full
    assert "Sector 45" in body
    assert "122003" in body


def test_default_range_is_today(client, people):
    today = customer("Today Tara", "+919811100009", ist(2026, 12, 18, 0, 5))
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(URL)
    body = response.content.decode()
    assert today.name in body
    assert "Asha Verma" not in body
    assert 'value="2026-12-18"' in body


def test_orders_and_value_from_stored_totals_at_all_stores(client, people):
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(URL, RANGE)
    row = next(
        item for item in response.context["items"] if item["customer"].pk == people["asha"].pk
    )
    asha = row["customer"]
    assert asha.orders_placed == 4  # 3 at NCA (one cancelled) + 1 at NCB
    assert asha.delivered_value == D("1349.75")
    assert row["first_order"] == datetime(2026, 12, 10, 20, 15)
    ravi = next(
        i["customer"] for i in response.context["items"] if i["customer"].pk == people["ravi"].pk
    )
    assert ravi.orders_placed == 0
    assert ravi.delivered_value is None


def test_store_scoped_viewer_counts_only_their_store_orders(people):
    """Defensive: if a store-scoped role ever gets `view_customer`, orders follow its stores."""
    from django.contrib.auth.models import Group, Permission

    from apps.ops_console.new_customers import new_customers
    from apps.stores.services import grant_store_access

    manager = StaffUserFactory()
    manager.groups.add(Group.objects.get(name=roles.STORE_MANAGER))
    manager.user_permissions.add(
        Permission.objects.get(content_type__app_label="accounts", codename="view_customer")
    )
    grant_store_access(manager, people["store"])
    manager = User.objects.get(pk=manager.pk)
    rows = {c.pk: c for c in new_customers(manager, date(2026, 12, 10), date(2026, 12, 12))}
    assert rows[people["asha"].pk].orders_placed == 3
    assert rows[people["asha"].pk].delivered_value == D("349.75")


def test_htmx_region_is_a_partial(client, people):
    login_as(client, roles.OPS)
    response = client.get(URL, RANGE, **HX_REGION)
    assert response.status_code == 200
    body = response.content.decode()
    assert body.lstrip().startswith('<div id="new-customers-region"')
    assert "<aside" not in body
    assert "<html" not in body


def _queries(client, params) -> int:
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    with CaptureQueriesContext(connection) as queries:
        assert client.get(URL, params).status_code == 200
    return len(queries.captured_queries)


def test_query_count_is_flat(client, people):
    """No N+1: 15 more customers (with addresses and orders) cost no extra query, on the page
    and on the download."""
    login_as(client, roles.SUPER_ADMIN)
    client.get(URL, RANGE)  # warm the session / permission caches
    small_page = _queries(client, RANGE)
    small_file = _queries(client, {**RANGE, "export": "xlsx"})
    for n in range(15):
        bulk = customer(f"Bulk {n}", f"+91982220{n:04d}", ist(2026, 12, 11, 9, n))
        add_address(bulk)
        OrderFactory(user=bulk, store=people["store"], status=OrderStatus.DELIVERED)
    assert _queries(client, RANGE) <= small_page
    assert _queries(client, {**RANGE, "export": "xlsx"}) <= small_file
    response = client.get(URL, RANGE)
    assert response.context["rows"].paginator.count == 17


# --------------------------------------------------------------------------- validation


@pytest.mark.parametrize(
    ("params", "message"),
    [
        ({"date_from": "2026-12-12", "date_to": "2026-12-10"}, "before the"),
        ({"date_from": "2025-01-01", "date_to": "2026-12-18"}, "at most 366 days"),
        ({"date_from": "nope", "date_to": "2026-12-18"}, "valid date"),
    ],
)
def test_invalid_ranges_show_a_friendly_error(client, people, params, message):
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(URL, params)
    assert response.status_code == 200
    assert message in response.content.decode()
    download = client.get(URL, {**params, "export": "xlsx"})
    assert download["Content-Type"].startswith("text/html")
    assert message in download.content.decode()


def test_full_year_is_allowed(client, people):
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(URL, {"date_from": "2025-12-18", "date_to": "2026-12-18"})
    assert response.context["rows"] is not None


# --------------------------------------------------------------------------- Excel


def test_excel_download(client, people):
    login_as(client, roles.SUPPORT)
    response = client.get(URL, {**RANGE, "export": "xlsx"})
    assert response.status_code == 200
    assert response["Content-Type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert response["Content-Disposition"] == (
        'attachment; filename="new_customers_2026-12-10_to_2026-12-12.xlsx"'
    )
    sheet = xlsx(response).active
    assert sheet["A1"].value == "New customers: 10-Dec-2026 to 12-Dec-2026"
    assert sheet["A1"].font.bold
    header = [cell.value for cell in sheet[2]]
    assert header == [
        "S.No",
        "Name",
        "Phone",
        "Email",
        "Signed up (IST)",
        "Status",
        "Area",
        "City",
        "Pincode",
        "Orders placed",
        "First order (IST)",
        "Delivered order value",
    ]
    assert all(cell.font.bold for cell in sheet[2])
    assert sheet["A2"].fill.start_color.rgb.endswith("DCE6F1")
    assert sheet.freeze_panes == "A3"

    asha = [cell.value for cell in sheet[3]]
    assert asha[:4] == [1, "Asha Verma", "+919811100001", "asha@example.com"]
    assert asha[4] == datetime(2026, 12, 10, 0, 0)  # IST, a real date
    assert asha[5] == "Active"
    assert asha[6:9] == ["Sector 45", "Gurugram", "122003"]
    assert asha[9] == 4
    assert asha[10].date() == date(2026, 12, 10)
    assert Decimal(str(asha[11])) == D("1349.75")
    assert sheet["C3"].data_type == "s"
    assert sheet["C3"].number_format == "@"
    assert sheet["E3"].is_date
    assert "yyyy" in sheet["E3"].number_format
    assert "₹" in sheet["L3"].number_format
    assert "0.00" in sheet["L3"].number_format

    ravi = [cell.value for cell in sheet[4]]
    assert ravi[:3] == [2, "Ravi Kumar", "+919811100002"]
    assert ravi[4] == datetime(2026, 12, 12, 23, 59, 59)
    assert ravi[9] == 0
    assert ravi[10] is None
    assert ravi[11] is None

    totals = [cell.value for cell in sheet[5]]
    assert totals[0] == "Total"
    assert totals[1] == "2 customers"
    assert totals[9] == 4
    assert Decimal(str(totals[11])) == D("1349.75")
    assert sheet.max_row == 5


def test_excel_escapes_formula_like_names(client):
    customer("=HYPERLINK(1)", "+919811100010", ist(2026, 12, 18, 9, 0))
    login_as(client, roles.SUPER_ADMIN)
    sheet = xlsx(client.get(URL, {"export": "xlsx"})).active
    assert sheet["B3"].value == "'=HYPERLINK(1)"
    assert sheet["B3"].data_type == "s"


def test_empty_excel_has_header_and_zero_totals(client):
    login_as(client, roles.SUPER_ADMIN)
    sheet = xlsx(
        client.get(URL, {"date_from": "2026-01-01", "date_to": "2026-01-02", "export": "xlsx"})
    ).active
    assert sheet["A2"].value == "S.No"
    assert [sheet["A3"].value, sheet["B3"].value, sheet["J3"].value] == ["Total", "0 customers", 0]


def test_export_refuses_too_many_rows(client, people, monkeypatch):
    from apps.ops_console import new_customers

    monkeypatch.setattr(new_customers, "MAX_EXPORT_ROWS", 1)
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(URL, {**RANGE, "export": "xlsx"})
    assert response["Content-Type"].startswith("text/html")
    assert "More than 1 customers" in response.content.decode()
