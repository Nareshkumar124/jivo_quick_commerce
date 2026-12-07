"""Profit & loss pages (ADR 0005, 08 §10, 05 §1.7): P&L, product margins, cost prices.

- Owners only (Super Admin and superusers): every other role gets 403 on every page and button
  (GET and POST), no sidebar link (Ops and admin sidebars), no profit report, no cost entry in
  the audit log; non-staff and signed-out visitors go to the login. Nothing changes for them.
- The pages show exactly the service's numbers (`apps.reports.pnl`), money as 2-decimal ₹,
  a loss in red, and plain warnings for missing costs and gateway fees.
- Cost prices: change through `catalog.costs.set_variant_cost`; CSV upload with a dry run
  first (`import_costs_csv(dry_run=True)`), then the confirmed import, all rows or none.
- The new cost fields (`OrderItem.unit_cost`, `StockMovement.unit_cost`, `Payment.gateway_fee`
  and `gateway_fee_tax`) never show on the existing admin pages of Ops, Store Manager, Finance.
"""

import html
import json
import uuid
from datetime import date, datetime
from decimal import Decimal
from urllib.parse import unquote
from zoneinfo import ZoneInfo

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from freezegun import freeze_time

from apps.accounts import roles
from apps.catalog import costs
from apps.catalog.models import CostSource, VariantCost
from apps.catalog.tests.factories import VariantFactory
from apps.core.models import AuditLog
from apps.inventory.models import MovementType, StockMovement
from apps.ops_console import navigation
from apps.ops_console.money import inr
from apps.ops_console.templatetags.ops import pct, signed_inr
from apps.ops_console.tests.helpers import (
    PRINCIPALS,
    ROLES,
    SUPERUSER,
    expected_status,
    login_as,
    login_with_stores,
    make_principal,
)
from apps.orders.choices import OrderStatus, PaymentMethod, PaymentStatus
from apps.orders.models import OrderItem
from apps.orders.tests.factories import OrderFactory
from apps.payments.models import Payment
from apps.reports import pnl
from apps.stores.tests.factories import DarkStoreFactory

pytestmark = pytest.mark.django_db

IST = ZoneInfo("Asia/Kolkata")
D = Decimal
OWNERS = frozenset({roles.SUPER_ADMIN, SUPERUSER})
OTHERS = [role for role in ROLES if role != roles.SUPER_ADMIN]
HX = {"HTTP_HX_REQUEST": "true"}
HX_REGION = {"HTTP_HX_REQUEST": "true", "HTTP_HX_TARGET": "profit-region"}
NOW = "2026-12-03 06:30:00"  # 12:00 IST
DAY1, DAY2 = date(2026, 12, 1), date(2026, 12, 2)
RANGE = {"date_from": "2026-12-01", "date_to": "2026-12-03"}
PROFIT_KEYS = ("pnl_summary", "pnl_monthly", "product_margin")
# Odd values that appear nowhere else on the pages, to prove they never leak.
LEAK_ITEM_COST = "77.31"
LEAK_FEE, LEAK_FEE_TAX = "9.87", "1.51"
LEAK_DAMAGE_COST = "66.29"
LEAK_RAW_FEE, LEAK_RAW_TAX = 70313, 10727  # Razorpay's raw `fee` / `tax` (paise)


@pytest.fixture(autouse=True)
def _frozen():
    with freeze_time(NOW):
        yield


def at(day: date, hour: int) -> datetime:
    return datetime(day.year, day.month, day.day, hour, tzinfo=IST)


def text(response) -> str:
    return html.unescape(response.content.decode())


def line(order, variant, quantity, price, *, cost=None, rate="5.00"):
    price = D(price)
    return OrderItem.objects.create(
        order=order,
        variant=variant,
        product=variant.product,
        product_name=variant.product.name,
        variant_name=variant.name,
        sku=variant.sku,
        gst_rate=D(rate),
        mrp=price,
        selling_price=price,
        quantity=quantity,
        quantity_unavailable=0,
        line_total=price * quantity,
        unit_cost=None if cost is None else D(cost),
    )


