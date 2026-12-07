"""Purchase history (owner decision 2026-12-07, ADR 0005 §8): `/ops/profit/purchases/`.

- Owners only (Super Admin, superusers: `catalog.view_variantcost`): every other role gets 403
  (page, HTMX region and exports) and no sidebar link; signed-out visitors go to the login.
- Rows are `inventory.services.purchase_history`'s: priced INWARD rows, newest first, with
  date (IST), store, product + size, qty, price, line total, bill no. and who added it.
- Filters: IST date range, store, product. CSV and Excel exports of the filtered rows.
"""

import csv
import html
import io
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from freezegun import freeze_time

from apps.accounts import roles
from apps.catalog.tests.factories import VariantFactory
from apps.inventory import services
from apps.inventory.models import MovementType
from apps.ops_console import navigation
from apps.ops_console.tests.helpers import (
    PRINCIPALS,
    ROLES,
    SUPERUSER,
    expected_status,
    login_as,
    make_principal,
)
from apps.stores.tests.factories import DarkStoreFactory

pytestmark = pytest.mark.django_db

D = Decimal
URL = "ops:purchases"
OWNERS = frozenset({roles.SUPER_ADMIN, SUPERUSER})
OTHERS = [role for role in ROLES if role != roles.SUPER_ADMIN]
HX_REGION = {"HTTP_HX_REQUEST": "true", "HTTP_HX_TARGET": "profit-region"}
RANGE = {"date_from": "2026-12-01", "date_to": "2026-12-07"}
LEAK_PRICE = "87.13"  # appears nowhere else, to prove it never leaks to other roles


def inward(store, variant, quantity, price, bill="", actor=None):
    return services.adjust_stock(
        store=store,
        variant=variant,
        delta=quantity,
        movement_type=MovementType.INWARD,
        reason="GRN",
        actor=actor,
        unit_cost=price,
        bill_no=bill,
    )


@pytest.fixture
def buys():
    """Two stores. 2 Dec 10:00 IST: oil 10 x ₹87.13 at PA (bill B-1). 5 Dec 15:00 IST: chia
    4 x ₹40.50 at PB. An inward without a price (not listed)."""
    owner = make_principal(roles.SUPER_ADMIN)
    owner.name = "Owner One"
    owner.save(update_fields=["name"])
    pa = DarkStoreFactory(code="PUA")
    pb = DarkStoreFactory(code="PUB")
    oil = VariantFactory(sku="PU-OIL", selling_price=D("150.00"))
    chia = VariantFactory(sku="PU-CHIA", selling_price=D("90.00"))
    with freeze_time("2026-12-02 04:30:00"):
        first = inward(pa, oil, 10, LEAK_PRICE, "B-1", actor=owner)
    with freeze_time("2026-12-05 09:30:00"):
        second = inward(pb, chia, 4, "40.50")
        inward(pb, oil, 3, None)
    return {"pa": pa, "pb": pb, "oil": oil, "chia": chia, "first": first, "second": second}


@pytest.fixture(autouse=True)
def _frozen():
    with freeze_time("2026-12-07 06:30:00"):
        yield


def text(response) -> str:
    return html.unescape(response.content.decode())


# --------------------------------------------------------------------------- role matrix


@pytest.mark.parametrize("principal", PRINCIPALS)
def test_purchase_history_is_for_owners_only(client, principal, buys):
    login_as(client, principal)
    expected = expected_status(principal, OWNERS)
    for params in (RANGE, {**RANGE, "export": "csv"}, {**RANGE, "export": "xlsx"}):
        response = client.get(reverse(URL), params)
        assert response.status_code == expected, params
        if expected == 403:
            assert response["X-Ops-Refused"] == "1"
            assert LEAK_PRICE not in text(response)


@pytest.mark.parametrize("principal", OTHERS)
def test_htmx_region_refused_to_other_roles(client, principal, buys):
    login_as(client, principal)
    response = client.get(reverse(URL), RANGE, **HX_REGION)
    assert response.status_code == 403
    assert LEAK_PRICE not in text(response)


@pytest.mark.parametrize("principal", [*ROLES, SUPERUSER])
def test_sidebar_link_only_with_the_cost_permission(principal):
    items = [
        item["title"]
        for section in navigation.visible_sections(make_principal(principal))
        for item in section["items"]
    ]
    assert ("Purchase history" in items) == (principal in OWNERS)


