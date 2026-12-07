"""Inventory services (07 §2.4, 08 §6.1). The only code that changes stock.

Rules:
- Every `on_hand` change locks the `StoreInventory` row (`select_for_update`) inside a transaction
  and writes one `StockMovement` with `on_hand_after`, so the ledger always sums to `on_hand`.
- Rows are created at zero (`ensure_inventory`); opening stock is an INWARD movement.
- Manual adjustments (admin, CSV) use INWARD, DAMAGE or AUDIT_ADJUSTMENT. SALE/RETURN/TRANSFER
  are written by the order and transfer flows (Phase 3+).
- `on_hand` can never drop below `reserved` (stock held by placed orders).
- Errors are `django.core.exceptions.ValidationError` with a field -> message dict, so the admin
  shows them on the form and the API renders `VALIDATION_ERROR`.
- `on_hand`/`reserved` writes happen only inside `stock_write()` (the model refuses them
  elsewhere, review #4). Quantities are bounded (`MAX_QUANTITY`, `MAX_ON_HAND`).
- Catalog caches for the store are invalidated after commit by the `StoreInventory` post-save
  signal (`apps.catalog.apps`), only when what the catalog publishes changes (stock status,
  orderable quantity, units left, availability switch, price override). Every write here goes
  through `save()`/`create()`. A future `update()`/`bulk_*` path must call
  `apps.catalog.cache.invalidate_store_on_commit()`.

Purchase price at inward (ADR 0005 §8, 08 §10): an INWARD may carry the purchase price per unit
(excl. GST, `unit_cost`) and the supplier bill number (`bill_no`). The movement stores both, and
the price becomes the size's cost from that moment (`catalog.costs.record_inward_cost`, a
`VariantCost` row of source INWARD) in the same transaction, so orders placed later snapshot it.
A price at or above the selling price is allowed; the returned movement's `cost_warning` says so.
Every returned INWARD movement has `cost_warning` ("" when none). `purchase_history` lists the
priced inward rows for owners.

Permission and store-scope checks belong to the caller (admin/ops views): use
`can_adjust_stock(user, store)` before calling these.
"""

import csv
import io
import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.catalog.costs import (
    MSG_NO_PERMISSION,
    can_view_costs,
    cost_at,
    costs_at,
    parse_unit_cost,
    record_inward_cost,
)
from apps.catalog.models import ProductVariant
from apps.inventory.models import MovementType, StockMovement, StoreInventory, stock_write
from apps.stores.models import DarkStore

logger = logging.getLogger(__name__)

MANUAL_TYPES = frozenset({MovementType.INWARD, MovementType.DAMAGE, MovementType.AUDIT_ADJUSTMENT})
MAX_REASON = 255
# Bounds (review #5): a typo such as 10000000000 is a form error, never a database error (500).
MAX_QUANTITY = 1_000_000  # one adjustment, one CSV line, or one audit count
MAX_ON_HAND = 100_000_000  # far below the integer column's limit
MSG_TOO_LARGE = f"At most {MAX_QUANTITY:,} units at a time."
MAX_BILL_NO = 64
MSG_PRICE_ONLY_INWARD = "A purchase price and bill number are only for inward stock."


def ensure_inventory(store: DarkStore, variant: ProductVariant) -> StoreInventory:
    """The (store, variant) row, created at zero stock if missing. Does not lock."""
    inventory, _ = StoreInventory.objects.get_or_create(store=store, variant=variant)
    return inventory


def _lock(store: DarkStore, variant: ProductVariant) -> StoreInventory:
    ensure_inventory(store, variant)
    inventory = StoreInventory.objects.select_for_update().get(store=store, variant=variant)
    inventory.variant = variant  # already loaded: the catalog cache signal reads it
    return inventory


