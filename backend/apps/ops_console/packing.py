"""Store packing console (05 §1.3, returns excepted): read-only queries. Nothing here writes;
the buttons go through `order_actions`.

- One store per screen. The store is looked up inside `stores_for(user)` (another store is a
  404), and every order inside that store's queryset (another store's order is a 404 too).
- Queues: New (PLACED, countdown to the acceptance SLA), Accepted, Packing (pick list), Packed
  (waiting for the rider). Each queue shows its oldest `QUEUE_LIMIT` orders and its count.
- Pick list lines: product, variant, SKU, the units **to pack** (`line.to_pack`: ordered less
  marked unavailable, a units count for display, PC-04), the rack location of the store's stock
  row (`StoreInventory.rack_location`, when set). Lines with nothing left to pack go last.
- "Can't supply" (T8a, PC-03): each line carries `to_pack` and `would_empty` for the dialog
  (units only; no money is computed here). The dialog posts the line's new **total**.
- Tickets past their deadline (LATE) come first in each queue, then the rest oldest first
  (PC-06).
- The printed slip (05 §1.3 "Print") has two parts: the bag label (order number, the
  4-character pickup code, a QR code of that code, the item count) and the order bill (store
  header, payment, bill to / deliver to, items, the bill summary, remarks). The bill's customer
  block follows the packing console's PII rule (`attach_bill`, `pii.address_lines`): full roles
  see the full phone and address, limited roles the masked phone and the locality. Every amount
  is the order's stored value (`compute_bill()` at placement, T8a after); nothing is added up.
- Each ticket on screen shows the delivery address (`pii.address_lines`, with the order page's
  full/limited rule: limited roles see receiver, masked phone and locality) and the remarks
  (`pii.visible_order_note`); full-PII roles also get an "Open in Google Maps" link to the pin.
  A store pickup (SELF store sale) order shows "Store pickup" instead; an app order the store
  delivers itself ("no rider", SELF with a real address, 08 §2.2) keeps its address. No extra
  queries: the fields are on the order row already loaded.
- Free cartons (ADR 0002): free lines are packed like paid ones (they are in the pick list,
  need a tick, and count in the item count, which says how many are free). They carry a FREE
  badge with their source and ₹0. "Can't supply" on a free line never cancels the order: the
  backend counts paid units only (`store_ops.mark_item_unavailable`), so `would_empty` does too.
"""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from django.db.models import OuterRef, Prefetch, Subquery
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.inventory.models import StoreInventory
from apps.ops_console import sla, status
from apps.ops_console.board import CANCELLABLE_STATUSES, units_subquery
from apps.ops_console.dates import DISPLAY_TZ
from apps.ops_console.money import inr
from apps.ops_console.params import text_param_or_404
from apps.ops_console.pii import address_lines, customer_label, visible_order_note
from apps.ops_console.scoping import visible_stores
from apps.orders.choices import (
    Fulfilment,
    OrderStatus,
    PaymentMethod,
    PaymentStatus,
    StorePaymentMode,
)
from apps.orders.models import Order, OrderItem

QUEUE_LIMIT = 30
GOOGLE_MAPS_SEARCH = "https://www.google.com/maps/search/?api=1&query={lat},{lng}"

QUEUES = (
    (OrderStatus.PLACED, "New orders"),
    (OrderStatus.ACCEPTED, "Accepted: to pack"),
    (OrderStatus.PACKING, "Packing"),
    (OrderStatus.PACKED, "Packed: waiting for the rider"),
)
QUEUE_STATUSES = tuple(code for code, _ in QUEUES)
# 08 T8a: items can be marked unavailable while ACCEPTED or PACKING (before PACKED).
ADJUSTABLE_STATUSES = frozenset({OrderStatus.ACCEPTED, OrderStatus.PACKING})
PRINTABLE_STATUSES = frozenset({OrderStatus.PACKING, OrderStatus.PACKED})


def store_for(user, code: str):
    """The user's store with this code, or 404 (never fetch, then check). A NUL byte in the URL
    is a 404 too (PostgreSQL refuses it in a query; P8 audit m2)."""
    return get_object_or_404(visible_stores(user), code=text_param_or_404(code))


