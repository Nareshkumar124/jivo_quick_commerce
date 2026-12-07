"""09 §1 (T-perf): the rider's current task, history, earnings and cash ledger cost the same
number of queries with 1 delivered order as with 5 (no N+1 on the remote ~10 ms/query DB)."""

import datetime

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.cms.services import get_app_config
from apps.delivery.tests.test_task_flow import Flow

pytestmark = pytest.mark.django_db

CURRENT = "/api/v1/rider/tasks/current/"
HISTORY = "/api/v1/rider/tasks/history/"
LEDGER = "/api/v1/rider/cash/ledger/"
PAYOUTS = "/api/v1/rider/payouts/"
ME = "/api/v1/rider/me/"


def queries(call) -> int:
    with CaptureQueriesContext(connection) as ctx:
        call()
    return len(ctx)


def test_rider_lists_do_not_grow(
    shop, place, make_rider, rider_client, store_steps, django_assert_max_num_queries
):
    get_app_config()  # the app-guard config is cached separately
    rider = make_rider()
    client = rider_client(rider)
    today = timezone.localdate().isoformat()
    week_ago = (timezone.localdate() - datetime.timedelta(days=7)).isoformat()
    earnings_url = f"/api/v1/rider/earnings/?from={week_ago}&to={today}"

    def get(url):
        def call():
            response = client.get(url)
            assert response.status_code == 200, response.content
            return response.json()

        return call

    def run(lines, *, measure_current=None):
        order = place("COD", lines)
        store_steps.accept(order)
        flow = Flow(order, rider, client, store_steps)
        flow.to_customer()
        if measure_current is not None:
            measure_current(flow)
        response = flow.deliver()
        assert response.status_code == 200, response.json()
        return flow

    counts = {}

    def first_current(flow):
        get(CURRENT)()
        counts["current"] = queries(get(CURRENT))

    first = run([(shop.chia, 1)], measure_current=first_current)
    detail = f"{HISTORY}{first.task_id}/"
    urls = {"history": HISTORY, "detail": detail, "earnings": earnings_url, "ledger": LEDGER,
            "payouts": PAYOUTS, "me": ME}  # fmt: skip
    for name, url in urls.items():
        get(url)()
        counts[name] = queries(get(url))

    def later_current(flow):
        with django_assert_max_num_queries(counts["current"]):
            body = get(CURRENT)()
        assert body is not None

    for i in range(4):
        last = run(
            [(shop.canola_1l, 1), (shop.chia, 1), (shop.flax, 1)],
            measure_current=later_current if i == 3 else None,
        )
    urls["detail"] = f"{HISTORY}{last.task_id}/"
    for name, url in urls.items():
        with django_assert_max_num_queries(counts[name]):
            body = get(url)()
        if name == "history":
            assert len(body["results"]) == 5
        if name == "ledger":
            assert len(body["results"]) >= 5