def pay(order, captured, *, fee=None, tax=None, raw=None):
    return Payment.objects.create(
        order=order,
        gateway="RAZORPAY",
        gateway_order_id=f"order_{uuid.uuid4().hex[:14]}",
        gateway_payment_id=f"pay_{uuid.uuid4().hex[:14]}",
        amount=order.grand_total,
        status="CAPTURED",
        captured_at=captured,
        gateway_fee=None if fee is None else D(fee),
        gateway_fee_tax=None if tax is None else D(tax),
        raw=raw or {},
    )


def delivered(store, when, total):
    return OrderFactory(
        store=store,
        status=OrderStatus.DELIVERED,
        delivered_at=when,
        placed_at=at(when.date(), when.hour - 1),
        payment_method=PaymentMethod.ONLINE,
        payment_status=PaymentStatus.PAID,
        mrp_total=D(total),
        item_total=D(total),
        product_discount=D("0.00"),
        grand_total=D(total),
        amount_paid=D(total),
    )


@pytest.fixture
def books():
    """Store PFA. Oil costs ₹100 (from 1 Nov), chia has no cost. Day 1: oil 2 x ₹210 (snapshot
    ₹100) + chia 1 x ₹105 (no cost), Razorpay fee known. Day 2: oil 1 x ₹210, fee not known."""
    store = DarkStoreFactory(code="PFA", name="Profit A")
    oil = VariantFactory(sku="PF-OIL", selling_price=D("210.00"), mrp=D("250.00"))
    chia = VariantFactory(sku="PF-CHIA", selling_price=D("105.00"), mrp=D("120.00"))
    VariantCost.objects.create(
        variant=oil, unit_cost=D("100.00"), effective_from=datetime(2026, 11, 1, tzinfo=IST)
    )
    o1 = delivered(store, at(DAY1, 10), "525.00")
    line(o1, oil, 2, "210.00", cost="100.00")
    line(o1, chia, 1, "105.00")
    pay(o1, at(DAY1, 9), fee="11.80", tax="1.80")
    o2 = delivered(store, at(DAY2, 11), "210.00")
    line(o2, oil, 1, "210.00", cost="100.00")
    pay(o2, at(DAY2, 10))
    return {"store": store, "oil": oil, "chia": chia, "orders": (o1, o2)}


def page_urls(variant_id: int) -> list[str]:
    return [
        reverse("ops:profit"),
        reverse("ops:profit-margins"),
        reverse("ops:costs"),
        reverse("ops:cost-history", args=[variant_id]),
        reverse("ops:cost-template"),
        reverse("ops:cost-import"),
    ]


# --------------------------------------------------------------------------- role matrix


@pytest.mark.parametrize("principal", PRINCIPALS)
def test_every_profit_page_is_for_owners_only(client, principal, books):
    login_as(client, principal)
    expected = expected_status(principal, OWNERS)
    for url in page_urls(books["oil"].pk):
        response = client.get(url)
        assert response.status_code == expected, url
        if expected == 403:
            assert response["X-Ops-Refused"] == "1"
            assert LEAK_ITEM_COST not in text(response)


@pytest.mark.parametrize("principal", OTHERS)
def test_htmx_requests_of_other_roles_are_refused(client, principal, books):
    login_as(client, principal)
    for url in (reverse("ops:profit"), reverse("ops:profit-margins")):
        response = client.get(url, {**RANGE}, **HX_REGION)
        assert response.status_code == 403


@pytest.mark.parametrize("principal", [*OTHERS, "non-staff", "anonymous"])
def test_other_roles_cannot_change_or_upload_costs(client, principal, books):
    login_as(client, principal)
    oil = books["oil"]
    before = VariantCost.objects.count()
    response = client.post(reverse("ops:cost-set", args=[oil.pk]), {"unit_cost": "1.00"}, **HX)
    assert response.status_code in (401, 403)
    upload = SimpleUploadedFile("c.csv", f"sku,unit_cost\n{oil.sku},1.00\n".encode())
    response = client.post(reverse("ops:cost-import"), {"step": "preview", "file": upload})
    assert response.status_code in (302, 403)
    response = client.post(
        reverse("ops:cost-import"),
        {"step": "confirm", "content": f"sku,unit_cost\n{oil.sku},1.00\n"},
    )
    assert response.status_code in (302, 403)
    assert VariantCost.objects.count() == before