def store_delivers(order) -> bool:
    """08 §2.2 "no rider" on an order with a delivery address (an app order switched to SELF):
    the store takes it to the customer. A store sale (picked up at the store) is SELF too, but
    its address is the store's own ("Store pickup")."""
    if order.fulfilment != Fulfilment.SELF:
        return False
    from apps.orders.services import STORE_PICKUP_LABEL

    snapshot = order.address_snapshot or {}
    return bool(snapshot) and snapshot.get("custom_label") != STORE_PICKUP_LABEL


def store_orders(store):
    return Order.objects.filter(store=store)


def order_for(store, order_id: int, statuses=QUEUE_STATUSES) -> Order:
    return get_object_or_404(store_orders(store).filter(status__in=statuses), pk=order_id)


def lines_queryset(store):
    rack = StoreInventory.objects.filter(store=store, variant=OuterRef("variant_id")).values(
        "rack_location"
    )[:1]
    return (
        OrderItem.objects.annotate(rack=Subquery(rack))
        .only(
            "id",
            "order_id",
            "variant_id",
            "product_name",
            "variant_name",
            "sku",
            "quantity",
            "quantity_unavailable",
            "is_free",
            "free_source",
            "selling_price",
            "line_total",
        )
        .order_by("rack", "product_name", "id")
    )


def free_units(lines) -> int:
    """Free cartons still to pack (ADR 0002), from the prepared lines (units, not money)."""
    return sum(line.to_pack for line in lines if line.is_free)


@dataclass
class Ticket:
    order: Order
    timer: sla.Timer
    units: int
    lines: list[OrderItem]
    adjustable: bool
    cancellable: bool
    printable: bool
    # Set by `attach_delivery` (they depend on the viewer's PII rule).
    address: list[str] = field(default_factory=list)
    map_url: str = ""
    note: str = ""

    @property
    def pick_ids(self) -> list[str]:
        """Lines with units left to pick (fully unavailable lines need no tick). Free cartons
        are picked and ticked too."""
        return [str(line.pk) for line in self.lines if line.to_pack > 0]

    @property
    def free_units(self) -> int:
        return free_units(self.lines)

    @property
    def cod(self) -> bool:
        return self.order.rider_collects_cash

    @property
    def store_delivers(self) -> bool:
        """No rider: the store delivers this app order itself (08 §2.2)."""
        return store_delivers(self.order)

    @property
    def no_rider_possible(self) -> bool:
        """The order could still go without a rider (the view adds the user's permission)."""
        from apps.ops_console.order_actions import no_rider_possible

        return no_rider_possible(self.order)

    @property
    def late(self) -> bool:
        return self.timer.breached


@dataclass
class Queue:
    code: str
    title: str
    count: int = 0
    tickets: list[Ticket] = field(default_factory=list)

    @property
    def hidden(self) -> int:
        return max(self.count - len(self.tickets), 0)

    @property
    def late_count(self) -> int:
        return sum(ticket.late for ticket in self.tickets)


@dataclass
class Console:
    store: object
    queues: list[Queue]
    generated_at: datetime

    @property
    def new_order_ids(self) -> list[int]:
        return [ticket.order.pk for ticket in self.queues[0].tickets]

    @property
    def new_count(self) -> int:
        return self.queues[0].count

    @property
    def oldest_new(self) -> Ticket | None:
        """The New ticket with the earliest acceptance deadline (the banner counts it down)."""
        tickets = [t for t in self.queues[0].tickets if t.timer.deadline is not None]
        return min(tickets, key=lambda t: t.timer.deadline) if tickets else None


def prepare_lines(lines: list[OrderItem]) -> list[OrderItem]:
    """Display fields per line (units only, design/screens/ops/cant-supply-dialog.md §5):
    `to_pack` (units still to pack), `not_in_order` (nothing left to pack) and
    `would_empty` (every other paid line is fully unavailable, so removing all of this line's
    units cancels the order; free cartons never keep an order alone and a free line never
    cancels it, as in `store_ops.mark_item_unavailable`), and `key` (the SKU, plus the free
    source on a free line: a variant can have a paid line and free lines). Lines with nothing
    to pack go last."""
    for line in lines:
        line.to_pack = line.quantity - line.quantity_unavailable
        line.not_in_order = line.to_pack <= 0
        line.key = f"{line.sku}-free-{line.free_source.lower()}" if line.is_free else line.sku
        line.free_label = (
            status.badge_for(status.FREE_SOURCE, line.free_source).label if line.is_free else ""
        )
    for line in lines:
        line.would_empty = not line.is_free and all(
            other.not_in_order for other in lines if other.pk != line.pk and not other.is_free
        )
    return sorted(lines, key=lambda line: line.not_in_order)


