"""Product cost (ADR 0005, 08 §10): what one unit of a size costs Jivo, excluding GST, the same
for every store. Owners only. The admin / Ops Console calls only these functions.

Reads (no permission check: internal, used by order placement, stock and the P&L):
- `cost_at(variant_id, at) -> Decimal | None`: the cost at a moment (latest `effective_from`
  at or before it; a tie: the newest row).
- `costs_at(variant_ids, at) -> dict[int, Decimal]`: the same for many variants, one query.
- `snapshot_unit_costs(items, at)`: sets `unit_cost` on unsaved order lines (paid and free).
- `CostBook(variant_ids)`: the whole history of some variants, for looking up many times.
- `last_purchase_prices(variant_ids) -> dict[int, Decimal]`: the latest inward purchase price
  of each size (else its cost now), to pre-fill the inward form. Store staff who do inward may
  call it (it returns only numbers for the form); history and reports stay owner-only.

Purchase price at inward (ADR 0005 §8): `apps.inventory.services` writes a `VariantCost` (source
INWARD) through `record_inward_cost` when an inward line carries a purchase price.

Owner functions (check the permissions, else `PermissionDenied`):
- `can_view_costs(user)` / `can_manage_costs(user)`.
- `cost_history(user, variant_id=None)`: the rows, newest first.
- `current_costs(user) -> dict[int, Decimal]`: every variant's cost now.
- `set_variant_cost(user, variant_id, unit_cost, *, effective_from=None, note="")`.
- `import_costs_csv(user, content, *, dry_run=False) -> CostImportResult`: CSV
  `sku,unit_cost,effective_from` (header row; `sku` may be a SAP item code; `effective_from`
  an IST date YYYY-MM-DD = from the start of that day, or empty = now). All rows or none: any
  error saves nothing. Every row gets a line in the report; warnings (a cost at or above the
  selling price) do not block.

Every write is audited (`catalog.cost_set` / `catalog.cost_import`).
"""

import csv
import io
import re
from bisect import bisect_right
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import CostSource, ProductVariant, VariantCost

VIEW_COSTS = "catalog.view_variantcost"
MANAGE_COSTS = "catalog.add_variantcost"
MAX_UNIT_COST = Decimal("1000000.00")
MAX_IMPORT_ROWS = 5000
MAX_NOTE = 200
COST_PATTERN = re.compile(r"[0-9]+(\.[0-9]{1,2})?", re.ASCII)
DECIMALS_PATTERN = re.compile(r"[0-9]+\.[0-9]{3,}", re.ASCII)
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", re.ASCII)
MSG_NO_PERMISSION = "You do not have permission to see or change product costs."
COLUMNS = ("sku", "unit_cost", "effective_from")


# --------------------------------------------------------------------------- lookups


def cost_at(variant_id: int, at: datetime) -> Decimal | None:
    row = (
        VariantCost.objects.filter(variant_id=variant_id, effective_from__lte=at)
        .order_by("-effective_from", "-id")
        .values_list("unit_cost", flat=True)
        .first()
    )
    return row


def costs_at(variant_ids: Iterable[int], at: datetime) -> dict[int, Decimal]:
    ids = sorted(set(variant_ids))
    if not ids:
        return {}
    rows = (
        VariantCost.objects.filter(variant_id__in=ids, effective_from__lte=at)
        .order_by("variant_id", "-effective_from", "-id")
        .distinct("variant_id")
        .values_list("variant_id", "unit_cost")
    )
    return dict(rows)


def snapshot_unit_costs(items: Iterable, at: datetime) -> None:
    """08 §10: each unsaved line (anything with `variant_id` and `unit_cost`) gets the cost of
    its variant at `at`, or None ("cost missing")."""
    items = list(items)
    found = costs_at((item.variant_id for item in items), at)
    for item in items:
        item.unit_cost = found.get(item.variant_id)


def last_purchase_prices(variant_ids: Iterable[int]) -> dict[int, Decimal]:
    """ADR 0005 §8: per variant, the purchase price of its newest INWARD movement that had one
    (any store: the cost is the same everywhere), else its cost now. Sizes with neither are
    left out. Two queries at most."""
    from apps.inventory.models import MovementType, StockMovement

    ids = sorted(set(variant_ids))
    if not ids:
        return {}
    found = dict(
        StockMovement.objects.filter(
            variant_id__in=ids, type=MovementType.INWARD, unit_cost__isnull=False
        )
        .order_by("variant_id", "-created_at", "-id")
        .distinct("variant_id")
        .values_list("variant_id", "unit_cost")
    )
    missing = [pk for pk in ids if pk not in found]
    if missing:
        found.update(costs_at(missing, timezone.now()))
    return found