@pytest.mark.parametrize("principal", [*ROLES, SUPERUSER])
def test_ops_sidebar_profit_group_only_for_owners(principal):
    sections = {
        section["title"]: [item["title"] for item in section["items"]]
        for section in navigation.visible_sections(make_principal(principal))
    }
    if principal in OWNERS:
        assert sections["Profit"] == [
            "Profit & loss",
            "Product margins",
            "Cost prices",
            "Purchase history",
        ]
    else:
        assert "Profit" not in sections


@pytest.mark.parametrize("principal", [roles.SUPER_ADMIN, roles.OPS, roles.FINANCE])
def test_admin_sidebar_profit_group_only_for_owners(client, principal):
    client.force_login(make_principal(principal))
    response = client.get(reverse("admin:index"))
    assert response.status_code == 200
    allowed = [
        item["title"]
        for group in response.context["sidebar_navigation"]
        if group["title"] == "Profit"
        for item in group["items"]
        if item["has_permission"]
    ]
    expected = ["Profit & loss", "Product margins", "Cost prices", "Purchase history"]
    assert allowed == (expected if principal == roles.SUPER_ADMIN else [])
    assert (reverse("ops:profit") in response.content.decode()) == (principal == roles.SUPER_ADMIN)


@pytest.mark.parametrize("principal", [*ROLES, SUPERUSER])
def test_profit_reports_listed_only_for_owners(client, principal, books):
    login_as(client, principal)
    response = client.get(reverse("ops:reports"))
    listed = response.status_code == 200 and any(
        f'data-report="{key}"' in response.content.decode() for key in PROFIT_KEYS
    )
    assert listed == (principal in OWNERS)
    for key in PROFIT_KEYS:
        response = client.get(reverse("ops:report", args=[key]), RANGE)
        assert response.status_code == (200 if principal in OWNERS else 403), key


# --------------------------------------------------------------------------- P&L page


def test_pnl_page_shows_the_services_numbers(client, books):
    user = login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse("ops:profit"), {**RANGE, "period": "day"})
    assert response.status_code == 200
    page = text(response)
    report = pnl.profit_and_loss(user, start=DAY1, end=date(2026, 12, 3), period="day")
    total = report.total
    for amount in (
        total.gross_sales,
        total.discounts,
        total.refunds,
        total.net_sales,
        total.missing_cost_sales,
        total.cogs,
        total.gross_profit,
        total.customer_fees,
        total.rider_pay,
        total.gateway_fees,
        total.stock_losses,
        total.net_profit,
    ):
        assert inr(amount) in page, amount
    assert f"({total.gross_margin_pct}% margin)" in page
    assert total.cogs == D("300.00")  # 3 oil x ₹100; chia has no cost
    # One row per day, each with the service's net profit.
    assert page.count('data-testid="pnl-row"') == len(report.rows) == 2
    for row in report.rows:
        assert inr(row.net_profit) in page
    assert "2 delivered orders" in page
    # The chart: one bar per day, the service's amounts.
    chart = response.context["chart"]
    assert chart["labels"] == ["01 Dec", "02 Dec"]
    assert chart["datasets"][1]["data"] == [str(row.net_profit) for row in report.rows]
    assert 'id="pnl-chart-data"' in page


def test_pnl_warns_about_missing_costs_and_fees(client, books):
    login_as(client, roles.SUPER_ADMIN)
    page = text(client.get(reverse("ops:profit"), RANGE))
    assert "1 order line has no cost price." in page
    assert "1 payment missing fee." in page
    assert 'data-testid="pnl-warning-missing-cost"' in page
    assert 'data-testid="pnl-warning-missing-fee"' in page
    assert reverse("ops:costs") in page


def test_pnl_without_missing_data_shows_no_warning(client, books):
    VariantCost.objects.create(
        variant=books["chia"],
        unit_cost=D("40.00"),
        effective_from=datetime(2026, 11, 1, tzinfo=IST),
    )
    Payment.objects.filter(gateway_fee__isnull=True).update(
        gateway_fee=D("2.36"), gateway_fee_tax=D("0.36")
    )
    login_as(client, roles.SUPER_ADMIN)
    page = text(client.get(reverse("ops:profit"), RANGE))
    assert "pnl-warning" not in page