def build(store, now: datetime | None = None, limit: int = QUEUE_LIMIT) -> Console:
    """Four queries in all: counts, orders (ranked per queue), their lines (with rack)."""
    from django.db.models import Count, F, Window
    from django.db.models.functions import RowNumber

    now = now or timezone.now()
    base = store_orders(store).filter(status__in=QUEUE_STATUSES)
    counts = dict(
        base.order_by()
        .values_list("status")
        .annotate(total=Count("pk"))
        .values_list("status", "total")
    )
    orders = (
        base.annotate(
            units=units_subquery(),
            rank=Window(
                RowNumber(),
                partition_by=[F("status")],
                order_by=[F("placed_at").asc(nulls_last=True), F("created_at").asc()],
            ),
        )
        .filter(rank__lte=limit)
        .prefetch_related(Prefetch("items", queryset=lines_queryset(store), to_attr="lines"))
        .order_by("placed_at", "created_at", "pk")
    )
    by_status: dict[str, list[Ticket]] = {code: [] for code in QUEUE_STATUSES}
    for order in orders:
        by_status[order.status].append(
            Ticket(
                order=order,
                timer=sla.timer_for(order, now),
                units=order.units,
                lines=prepare_lines(order.lines),
                adjustable=order.status in ADJUSTABLE_STATUSES,
                cancellable=order.status in CANCELLABLE_STATUSES,
                printable=order.status in PRINTABLE_STATUSES,
            )
        )
    for tickets in by_status.values():
        tickets.sort(key=lambda ticket: not ticket.late)  # stable: LATE first, then oldest
    return Console(
        store=store,
        queues=[Queue(code, title, counts.get(code, 0), by_status[code]) for code, title in QUEUES],
        generated_at=now,
    )


def map_url(order) -> str:
    """A Google Maps search link to the order's pin (`delivery_location`, else the snapshot's
    lat/lng); "" when neither is there."""
    point = order.delivery_location
    if point is not None:
        lat, lng = point.y, point.x
    else:
        snapshot = order.address_snapshot if isinstance(order.address_snapshot, dict) else {}
        lat, lng = snapshot.get("lat"), snapshot.get("lng")
        if lat in (None, "") or lng in (None, ""):
            return ""
        try:
            lat, lng = float(lat), float(lng)
        except (TypeError, ValueError):
            return ""
    return GOOGLE_MAPS_SEARCH.format(lat=f"{lat:.6f}", lng=f"{lng:.6f}")


def attach_delivery(console: Console, *, full: bool) -> Console:
    """Fill each ticket's address, map link and remarks for this viewer (05 §3: limited roles get
    the limited address and no map link, since the pin is the exact address)."""
    for queue in console.queues:
        for ticket in queue.tickets:
            order = ticket.order
            ticket.note = visible_order_note(order, full=full)
            if order.fulfilment == Fulfilment.SELF and not store_delivers(order):
                continue
            ticket.address = address_lines(order.address_snapshot, full=full)
            ticket.map_url = map_url(order) if full else ""
    return console


def slip(store, order_id: int) -> Order | None:
    """The order for the printed slip / bag label (PACKING or PACKED), with its lines."""
    order = (
        store_orders(store)
        .filter(status__in=PRINTABLE_STATUSES)
        .annotate(units=units_subquery())
        .select_related("store", "user")
        .prefetch_related(Prefetch("items", queryset=lines_queryset(store), to_attr="lines"))
        .filter(pk=order_id)
        .first()
    )
    if order is not None:
        order.lines = prepare_lines(order.lines)
        order.lines_not_in_order = sum(line.not_in_order for line in order.lines)
        order.free_units = free_units(order.lines)
    return order