class CostBook:
    """The cost history of some variants, loaded once (one query), for many lookups."""

    def __init__(self, variant_ids: Iterable[int]) -> None:
        self._times: dict[int, list[datetime]] = {}
        self._costs: dict[int, list[Decimal]] = {}
        ids = sorted(set(variant_ids))
        if not ids:
            return
        rows = VariantCost.objects.filter(variant_id__in=ids).order_by(
            "variant_id", "effective_from", "id"
        )
        for variant_id, effective_from, unit_cost in rows.values_list(
            "variant_id", "effective_from", "unit_cost"
        ):
            self._times.setdefault(variant_id, []).append(effective_from)
            self._costs.setdefault(variant_id, []).append(unit_cost)

    def at(self, variant_id: int, when: datetime | None) -> Decimal | None:
        times = self._times.get(variant_id)
        if not times or when is None:
            return None
        index = bisect_right(times, when)  # equal times: the last (newest id) row wins
        return self._costs[variant_id][index - 1] if index else None


# --------------------------------------------------------------------------- permissions


def _is_staff(user) -> bool:
    return bool(user and user.is_authenticated and user.is_active and user.is_staff)


def can_view_costs(user) -> bool:
    return _is_staff(user) and user.has_perm(VIEW_COSTS)


def can_manage_costs(user) -> bool:
    return _is_staff(user) and user.has_perm(MANAGE_COSTS) and user.has_perm(VIEW_COSTS)


def _require(allowed: bool) -> None:
    if not allowed:
        raise PermissionDenied(MSG_NO_PERMISSION)


# --------------------------------------------------------------------------- owner reads


def cost_history(user, variant_id: int | None = None):
    _require(can_view_costs(user))
    rows = VariantCost.objects.select_related("variant", "variant__product", "created_by")
    if variant_id is not None:
        rows = rows.filter(variant_id=variant_id)
    return rows.order_by("variant_id", "-effective_from", "-id")


def current_costs(user, at: datetime | None = None) -> dict[int, Decimal]:
    _require(can_view_costs(user))
    return costs_at(ProductVariant.objects.values_list("pk", flat=True), at or timezone.now())


# --------------------------------------------------------------------------- writes


def _ist() -> ZoneInfo:
    return ZoneInfo(settings.STORE_TIME_ZONE)


def parse_unit_cost(value) -> Decimal:
    """A cost in rupees: plain ASCII digits with at most 2 decimals (thousands commas allowed;
    no sign, exponent or non-ASCII digits), above 0, at most MAX_UNIT_COST."""
    text = str(value).strip().replace(",", "")
    if not COST_PATTERN.fullmatch(text):
        if DECIMALS_PATTERN.fullmatch(text):
            raise ValidationError("Use at most 2 decimals.")
        raise ValidationError("Enter the cost as a number, e.g. 112.50.")
    amount = Decimal(text)
    if amount <= 0:
        raise ValidationError("The cost must be above 0.")
    if amount > MAX_UNIT_COST:
        raise ValidationError(f"The cost must be at most {MAX_UNIT_COST}.")
    return amount.quantize(Decimal("0.01"))


def parse_effective_from(value) -> datetime | None:
    """An IST date (YYYY-MM-DD, from the start of that day) or empty (None = now)."""
    if isinstance(value, datetime):
        if timezone.is_naive(value):
            raise ValidationError("The start time needs a time zone.")
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=_ist())
    text = str(value or "").strip()
    if not text:
        return None
    try:
        if not DATE_PATTERN.fullmatch(text):
            raise ValueError(text)
        day = date.fromisoformat(text)
    except ValueError as exc:
        raise ValidationError("Write the date as YYYY-MM-DD, e.g. 2026-12-01.") from exc
    return datetime(day.year, day.month, day.day, tzinfo=_ist())


def _warning(variant: ProductVariant, unit_cost: Decimal) -> str:
    if unit_cost >= variant.selling_price:
        return (
            f"The cost {unit_cost} is not below the selling price {variant.selling_price} "
            "(GST inclusive)."
        )
    return ""


def set_variant_cost(
    user,
    variant_id: int,
    unit_cost,
    *,
    effective_from: datetime | date | str | None = None,
    note: str = "",
) -> VariantCost:
    """Add a cost row for one size (the old rows stay as history). `effective_from` defaults to
    now; a past one fills older orders that had no cost (08 §10), but never changes a snapshot."""
    from apps.core import audit

    _require(can_manage_costs(user))
    variant = ProductVariant.objects.filter(pk=variant_id).first()
    if variant is None:
        raise ValidationError({"variant": "Unknown product size."})
    try:
        amount = parse_unit_cost(unit_cost)
    except ValidationError as exc:
        raise ValidationError({"unit_cost": exc.messages}) from exc
    try:
        start = parse_effective_from(effective_from) or timezone.now()
    except ValidationError as exc:
        raise ValidationError({"effective_from": exc.messages}) from exc
    note = (note or "").strip()
    if len(note) > MAX_NOTE:
        raise ValidationError({"note": f"At most {MAX_NOTE} characters."})
    with transaction.atomic():
        row = VariantCost.objects.create(
            variant=variant,
            unit_cost=amount,
            effective_from=start,
            source=CostSource.MANUAL,
            note=note,
            created_by=user,
        )
        audit.record(
            user,
            "catalog.cost_set",
            variant,
            {"unit_cost": str(amount), "effective_from": start.isoformat(), "cost_id": row.pk},
        )
    return row