def test_pnl_defaults_to_this_month_and_month_and_store_split(client, books):
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse("ops:profit"))
    form = response.context["form"]
    assert form.cleaned_data["date_from"] == DAY1
    assert form.cleaned_data["date_to"] == date(2026, 12, 3)
    assert response.context["report"].period == "day"
    response = client.get(
        reverse("ops:profit"),
        {**RANGE, "period": "month", "by_store": "on", "store": books["store"].pk},
    )
    report = response.context["report"]
    assert report.period == "month"
    assert report.by_store
    assert [(row.period, row.store) for row in report.rows] == [(DAY1, "PFA")]
    page = text(response)
    assert "Per month and store" in page
    assert "PFA" in page
    response = client.get(reverse("ops:profit"), {**RANGE, "period": "total"})
    assert response.context["chart"] is None


def test_pnl_bad_filters_show_the_error_and_no_numbers(client, books):
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(
        reverse("ops:profit"), {"date_from": "2026-12-03", "date_to": "2026-12-01"}
    )
    assert response.status_code == 200
    assert "The end date is before the start date." in text(response)
    assert response.context["report"] is None


def test_pnl_htmx_filter_returns_the_region_only(client, books):
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse("ops:profit"), RANGE, **HX_REGION)
    page = response.content.decode()
    assert response.status_code == 200
    assert page.lstrip().startswith('<div id="profit-region"')
    assert "<html" not in page
    assert "ops-sidebar" not in page


def test_a_loss_is_shown_in_red(client, books):
    login_as(client, roles.SUPER_ADMIN)
    # A big manual damage of oil (cost ₹100 each) turns day 3 into a loss.
    StockMovement.objects.create(
        store=books["store"],
        variant=books["oil"],
        delta=-20,
        type=MovementType.DAMAGE,
        reason="damaged",
        on_hand_after=0,
        unit_cost=D("100.00"),
    )
    response = client.get(reverse("ops:profit"), RANGE)
    page = response.content.decode()
    assert response.context["report"].rows[-1].net_profit < 0
    assert 'class="ops-tone-danger" data-negative="1">-₹' in page


def test_signed_inr_and_pct_filters():
    assert signed_inr(D("1234.50")) == "₹1,234.50"
    assert 'data-negative="1">-₹1,234.50</span>' in signed_inr(D("-1234.50"))
    assert signed_inr(None) == "-"
    assert pct(D("31.79")) == "31.79%"
    assert pct(None) == "-"


# --------------------------------------------------------------------------- margins


def test_margins_page_lowest_first_and_cost_missing_marked(client, books):
    user = login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse("ops:profit-margins"), RANGE)
    assert response.status_code == 200
    page = text(response)
    rows = pnl.product_margins(user, start=DAY1, end=date(2026, 12, 3))
    oil, chia = books["oil"], books["chia"]
    assert [row.variant_id for row in rows] == [oil.pk, chia.pk]
    assert page.index(f"margin-row-{oil.pk}") < page.index(f"margin-row-{chia.pk}")
    oil_row = rows[0]
    assert inr(oil_row.revenue) in page
    assert inr(oil_row.cost) in page
    assert f"{oil_row.margin_pct}%" in page
    assert 'data-testid="cost-missing"' in page
    assert "sold without a cost price" in page


def test_margins_split_by_store(client, books):
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse("ops:profit-margins"), {**RANGE, "by_store": "on"})
    page = text(response)
    assert f"margin-row-{books['oil'].pk}-PFA" in page


# --------------------------------------------------------------------------- cost prices


def test_costs_page_lists_sizes_with_cost_and_price(client, books):
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse("ops:costs"))
    assert response.status_code == 200
    page = text(response)
    oil, chia = books["oil"], books["chia"]
    assert f'data-testid="cost-{oil.pk}">₹100.00' in page
    assert "cost missing" in page.split(f'data-testid="cost-{chia.pk}"')[1][:200]
    assert "₹210.00" in page
    assert "₹105.00" in page
    assert f'data-testid="cost-form-{oil.pk}"' in page
    assert reverse("ops:cost-import") in page
    response = client.get(reverse("ops:costs"), {"q": "PF-CHIA"})
    assert f"cost-row-{chia.pk}" in text(response)
    assert f"cost-row-{oil.pk}" not in text(response)


