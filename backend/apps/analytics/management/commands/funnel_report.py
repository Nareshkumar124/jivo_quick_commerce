"""Print the customer funnel from app events (2026-12-24).

    uv run python manage.py funnel_report --days 7 [--store CODE]

Per IST day: distinct devices at each step (app_open -> ... -> order_placed), then a total over
the whole period (distinct devices over all days, so not the sum of the rows), order failures by
`error_code` and not-served locations. Read-only.
"""

from django.core.management.base import BaseCommand, CommandError

from apps.analytics import services

# Short column titles, in FUNNEL_STEPS order.
TITLES = {
    "app_open": "open",
    "home_view": "home",
    "product_view": "product",
    "add_to_cart": "add",
    "cart_view": "cart",
    "checkout_view": "checkout",
    "address_saved": "address",
    "place_order_tap": "place",
    "order_placed": "ordered",
}


class Command(BaseCommand):
    help = "Customer funnel per IST day: distinct devices per step, order failures, not served."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=7, help="Last N IST days (default 7).")
        parser.add_argument("--store", default=None, help="Only events of this store code.")

    def handle(self, *args, **options):
        days = options["days"]
        if days < 1 or days > 366:
            raise CommandError("--days must be between 1 and 366.")
        store = options["store"]
        if store:
            from apps.stores.models import DarkStore

            if not DarkStore.objects.filter(code=store).exists():
                raise CommandError(f"No store with code {store!r}.")
        report = services.funnel_report(days, store_code=store)
        out = self.stdout

        scope = f"store {store}" if store else "all stores"
        out.write(f"Funnel, last {days} IST day(s), {scope} (distinct devices per step)")
        titles = [TITLES.get(step, step) for step in report.steps]
        widths = [max(len(title), 7) for title in titles]
        header = f"{'day':<10}  " + "  ".join(
            f"{t:>{w}}" for t, w in zip(titles, widths, strict=True)
        )
        out.write(header)
        out.write("-" * len(header))
        for day in report.days:
            counts = report.by_day.get(day, {})
            cells = "  ".join(
                f"{counts.get(step, 0):>{w}}" for step, w in zip(report.steps, widths, strict=True)
            )
            out.write(f"{day.isoformat():<10}  {cells}")
        out.write("-" * len(header))
        cells = "  ".join(
            f"{report.totals.get(step, 0):>{w}}"
            for step, w in zip(report.steps, widths, strict=True)
        )
        out.write(f"{'total':<10}  {cells}")
        first = report.totals.get(report.steps[0], 0)
        last = report.totals.get(report.steps[-1], 0)
        if first:
            out.write(f"Conversion {report.steps[0]} -> {report.steps[-1]}: {last / first:.1%}")

        out.write("")
        out.write("order_failed by error_code (events):")
        if report.order_failed_by_code:
            for code, count in report.order_failed_by_code.items():
                out.write(f"  {code:<32} {count}")
        else:
            out.write("  (none)")
        out.write(
            f"serviceability_fail: {report.serviceability_fail_events} event(s), "
            f"{report.serviceability_fail_devices} device(s)"
        )