# --------------------------------------------------------------------------- page


def test_lists_priced_inward_newest_first_with_every_column(client, buys):
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse(URL), RANGE)
    assert response.status_code == 200
    rows = list(response.context["rows"].object_list)
    assert [row.pk for row in rows] == [buys["second"].pk, buys["first"].pk]
    assert rows[1].line_total == D("871.30")
    page = text(response)
    first = page[page.index(f'data-testid="purchase-row-{buys["first"].pk}"') :]
    first = first[: first.index("</tr>")]
    for value in ("02 Dec 2026, 10:00", "PUA", "PU-OIL", "₹87.13", "₹871.30", "B-1", "Owner One"):
        assert value in first, value
    assert 'data-testid="profit-tabs"' in page
    assert 'aria-current="page">Purchase history' in page


def test_filters_by_store_product_and_dates(client, buys):
    login_as(client, roles.SUPER_ADMIN)

    def ids(params):
        response = client.get(reverse(URL), params)
        return [row.pk for row in response.context["rows"].object_list]

    assert ids({**RANGE, "store": buys["pa"].pk}) == [buys["first"].pk]
    assert ids({**RANGE, "variant": buys["chia"].pk}) == [buys["second"].pk]
    assert ids({"date_from": "2026-12-03", "date_to": "2026-12-07"}) == [buys["second"].pk]
    # Default range: the last 30 days.
    assert ids({}) == [buys["second"].pk, buys["first"].pk]


def test_bad_dates_show_the_error_and_no_rows(client, buys):
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse(URL), {"date_from": "2026-12-07", "date_to": "2026-12-01"})
    assert response.status_code == 200
    assert response.context["rows"] is None
    assert "The end date is before the start date." in text(response)


def test_htmx_filter_returns_the_region_only(client, buys):
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse(URL), RANGE, **HX_REGION)
    assert response.status_code == 200
    page = text(response)
    assert page.lstrip().startswith("<div") or 'id="profit-region"' in page
    assert "<html" not in page
    assert 'data-testid="purchases-results"' in page


def test_query_count_does_not_grow_with_rows(client, buys):
    login_as(client, roles.SUPER_ADMIN)
    with CaptureQueriesContext(connection) as small:
        client.get(reverse(URL), RANGE)
    for number in range(5):
        variant = VariantFactory(sku=f"PU-X{number}")
        with freeze_time("2026-12-06 04:30:00"):
            inward(buys["pa"], variant, 1, "10.00")
    with CaptureQueriesContext(connection) as large:
        client.get(reverse(URL), RANGE)
    # The product filter lists every size (one query); the rows add none per row.
    assert len(large.captured_queries) <= len(small.captured_queries) + 1


# --------------------------------------------------------------------------- exports


def test_csv_export_has_the_filtered_rows(client, buys):
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse(URL), {**RANGE, "store": buys["pa"].pk, "export": "csv"})
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    assert 'filename="purchases-20261201-20261207.csv"' in response["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert rows[0][:3] == ["Date (IST)", "Store", "Product"]
    assert rows[1:] == [
        [
            "2026-12-02 10:00",
            "PUA",
            buys["oil"].product.name,
            buys["oil"].name,
            "PU-OIL",
            "10",
            "87.13",
            "871.30",
            "B-1",
            "Owner One",
        ]
    ]


def test_excel_export_opens_with_the_rows(client, buys):
    from openpyxl import load_workbook

    login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse(URL), {**RANGE, "export": "xlsx"})
    assert response.status_code == 200
    assert "spreadsheetml" in response["Content-Type"]
    sheet = load_workbook(io.BytesIO(response.content)).active
    values = [[cell.value for cell in row] for row in sheet.iter_rows()]
    assert values[0][0] == "Date (IST)"
    assert len(values) == 3
    assert {row[4] for row in values[1:]} == {"PU-OIL", "PU-CHIA"}


def test_export_refuses_too_many_rows(client, buys, monkeypatch):
    from apps.ops_console import purchases

    monkeypatch.setattr(purchases, "MAX_EXPORT_ROWS", 1)
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse(URL), {**RANGE, "export": "csv"})
    assert response["Content-Type"].startswith("text/html")
    assert "More than 1 rows" in text(response)