def record_inward_cost(actor, variant: ProductVariant, unit_cost: Decimal, *, store, bill_no=""):
    """ADR 0005 §8 (owner option A): an inward purchase price becomes the size's cost from now
    (a `VariantCost` row, source INWARD, note "Inward <store> bill <no>"), audited like
    `set_variant_cost`. No cost permission is needed: the caller checked the stock-inward
    permission and store. Runs in the caller's (stock) transaction. Returns `(row, warning)`;
    the warning (a price at or above the selling price) does not block."""
    from apps.core import audit

    now = timezone.now()
    note = f"Inward {store.code}" + (f" bill {bill_no}" if bill_no else "")
    row = VariantCost.objects.create(
        variant=variant,
        unit_cost=unit_cost,
        effective_from=now,
        source=CostSource.INWARD,
        note=note[:MAX_NOTE],
        created_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    audit.record(
        actor,
        "catalog.cost_set",
        variant,
        {
            "unit_cost": str(unit_cost),
            "effective_from": now.isoformat(),
            "cost_id": row.pk,
            "source": CostSource.INWARD,
            "store_id": store.pk,
        },
    )
    return row, _warning(variant, unit_cost)


@dataclass
class CostImportRow:
    line: int  # 1-based data line (the header is line 0)
    sku: str
    unit_cost: Decimal | None = None
    effective_from: datetime | None = None
    variant_id: int | None = None
    error: str = ""
    warning: str = ""

    @property
    def ok(self) -> bool:
        return not self.error


@dataclass
class CostImportResult:
    rows: list[CostImportRow] = field(default_factory=list)
    saved: int = 0
    dry_run: bool = False
    error: str = ""  # a file-level problem (no rows, bad header, too many rows)

    @property
    def ok(self) -> bool:
        return not self.error and all(row.ok for row in self.rows)

    @property
    def error_count(self) -> int:
        return sum(1 for row in self.rows if not row.ok)


def _read_rows(content: bytes | str) -> list[dict]:
    if isinstance(content, bytes):
        try:
            content = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValidationError("Save the file as CSV UTF-8.") from exc
    reader = csv.DictReader(io.StringIO(content.lstrip("﻿")))
    try:
        header = [name.strip().lower() for name in (reader.fieldnames or [])]
        if "sku" not in header or "unit_cost" not in header:
            raise ValidationError(f"The first row must name the columns: {', '.join(COLUMNS)}.")
        rows = []
        for raw in reader:
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items() if k}
            if any(row.values()):
                rows.append(row)
    except csv.Error as exc:  # e.g. a field over the csv module's size limit, a stray NUL
        raise ValidationError(
            f"The file could not be read as CSV (line {reader.line_num})."
        ) from exc
    return rows


def import_costs_csv(user, content: bytes | str, *, dry_run: bool = False) -> CostImportResult:
    """Check every row and, when all are fine and not `dry_run`, save them in one transaction
    (all or none). Returns the row-by-row report; never raises for row errors."""
    from apps.core import audit

    _require(can_manage_costs(user))
    result = CostImportResult(dry_run=dry_run)
    try:
        data = _read_rows(content)
    except ValidationError as exc:
        result.error = exc.messages[0]
        return result
    if not data:
        result.error = "The file has no rows."
        return result
    if len(data) > MAX_IMPORT_ROWS:
        result.error = f"At most {MAX_IMPORT_ROWS} rows per file."
        return result
    codes = {row.get("sku", "") for row in data}
    # SKU first: a SAP item code only matches a code that is no variant's SKU (like inward CSV).
    variants = {v.sap_item_code: v for v in ProductVariant.objects.filter(sap_item_code__in=codes)}
    variants.update({v.sku: v for v in ProductVariant.objects.filter(sku__in=codes)})
    now = timezone.now()
    seen: dict[tuple[int, datetime], int] = {}
    for line, raw in enumerate(data, start=1):
        row = CostImportRow(line=line, sku=raw.get("sku", ""))
        result.rows.append(row)
        variant = variants.get(row.sku)
        if not row.sku:
            row.error = "The SKU is empty."
            continue
        if variant is None:
            row.error = f"Unknown SKU {row.sku!r}."
            continue
        row.variant_id = variant.pk
        try:
            row.unit_cost = parse_unit_cost(raw.get("unit_cost", ""))
            row.effective_from = parse_effective_from(raw.get("effective_from", "")) or now
        except ValidationError as exc:
            row.error = exc.messages[0]
            continue
        key = (variant.pk, row.effective_from)
        if key in seen:
            row.error = f"Same SKU and start date as line {seen[key]}."
            continue
        seen[key] = line
        row.warning = _warning(variant, row.unit_cost)
    if not result.ok or dry_run:
        return result
    with transaction.atomic():
        VariantCost.objects.bulk_create(
            [
                VariantCost(
                    variant_id=row.variant_id,
                    unit_cost=row.unit_cost,
                    effective_from=row.effective_from,
                    source=CostSource.CSV,
                    created_by=user,
                )
                for row in result.rows
            ]
        )
        result.saved = len(result.rows)
        audit.record(
            user,
            "catalog.cost_import",
            ("catalog.variantcost", "csv"),
            {"rows": result.saved},
        )
    return result