def test_costs_page_query_count_does_not_grow_with_sizes(client, books):
    login_as(client, roles.SUPER_ADMIN)
    with CaptureQueriesContext(connection) as small:
        assert client.get(reverse("ops:costs")).status_code == 200
    for _ in range(12):
        VariantFactory()
    with CaptureQueriesContext(connection) as big:
        assert client.get(reverse("ops:costs")).status_code == 200
    assert len(big) == len(small)


def test_cost_change_saves_a_new_history_row(client, books):
    user = login_as(client, roles.SUPER_ADMIN)
    oil = books["oil"]
    response = client.post(
        reverse("ops:cost-set", args=[oil.pk]),
        {"unit_cost": "104.25", "effective_from": "2026-12-02", "note": "new supplier rate"},
        **HX,
    )
    assert response.status_code == 204
    trigger = json.loads(response["HX-Trigger"])
    assert "saved: ₹104.25 from 02 Dec 2026" in trigger["ops:toast"]["message"]
    assert trigger["ops:refresh"] is True
    row = VariantCost.objects.filter(variant=oil).order_by("-id").first()
    assert row.unit_cost == D("104.25")
    assert row.effective_from == datetime(2026, 12, 2, tzinfo=IST)
    assert row.source == CostSource.MANUAL
    assert row.note == "new supplier rate"
    assert row.created_by == user
    assert AuditLog.objects.filter(action="catalog.cost_set").exists()
    # The history page lists both rows, newest first.
    page = text(client.get(reverse("ops:cost-history", args=[oil.pk])))
    assert page.index("₹104.25") < page.index("₹100.00")
    assert "new supplier rate" in page


def test_cost_change_without_htmx_redirects_back(client, books):
    login_as(client, SUPERUSER)
    oil = books["oil"]
    back = reverse("ops:cost-history", args=[oil.pk])
    response = client.post(
        reverse("ops:cost-set", args=[oil.pk]), {"unit_cost": "99.00", "back": back}
    )
    assert response.status_code == 302
    assert response["Location"] == back
    response = client.post(
        reverse("ops:cost-set", args=[oil.pk]),
        {"unit_cost": "98.00", "back": "https://evil.example/"},
    )
    assert response["Location"] == reverse("ops:costs")


@pytest.mark.parametrize(
    ("value", "message"),
    [("0", "above 0"), ("abc", "as a number"), ("1.234", "at most 2 decimals")],
)
def test_bad_cost_is_refused_with_the_service_message(client, books, value, message):
    login_as(client, roles.SUPER_ADMIN)
    before = VariantCost.objects.count()
    response = client.post(
        reverse("ops:cost-set", args=[books["oil"].pk]), {"unit_cost": value}, **HX
    )
    assert response.status_code == 400
    assert message in unquote(response["X-Ops-Message"])
    assert VariantCost.objects.count() == before


def test_cost_change_for_unknown_size_is_404(client, books):
    login_as(client, roles.SUPER_ADMIN)
    response = client.post(reverse("ops:cost-set", args=[999999]), {"unit_cost": "1"}, **HX)
    assert response.status_code == 404
    assert client.get(reverse("ops:cost-history", args=[999999])).status_code == 404


# --------------------------------------------------------------------------- CSV


def upload(content: str, name: str = "costs.csv"):
    return SimpleUploadedFile(name, content.encode("utf-8"), content_type="text/csv")


def test_csv_dry_run_then_confirmed_import(client, books):
    login_as(client, roles.SUPER_ADMIN)
    oil, chia = books["oil"], books["chia"]
    content = f"sku,unit_cost,effective_from\n{oil.sku},101.50,2026-12-01\n{chia.sku},40,\n"
    before = VariantCost.objects.count()
    response = client.post(reverse("ops:cost-import"), {"step": "preview", "file": upload(content)})
    assert response.status_code == 200
    page = text(response)
    assert "All 2 rows are fine." in page
    assert 'data-testid="cost-confirm-form"' in page
    assert VariantCost.objects.count() == before  # a dry run saves nothing
    assert response.context["content"] == content
    response = client.post(reverse("ops:cost-import"), {"step": "confirm", "content": content})
    assert response.status_code == 302
    assert response["Location"] == reverse("ops:costs")
    saved = VariantCost.objects.filter(source=CostSource.CSV)
    assert saved.count() == 2 == VariantCost.objects.count() - before
    assert set(saved.values_list("unit_cost", flat=True)) == {D("101.50"), D("40.00")}
    assert AuditLog.objects.filter(action="catalog.cost_import").exists()