def _is_quantity(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_manual(delta: int, movement_type: str, reason: str, *, bounded: bool = True) -> None:
    if movement_type not in MANUAL_TYPES:
        raise ValidationError({"type": "Use inward, damage or audit correction."})
    if not _is_quantity(delta):
        raise ValidationError({"delta": "The quantity must be a whole number."})
    if delta == 0:
        raise ValidationError({"delta": "The quantity cannot be zero."})
    if bounded and abs(delta) > MAX_QUANTITY:
        raise ValidationError({"delta": MSG_TOO_LARGE})
    if movement_type == MovementType.INWARD and delta < 0:
        raise ValidationError({"delta": "Inward stock must be a positive quantity."})
    if movement_type == MovementType.DAMAGE and delta > 0:
        raise ValidationError({"delta": "Damage must be a negative quantity."})
    if not reason.strip():
        raise ValidationError({"reason": "Give a reason for the adjustment."})
    if len(reason) > MAX_REASON:
        raise ValidationError({"reason": f"At most {MAX_REASON} characters."})


# ADR 0005 (08 §10): movements whose cost is snapshotted (stock losses and audit corrections).
COSTED_MOVEMENTS = frozenset({MovementType.DAMAGE, MovementType.AUDIT_ADJUSTMENT})


def loss_cost(variant_id: int, movement_type: str):
    """The variant's cost now for a DAMAGE / AUDIT_ADJUSTMENT row, else None (no lookup)."""
    if movement_type not in COSTED_MOVEMENTS:
        return None
    return cost_at(variant_id, timezone.now())


def parse_purchase_price(value) -> Decimal | None:
    """An optional purchase price: None/empty = not given, else `catalog.costs.parse_unit_cost`
    (above 0, at most 2 decimals, at most MAX_UNIT_COST)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, Decimal):
        value = format(value, "f")
    return parse_unit_cost(value)


def clean_bill_no(value) -> str:
    text = str(value or "").strip()
    if len(text) > MAX_BILL_NO:
        raise ValidationError(f"The bill number can have at most {MAX_BILL_NO} characters.")
    return text


def _apply(
    inventory: StoreInventory,
    delta: int,
    movement_type: str,
    reason: str,
    actor,
    *,
    purchase_price: Decimal | None = None,
    bill_no: str = "",
):
    new_on_hand = inventory.on_hand + delta
    if new_on_hand < inventory.reserved:
        raise ValidationError(
            {
                "delta": (
                    f"Only {inventory.available} units are free ({inventory.reserved} are held "
                    "by orders); on hand cannot go below that."
                )
            }
        )
    if new_on_hand > MAX_ON_HAND:
        raise ValidationError({"delta": f"On hand cannot exceed {MAX_ON_HAND:,} units."})
    inventory.on_hand = new_on_hand
    with stock_write():
        inventory.save(update_fields=["on_hand", "updated_at"])
    movement = StockMovement.objects.create(
        store_id=inventory.store_id,
        variant_id=inventory.variant_id,
        delta=delta,
        type=movement_type,
        reason=reason.strip(),
        created_by=actor if getattr(actor, "is_authenticated", False) else None,
        on_hand_after=new_on_hand,
        unit_cost=(
            purchase_price
            if movement_type == MovementType.INWARD
            else loss_cost(inventory.variant_id, movement_type)
        ),
        bill_no=bill_no if movement_type == MovementType.INWARD else "",
    )
    movement.cost_warning = ""
    if movement_type == MovementType.INWARD and purchase_price is not None:
        _, movement.cost_warning = record_inward_cost(
            actor, inventory.variant, purchase_price, store=inventory.store, bill_no=bill_no
        )
    if inventory.available < inventory.low_stock_threshold:
        from apps.inventory.tasks import low_stock_alert

        store_id, variant_id = inventory.store_id, inventory.variant_id
        transaction.on_commit(lambda: low_stock_alert.delay(store_id, variant_id))
    return movement


def adjust_stock(
    *,
    store: DarkStore,
    variant: ProductVariant,
    delta: int,
    movement_type: str,
    reason: str,
    actor=None,
    unit_cost=None,
    bill_no: str = "",
) -> StockMovement:
    """Change `on_hand` by `delta` (INWARD > 0, DAMAGE < 0, AUDIT_ADJUSTMENT either way).
    INWARD only: optional `unit_cost` (purchase price per unit, excl. GST) and `bill_no`; a price
    becomes the size's cost from now (module docstring). Check `movement.cost_warning`."""
    _check_manual(delta, movement_type, reason)
    try:
        price = parse_purchase_price(unit_cost)
    except ValidationError as exc:
        raise ValidationError({"unit_cost": exc.messages}) from exc
    try:
        bill_no = clean_bill_no(bill_no)
    except ValidationError as exc:
        raise ValidationError({"bill_no": exc.messages}) from exc
    if movement_type != MovementType.INWARD and (price is not None or bill_no):
        raise ValidationError({"unit_cost": MSG_PRICE_ONLY_INWARD})
    with transaction.atomic():
        return _apply(
            _lock(store, variant),
            delta,
            movement_type,
            reason,
            actor,
            purchase_price=price,
            bill_no=bill_no,
        )


def set_counted_stock(
    *, store: DarkStore, variant: ProductVariant, counted: int, reason: str, actor=None
) -> StockMovement | None:
    """Audit count: set `on_hand` to `counted` with an AUDIT_ADJUSTMENT. None if unchanged."""
    if not _is_quantity(counted):
        raise ValidationError({"counted": "The count must be a whole number."})
    if counted < 0:
        raise ValidationError({"counted": "The count cannot be negative."})
    if counted > MAX_QUANTITY:
        raise ValidationError({"counted": MSG_TOO_LARGE})
    if not reason.strip():
        raise ValidationError({"reason": "Give a reason for the adjustment."})
    with transaction.atomic():
        inventory = _lock(store, variant)
        delta = counted - inventory.on_hand
        if delta == 0:
            return None
        # The count itself is bounded above; the correction may be any size.
        _check_manual(delta, MovementType.AUDIT_ADJUSTMENT, reason, bounded=False)
        return _apply(inventory, delta, MovementType.AUDIT_ADJUSTMENT, reason, actor)


@dataclass(frozen=True, slots=True)
class InwardRow:
    """One CSV line: the variant's SKU (or SAP item code), a positive quantity and, optionally,
    the purchase price per unit (excl. GST; Decimal or text, None/"" = not given) and the
    supplier bill number ("" = the batch's `bill_no`)."""

    sku: str
    quantity: int
    unit_cost: Decimal | str | None = None
    bill_no: str = ""


def apply_inward_batch(
    *,
    store: DarkStore,
    rows: Iterable[InwardRow],
    reason: str,
    actor=None,
    unit_costs: dict[int, Decimal | str] | None = None,
    bill_no: str = "",
) -> list[StockMovement]:
    """Bulk inward (CSV, D-17): all rows or none. Unknown SKUs, bad quantities and bad prices are
    reported together as `{"rows": ["line 3: unknown SKU ...", ...]}` (1-based data lines).
    A line's purchase price is its `unit_cost`, else `unit_costs[variant_id]`; its bill number is
    its `bill_no`, else the batch's. Each priced line becomes the size's cost from now (the same
    size twice: the later line wins). Movements come back in variant-id order, each with
    `cost_warning`."""
    rows = list(rows)
    unit_costs = unit_costs or {}
    if not rows:
        raise ValidationError({"rows": ["The file has no rows."]})
    if not reason.strip():
        raise ValidationError({"reason": "Give a reason for the adjustment."})
    try:
        bill_no = clean_bill_no(bill_no)
    except ValidationError as exc:
        raise ValidationError({"bill_no": exc.messages}) from exc
    codes = {row.sku.strip() for row in rows}
    # SKU first: a SAP item code only matches a code that is no variant's SKU (review #5).
    variants = {v.sap_item_code: v for v in ProductVariant.objects.filter(sap_item_code__in=codes)}
    variants.update({v.sku: v for v in ProductVariant.objects.filter(sku__in=codes)})
    errors = []
    prices: dict[int, Decimal | None] = {}
    bills: dict[int, str] = {}
    for line, row in enumerate(rows, start=1):
        variant = variants.get(row.sku.strip())
        if variant is None:
            errors.append(f"line {line}: unknown SKU {row.sku.strip()!r}.")
            continue
        if not _is_quantity(row.quantity) or row.quantity <= 0:
            errors.append(f"line {line}: the quantity must be a whole number above 0.")
            continue
        if row.quantity > MAX_QUANTITY:
            errors.append(f"line {line}: {MSG_TOO_LARGE}")
            continue
        given = row.unit_cost
        if given is None or (isinstance(given, str) and not given.strip()):
            given = unit_costs.get(variant.pk)
        try:
            prices[line] = parse_purchase_price(given)
            bills[line] = clean_bill_no(row.bill_no) or bill_no
        except ValidationError as exc:
            errors.append(f"line {line}: {exc.messages[0]}")
    if errors:
        raise ValidationError({"rows": errors})
    with transaction.atomic():
        # Lock in variant-id order (deadlock-free, like reservations); the sort is stable, so a
        # size's lines keep their file order.
        ordered = sorted(
            enumerate(rows, start=1), key=lambda item: variants[item[1].sku.strip()].pk
        )
        return [
            _apply(
                _lock(store, variants[row.sku.strip()]),
                row.quantity,
                MovementType.INWARD,
                reason,
                actor,
                purchase_price=prices[line],
                bill_no=bills[line],
            )
            for line, row in ordered
        ]


INWARD_COLUMNS = ("sku", "quantity", "unit_cost", "bill_no")
INWARD_REQUIRED = ("sku", "quantity")
MAX_INWARD_CSV_ROWS = 5000
MSG_INWARD_HEADER = (
    "The first row must name the columns: sku,quantity and, optionally, unit_cost,bill_no."
)


def parse_inward_csv(text: str, *, max_rows: int = MAX_INWARD_CSV_ROWS) -> list[InwardRow]:
    """Inward CSV text -> rows (checked again by `apply_inward_batch`). Columns
    `sku,quantity[,unit_cost[,bill_no]]`: a header row (any cell `sku`) may name them in any
    order (`sku` and `quantity` required, unknown or repeated names refused); without one the
    values are read in that order. An empty `unit_cost` / `bill_no` = not given. Line N in
    messages is the Nth data line, as the service counts. Raises `ValidationError` with a list
    of messages."""
    try:
        lines = list(csv.reader(io.StringIO(text.lstrip("﻿").strip("\r\n"))))
    except csv.Error as exc:
        raise ValidationError("The file could not be read as CSV.") from exc
    lines = [cells for cells in lines if any(cell.strip() for cell in cells)]
    columns = list(INWARD_COLUMNS)
    named = False
    if lines and "sku" in (cell.strip().lower() for cell in lines[0]):
        columns = [cell.strip().lower() for cell in lines[0]]
        unknown = [name for name in columns if name not in INWARD_COLUMNS]
        missing = [name for name in INWARD_REQUIRED if name not in columns]
        if unknown or missing or len(set(columns)) != len(columns):
            raise ValidationError(MSG_INWARD_HEADER)
        lines, named = lines[1:], True
    if not lines:
        raise ValidationError("The file has no rows.")
    if len(lines) > max_rows:
        raise ValidationError(f"At most {max_rows} rows per file; split it into several files.")
    rows, errors = [], []
    for number, cells in enumerate(lines, start=1):
        if named and len(cells) != len(columns):
            errors.append(f"line {number}: expected {len(columns)} values, found {len(cells)}.")
            continue
        if not named and not 2 <= len(cells) <= len(INWARD_COLUMNS):
            errors.append(
                f"line {number}: expected 2 to 4 values (sku,quantity,unit_cost,bill_no), "
                f"found {len(cells)}."
            )
            continue
        values = dict(zip(columns, (cell.strip() for cell in cells), strict=False))
        sku, quantity = values["sku"], values["quantity"]
        if not sku:
            errors.append(f"line {number}: the SKU is empty.")
            continue
        if not re.fullmatch(r"[0-9]+", quantity, re.ASCII):
            errors.append(f"line {number}: the quantity must be a whole number above 0.")
            continue
        try:
            price = parse_purchase_price(values.get("unit_cost", ""))
            bill = clean_bill_no(values.get("bill_no", ""))
        except ValidationError as exc:
            errors.append(f"line {number}: {exc.messages[0]}")
            continue
        rows.append(InwardRow(sku=sku, quantity=int(quantity), unit_cost=price, bill_no=bill))
    if errors:
        raise ValidationError(errors)
    return rows


def inward_rows_to_csv(rows: Iterable[InwardRow]) -> str:
    """The rows back as CSV with the full header (for a preview -> confirm round trip)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(INWARD_COLUMNS)
    for row in rows:
        price = parse_purchase_price(row.unit_cost)
        writer.writerow([row.sku, row.quantity, "" if price is None else price, row.bill_no])
    return buffer.getvalue()


# --------------------------------------------------------------------------- purchase history


def _ist_start(value: date | datetime) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.combine(value, time.min, tzinfo=ZoneInfo(settings.STORE_TIME_ZONE))


def purchase_history(user, *, store=None, variant=None, date_from=None, date_to=None):
    """ADR 0005 §8: the INWARD movements that carry a purchase price, newest first, in the
    stores the user may see. Owners only (the cost-view permission, like `cost_history`), else
    `PermissionDenied`. `store` / `variant`: a model or an id. `date_from` / `date_to`: IST days
    (both inclusive) or aware datetimes (`date_to` exclusive then)."""
    from apps.stores.services import stores_for

    if not can_view_costs(user):
        raise PermissionDenied(MSG_NO_PERMISSION)
    rows = StockMovement.objects.filter(
        type=MovementType.INWARD,
        unit_cost__isnull=False,
        store__in=stores_for(user),
    ).select_related("store", "variant", "variant__product", "created_by")
    if store is not None:
        rows = rows.filter(store=store)
    if variant is not None:
        rows = rows.filter(variant=variant)
    if date_from is not None:
        rows = rows.filter(created_at__gte=_ist_start(date_from))
    if date_to is not None:
        end = date_to if isinstance(date_to, datetime) else date_to + timedelta(days=1)
        rows = rows.filter(created_at__lt=_ist_start(end))
    return rows.order_by("-created_at", "-id")


def update_inventory_settings(
    inventory: StoreInventory,
    *,
    low_stock_threshold: int | None = None,
    rack_location: str | None = None,
) -> StoreInventory:
    """Non-stock fields a store manager may edit. Stock goes through `adjust_stock`."""
    fields = []
    if low_stock_threshold is not None:
        if low_stock_threshold < 0:
            raise ValidationError({"low_stock_threshold": "Cannot be negative."})
        inventory.low_stock_threshold = low_stock_threshold
        fields.append("low_stock_threshold")
    if rack_location is not None:
        inventory.rack_location = rack_location.strip()[:30]
        fields.append("rack_location")
    if fields:
        inventory.save(update_fields=[*fields, "updated_at"])
    return inventory


def set_availability(inventory: StoreInventory, *, is_available: bool) -> StoreInventory:
    """Manual kill switch: off shows the item as out of stock at this store."""
    if inventory.is_available != is_available:
        inventory.is_available = is_available
        inventory.save(update_fields=["is_available", "updated_at"])
    return inventory


def set_price_override(inventory: StoreInventory, price: Decimal | None) -> StoreInventory:
    """Store selling price instead of the variant's (Super Admin / Catalog Manager only).
    Must be above 0 and at most the variant's MRP; None removes it."""
    if price is not None:
        price = Decimal(price).quantize(Decimal("0.01"))
        if price <= 0:
            raise ValidationError({"price_override": "Must be above 0."})
        if price > inventory.variant.mrp:
            raise ValidationError(
                {"price_override": f"Cannot be above the MRP ({inventory.variant.mrp})."}
            )
    inventory.price_override = price
    inventory.save(update_fields=["price_override", "updated_at"])
    return inventory


# --------------------------------------------------------------------------- availability helpers


@dataclass(frozen=True, slots=True)
class Availability:
    """What the catalog publishes for one variant at one store (06 §2.4, DL-26)."""

    stock_status: str
    orderable_quantity: int
    units_left: int | None


def orderable_quantity(available: int, max_qty_per_order: int, min_qty_per_order: int) -> int:
    """08 §6.1: the units one order can take now, min(available, max per order), or 0 when that
    is below the variant's minimum per order (fewer than `min` units can never be sold)."""
    orderable = min(max(available, 0), max_qty_per_order)
    return orderable if orderable >= min_qty_per_order else 0


def availability(
    *,
    on_hand: int,
    reserved: int,
    is_available: bool,
    max_qty_per_order: int,
    min_qty_per_order: int,
    sellable: bool = True,
) -> Availability:
    """`orderable_quantity` = min(available, max per order), 0 (OUT_OF_STOCK) when that is below
    the minimum per order; LOW_STOCK when 1 <= available <= CATALOG_LOW_STOCK_UNITS (then
    `units_left` = available). Exact stock is never published."""
    from apps.catalog.choices import StockStatus

    available = max(on_hand - reserved, 0) if (is_available and sellable) else 0
    orderable = orderable_quantity(available, max_qty_per_order, min_qty_per_order)
    if orderable == 0:
        return Availability(StockStatus.OUT_OF_STOCK, 0, None)
    if available <= settings.CATALOG_LOW_STOCK_UNITS:
        return Availability(StockStatus.LOW_STOCK, orderable, available)
    return Availability(StockStatus.IN_STOCK, orderable, None)


def override_applies(price_override: Decimal | None, mrp: Decimal) -> bool:
    """A store override counts only when set, above 0 and at most the MRP. One left above the
    MRP (the MRP was cut after the override was set) is ignored, never sold above MRP."""
    return price_override is not None and Decimal(0) < price_override <= mrp


def effective_price(inventory: StoreInventory | None, variant: ProductVariant) -> Decimal:
    """The selling price at a store: the store override when it applies, else the variant's.
    Python twin of `apps.catalog.services.effective_price_expression` (the catalog's SQL);
    `cart.services.compute_bill()` uses this from Phase 3."""
    if inventory is not None and override_applies(inventory.price_override, variant.mrp):
        return inventory.price_override
    return variant.selling_price


def can_adjust_stock(user, store: DarkStore) -> bool:
    """05 §3: `inventory.adjust_stock` and (for store-scoped roles) access to this store."""
    from apps.stores.services import stores_for

    if not (user and user.is_active and user.has_perm("inventory.adjust_stock")):
        return False
    return stores_for(user).filter(pk=store.pk).exists()


# --------------------------------------------------------------------------- reservations (P3)


@dataclass(frozen=True, slots=True)
class ReservationLine:
    variant_id: int
    quantity: int
    max_qty_per_order: int
    min_qty_per_order: int = 1


def lock_available(store_id: int, variant_ids: Iterable[int]) -> dict[int, int]:
    """ADR 0002 (placement): lock the `StoreInventory` rows of `variant_ids` in variant-id order
    (the reservation lock order) and return the units free to reserve per variant (on hand -
    reserved; 0 when not available). The rows stay locked until the placement commits, so
    `reserve()` then sees the same stock. Inside the placement transaction only."""
    from django.db import connection

    if not connection.in_atomic_block:
        raise RuntimeError("Stock is locked only inside the order-placement transaction.")
    rows = (
        StoreInventory.objects.select_for_update()
        .filter(store_id=store_id, variant_id__in=sorted(set(variant_ids)))
        .order_by("variant_id")
    )
    return {row.variant_id: max(row.available, 0) if row.is_available else 0 for row in rows}


def reserve(order, store_id: int, lines: Iterable[ReservationLine], *, expires_at=None) -> None:
    """08 §6.1 (T1/T2): hold stock for an order's lines. Locks the `StoreInventory` rows in
    variant-id order (one order for every path, so two placements never deadlock), re-checks
    what is available under the lock, then adds to `reserved` and writes one `StockReservation`
    per line. Any line short of stock: 409 `STOCK_UNAVAILABLE` listing every short line with its
    `orderable_quantity`, and nothing is reserved. Must run inside the placement transaction."""
    from django.db import connection

    from apps.core.errors import ErrorCode
    from apps.core.exceptions import ApiError
    from apps.inventory.models import StockReservation

    if not connection.in_atomic_block:
        raise RuntimeError("Stock is reserved only inside the order-placement transaction.")
    lines = sorted(lines, key=lambda line: line.variant_id)
    rows = {
        row.variant_id: row
        for row in StoreInventory.objects.select_for_update()
        .filter(store_id=store_id, variant_id__in=[line.variant_id for line in lines])
        .order_by("variant_id")
    }
    short = []
    for line in lines:
        row = rows.get(line.variant_id)
        available = max(row.available, 0) if row is not None and row.is_available else 0
        if line.quantity > available:
            short.append(
                {
                    "variant_id": line.variant_id,
                    "requested_quantity": line.quantity,
                    "orderable_quantity": orderable_quantity(
                        available, line.max_qty_per_order, line.min_qty_per_order
                    ),
                }
            )
    if short:
        raise ApiError(ErrorCode.STOCK_UNAVAILABLE, details={"items": short})
    with stock_write():
        for line in lines:
            row = rows[line.variant_id]
            row.reserved += line.quantity
            row.save(update_fields=["reserved", "updated_at"])
    StockReservation.objects.bulk_create(
        StockReservation(
            order=order,
            store_id=store_id,
            variant_id=line.variant_id,
            quantity=line.quantity,
            expires_at=expires_at,
        )
        for line in lines
    )


def release_reservations(order) -> int:
    """08 §6.1: payment failed / cancelled before pickup. Gives the order's ACTIVE reservations
    back (`reserved -= quantity`, rows locked in variant-id order) and marks them RELEASED.
    Idempotent: returns how many were released (0 the second time)."""
    from apps.inventory.models import ReservationStatus, StockReservation

    with transaction.atomic():
        active = list(
            StockReservation.objects.select_for_update()
            .filter(order=order, status=ReservationStatus.ACTIVE)
            .order_by("variant_id")
        )
        if not active:
            return 0
        rows = {
            row.variant_id: row
            for row in StoreInventory.objects.select_for_update()
            .filter(store_id=active[0].store_id, variant_id__in=[r.variant_id for r in active])
            .order_by("variant_id")
        }
        with stock_write():
            for reservation in active:
                row = rows[reservation.variant_id]
                row.reserved = max(row.reserved - reservation.quantity, 0)
                row.save(update_fields=["reserved", "updated_at"])
        StockReservation.objects.filter(pk__in=[r.pk for r in active]).update(
            status=ReservationStatus.RELEASED
        )
        return len(active)


def clear_reservation_expiry(order) -> int:
    """08 T3: the payment is captured, so the reservation no longer expires (it stays ACTIVE
    until pickup commits it, T9)."""
    from apps.inventory.models import ReservationStatus, StockReservation

    return StockReservation.objects.filter(order=order, status=ReservationStatus.ACTIVE).update(
        expires_at=None
    )


def release_units(order, variant_id: int, quantity: int) -> int:
    """08 §6.1 / T8a: `quantity` units of one line were found unavailable before packing ended.
    Gives them back (`reserved -= quantity`) and shrinks the line's ACTIVE reservation (RELEASED
    when nothing is left). Locks the reservation, then the stock row. Returns the units
    released (never more than still reserved for the line)."""
    from apps.inventory.models import ReservationStatus, StockReservation

    if quantity <= 0:
        return 0
    with transaction.atomic():
        reservation = (
            StockReservation.objects.select_for_update()
            .filter(order=order, variant_id=variant_id, status=ReservationStatus.ACTIVE)
            .first()
        )
        if reservation is None:
            return 0
        units = min(quantity, reservation.quantity)
        row = StoreInventory.objects.select_for_update().get(
            store_id=reservation.store_id, variant_id=variant_id
        )
        with stock_write():
            row.reserved = max(row.reserved - units, 0)
            row.save(update_fields=["reserved", "updated_at"])
        reservation.quantity -= units
        if reservation.quantity == 0:
            reservation.quantity = units  # keep the row's history; the status says it ended
            reservation.status = ReservationStatus.RELEASED
        reservation.save(update_fields=["quantity", "status", "updated_at"])
        return units


# ----------------------------------------------------------------------- pickup and returns (P5)


def commit_reservations(order, actor=None, *, reason: str = "") -> int:
    """08 T9 / §6.1 "Picked up" (and T15, a no-rider order completed at the store): for every
    ACTIVE reservation of the order, `on_hand -= qty` and `reserved -= qty` with a
    `StockMovement(SALE)` linked to the order; the reservation becomes COMMITTED. Rows are locked
    in variant-id order. Idempotent (0 the second time). Must run inside the pickup (or
    completion) transaction (the order row is locked by the caller). `reason` is the movement's
    text (default: picked up)."""
    from django.db import connection

    from apps.inventory.models import ReservationStatus, StockReservation

    if not connection.in_atomic_block:
        raise RuntimeError("Stock is committed only inside the pickup transaction.")
    active = list(
        StockReservation.objects.select_for_update()
        .filter(order=order, status=ReservationStatus.ACTIVE)
        .order_by("variant_id")
    )
    if not active:
        return 0
    rows = {
        row.variant_id: row
        for row in StoreInventory.objects.select_for_update()
        .filter(store_id=active[0].store_id, variant_id__in=[r.variant_id for r in active])
        .order_by("variant_id")
    }
    reason = reason or f"Order {order.order_number} picked up"
    for reservation in active:
        row = rows[reservation.variant_id]
        quantity = reservation.quantity
        with stock_write():
            row.on_hand -= quantity
            row.reserved = max(row.reserved - quantity, 0)
            row.save(update_fields=["on_hand", "reserved", "updated_at"])
        StockMovement.objects.create(
            store_id=row.store_id,
            variant_id=row.variant_id,
            delta=-quantity,
            type=MovementType.SALE,
            reason=reason,
            created_by=actor if getattr(actor, "is_authenticated", False) else None,
            on_hand_after=row.on_hand,
            order=order,
        )
    StockReservation.objects.filter(pk__in=[r.pk for r in active]).update(
        status=ReservationStatus.COMMITTED
    )
    return len(active)


def receive_returned_units(order, returns: list[tuple[int, int, int]], actor=None) -> None:
    """08 T14 / §6.1: items of a failed delivery are back at the store. `returns` lists
    `(variant_id, good, damaged)` units. Good units: `on_hand += good`, `StockMovement(RETURN)`.
    Damaged units are recorded but never go back on the shelf: a RETURN of `damaged` followed
    by a DAMAGE of `-damaged` (net `on_hand` unchanged; the ledger refuses a zero-delta row).
    Rows are locked in variant-id order. The caller holds the order row lock."""
    returns = sorted((r for r in returns if r[1] or r[2]), key=lambda r: r[0])
    if not returns:
        return
    rows = {
        row.variant_id: row
        for row in StoreInventory.objects.select_for_update()
        .filter(store_id=order.store_id, variant_id__in=[r[0] for r in returns])
        .order_by("variant_id")
    }
    reason = f"Order {order.order_number} returned"
    created_by = actor if getattr(actor, "is_authenticated", False) else None
    # ADR 0005: the damaged units' costs, one lookup for every variant.
    damaged_costs = costs_at((r[0] for r in returns if r[2]), timezone.now())
    for variant_id, good, damaged in returns:
        row = rows[variant_id]  # committed at T9, so the row exists
        for delta, kind in ((good + damaged, MovementType.RETURN), (-damaged, MovementType.DAMAGE)):
            if not delta:
                continue
            with stock_write():
                row.on_hand += delta
                row.save(update_fields=["on_hand", "updated_at"])
            StockMovement.objects.create(
                store_id=row.store_id,
                variant_id=variant_id,
                delta=delta,
                type=kind,
                reason=reason if kind == MovementType.RETURN else f"{reason}: damaged",
                created_by=created_by,
                on_hand_after=row.on_hand,
                order=order,
                unit_cost=damaged_costs.get(variant_id) if kind == MovementType.DAMAGE else None,
            )