# The bill summary rows (08 §6.2), in the app's order: (field, label, is a deduction).
BILL_ROWS = (
    ("mrp_total", "MRP total", False),
    ("product_discount", "Product discount", True),
    ("coupon_discount", "Coupon discount", True),
    ("delivery_fee", "Delivery fee", False),
    ("small_cart_fee", "Small cart fee", False),
    ("handling_fee", "Handling fee", False),
    ("tip", "Tip", False),
)


STORE_PAID_BY = {StorePaymentMode.CASH: "cash", StorePaymentMode.UPI: "UPI"}


@dataclass
class BillRow:
    key: str
    label: str
    amount: Decimal
    deduction: bool = False


@dataclass
class SlipBill:
    """What the printed bill shows for one viewer (display only)."""

    placed_at: str
    payment: str
    store_sale: bool
    customer: str = ""
    address: list[str] = field(default_factory=list)
    note: str = ""
    rows: list[BillRow] = field(default_factory=list)


def ist_datetime(moment: datetime | None) -> str:
    """ "17 Dec 2026, 14:30 IST" (a bill carries the year); "" for None."""
    if not moment:
        return ""
    local = timezone.localtime(moment, DISPLAY_TZ)
    return f"{local.day} {local:%b %Y, %H:%M} IST"


def payment_text(order) -> str:
    """How the order is paid, in staff words, from the stored method, status and amount:
    "Cash on delivery - collect ₹700.00", "Pay later - Payment pending", "Paid online", ..."""
    status_label = status.badge_for(status.ORDER_PAYMENT, order.payment_status).label
    if order.pay_later:
        if order.payment_status == PaymentStatus.COD_COLLECTED:
            return "Pay later - Paid"
        return f"Pay later - {status_label}"
    if store_delivers(order):
        how = STORE_PAID_BY.get(order.store_payment_mode, "")
        if order.payment_status == PaymentStatus.COD_COLLECTED:
            return f"No rider - paid{f' ({how})' if how else ''}"
        return f"No rider - store delivers, collect {inr(order.grand_total)}"
    if order.fulfilment == Fulfilment.SELF:
        how = STORE_PAID_BY.get(order.store_payment_mode, "")
        if order.payment_status == PaymentStatus.COD_COLLECTED:
            return f"Store sale - paid at the store{f' ({how})' if how else ''}"
        return f"Store sale - pay {inr(order.grand_total)} at the store"
    if order.payment_method == PaymentMethod.ONLINE:
        if order.payment_status == PaymentStatus.PAID:
            return "Paid online"
        return f"Online payment - {status_label}"
    if order.payment_status == PaymentStatus.COD_PENDING:
        return f"Cash on delivery - collect {inr(order.grand_total)}"
    if order.payment_status == PaymentStatus.COD_COLLECTED:
        return "Cash on delivery - paid"
    return f"Cash on delivery - {status_label}"


def bill_rows(order) -> list[BillRow]:
    """The order's stored bill amounts, zero rows left out (the grand total is shown apart)."""
    rows = []
    for key, label, deduction in BILL_ROWS:
        amount = getattr(order, key)
        if not amount:
            continue
        if key == "coupon_discount" and order.coupon_code:
            label = f"{label} ({order.coupon_code})"
        rows.append(BillRow(key, label, amount, deduction))
    return rows


def attach_bill(order, *, full: bool):
    """Set `order.bill` for this viewer (05 §3: the packing console's full/limited rule)."""
    store_sale = order.fulfilment == Fulfilment.SELF and not store_delivers(order)
    order.bill = SlipBill(
        placed_at=ist_datetime(order.placed_at or order.created_at),
        payment=payment_text(order),
        store_sale=store_sale,
        customer=customer_label(order.user, full=full) if store_sale else "",
        address=[] if store_sale else address_lines(order.address_snapshot, full=full),
        note=visible_order_note(order, full=full),
        rows=bill_rows(order),
    )
    return order


def low_stock_count(store) -> int:
    """Stock alerts for the store switch area (05 §1.3): on-sale rows below their threshold,
    as the dashboard counts them (`selectors.stock_stats`)."""
    from apps.ops_console.selectors import stock_stats
    from apps.stores.models import DarkStore

    return stock_stats(DarkStore.objects.filter(pk=store.pk)).low