def test_csv_with_errors_saves_nothing_and_offers_no_import(client, books):
    login_as(client, roles.SUPER_ADMIN)
    content = f"sku,unit_cost,effective_from\n{books['oil'].sku},50,\nNOPE-1,10,\n"
    before = VariantCost.objects.count()
    response = client.post(reverse("ops:cost-import"), {"step": "preview", "file": upload(content)})
    page = text(response)
    assert "1 row with errors. Nothing was saved." in page
    assert "Unknown SKU 'NOPE-1'." in page
    assert 'data-testid="cost-confirm-form"' not in page
    # Posting the text directly still goes through the service's check: nothing saved.
    response = client.post(reverse("ops:cost-import"), {"step": "confirm", "content": content})
    assert response.status_code == 400
    assert VariantCost.objects.count() == before


def test_csv_warning_does_not_block(client, books):
    login_as(client, roles.SUPER_ADMIN)
    content = f"sku,unit_cost\n{books['chia'].sku},500\n"
    page = text(
        client.post(reverse("ops:cost-import"), {"step": "preview", "file": upload(content)})
    )
    assert 'data-testid="row-warning"' in page
    assert "is not below the selling price" in page
    assert 'data-testid="cost-confirm-form"' in page


def test_csv_file_errors(client, books):
    login_as(client, roles.SUPER_ADMIN)
    page = text(
        client.post(reverse("ops:cost-import"), {"step": "preview", "file": upload("a,b\n1,2\n")})
    )
    assert "The first row must name the columns" in page
    big = SimpleUploadedFile("big.csv", b"x" * (1024 * 1024 + 1), content_type="text/csv")
    response = client.post(reverse("ops:cost-import"), {"step": "preview", "file": big})
    assert response.status_code == 400
    assert "larger than 1 MB" in text(response)
    response = client.post(reverse("ops:cost-import"), {"step": "confirm", "content": ""})
    assert response.status_code == 302


def test_csv_template_lists_every_active_size(client, books):
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse("ops:cost-template"))
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    assert "cost-prices-template.csv" in response["Content-Disposition"]
    body = response.content.decode("utf-8-sig").splitlines()
    assert body[0] == "sku,unit_cost,effective_from,product,size"
    assert any(row.startswith("PF-OIL,,,") for row in body[1:])
    assert "100.00" not in response.content.decode("utf-8-sig")  # no cost data in it


# --------------------------------------------------------------------------- no leaks


@pytest.fixture
def leak_data(books):
    store = books["store"]
    order = books["orders"][0]
    OrderItem.objects.filter(order=order).update(unit_cost=D(LEAK_ITEM_COST))
    payment = pay(
        order,
        at(DAY1, 9),
        fee=LEAK_FEE,
        tax=LEAK_FEE_TAX,
        raw={"id": "pay_leak", "fee": LEAK_RAW_FEE, "tax": LEAK_RAW_TAX, "status": "captured"},
    )
    movement = StockMovement.objects.create(
        store=store,
        variant=books["oil"],
        delta=-1,
        type=MovementType.DAMAGE,
        reason="damaged",
        on_hand_after=10,
        unit_cost=D(LEAK_DAMAGE_COST),
    )
    owner = make_principal(roles.SUPER_ADMIN)
    costs.set_variant_cost(owner, books["chia"].pk, "43.21", note="secret")
    return {"store": store, "order": order, "payment": payment, "movement": movement}


def assert_no_costs(response):
    page = text(response)
    leaks = (LEAK_ITEM_COST, LEAK_FEE, LEAK_FEE_TAX, LEAK_DAMAGE_COST, "43.21")
    for value in (*leaks, str(LEAK_RAW_FEE), str(LEAK_RAW_TAX)):
        assert value not in page, value
    for name in ("unit_cost", "gateway_fee", "variantcost", "cost_set"):
        assert name not in page, name


@pytest.mark.parametrize("principal", [roles.OPS, roles.STORE_MANAGER, roles.FINANCE])
def test_no_cost_field_on_existing_admin_pages(client, principal, leak_data):
    login_with_stores(client, principal, leak_data["store"])
    order, payment, movement = leak_data["order"], leak_data["payment"], leak_data["movement"]
    pages = [
        reverse("admin:orders_order_changelist"),
        reverse("admin:orders_order_change", args=[order.pk]),
        reverse("admin:payments_payment_changelist"),
        reverse("admin:payments_payment_change", args=[payment.pk]),
        reverse("admin:inventory_stockmovement_changelist"),
        reverse("admin:inventory_stockmovement_change", args=[movement.pk]),
        reverse("admin:catalog_productvariant_change", args=[order.items.first().variant_id]),
        reverse("ops:dashboard"),
    ]
    seen = 0
    for url in pages:
        response = client.get(url)
        assert response.status_code in (200, 403), url
        if response.status_code == 200:
            seen += 1
            assert_no_costs(response)
    assert seen >= 4  # order and stock pages at least


def test_finance_audit_log_hides_cost_entries_owners_see_them(client, leak_data):
    login_as(client, roles.FINANCE)
    response = client.get(reverse("admin:core_auditlog_changelist"))
    assert response.status_code == 200
    assert_no_costs(response)
    response = client.get(reverse("admin:core_auditlog_changelist"), {"action": "catalog.cost_set"})
    assert "43.21" not in text(response)
    login_as(client, roles.SUPER_ADMIN)
    response = client.get(reverse("admin:core_auditlog_changelist"))
    assert "catalog.cost_set" in text(response)


@pytest.mark.parametrize("principal", [*ROLES, SUPERUSER])
def test_variant_cost_admin_owners_only_and_read_only(client, principal, leak_data):
    login_as(client, principal)
    response = client.get(reverse("admin:catalog_variantcost_changelist"))
    assert response.status_code == (200 if principal in OWNERS else 403)
    if principal in OWNERS:
        assert "₹43.21" in text(response)
        assert client.get(reverse("admin:catalog_variantcost_add")).status_code == 403
        row = VariantCost.objects.first()
        response = client.post(
            reverse("admin:catalog_variantcost_change", args=[row.pk]), {"unit_cost": "1"}
        )
        assert response.status_code == 403


# --------------------------------------------------------------------------- CSRF, query counts


def test_cost_changes_need_the_csrf_token(books):
    from django.test import Client

    client = Client(enforce_csrf_checks=True)
    client.force_login(make_principal(roles.SUPER_ADMIN))
    oil = books["oil"]
    before = VariantCost.objects.count()
    content = f"sku,unit_cost\n{oil.sku},1.00\n"
    responses = [
        client.post(reverse("ops:cost-set", args=[oil.pk]), {"unit_cost": "1.00"}, **HX),
        client.post(reverse("ops:cost-set", args=[oil.pk]), {"unit_cost": "1.00"}),
        client.post(reverse("ops:cost-import"), {"step": "preview", "file": upload(content)}),
        client.post(reverse("ops:cost-import"), {"step": "confirm", "content": content}),
    ]
    assert [response.status_code for response in responses] == [403] * 4
    assert VariantCost.objects.count() == before


def more_orders(books, count: int) -> None:
    for index in range(count):
        order = delivered(books["store"], at(DAY1 if index % 2 else DAY2, 14), "315.00")
        line(order, books["oil"], 1, "210.00", cost="100.00")
        line(order, books["chia"], 1, "105.00")
        pay(order, at(DAY1, 13), fee="5.90", tax="0.90")


@pytest.mark.parametrize(
    ("url_name", "params"),
    [
        ("ops:profit", {**RANGE, "period": "day"}),
        ("ops:profit", {**RANGE, "period": "month", "by_store": "on"}),
        ("ops:profit-margins", {**RANGE, "by_store": "on"}),
    ],
)
def test_profit_pages_query_count_does_not_grow_with_orders(client, books, url_name, params):
    login_as(client, roles.SUPER_ADMIN)
    more_orders(books, 3)
    with CaptureQueriesContext(connection) as small:
        assert client.get(reverse(url_name), params).status_code == 200
    more_orders(books, 6)
    with CaptureQueriesContext(connection) as big:
        response = client.get(reverse(url_name), params)
        assert response.status_code == 200
    assert len(big) == len(small)
    if url_name == "ops:profit":
        assert response.context["report"].total.delivered_orders == 11
