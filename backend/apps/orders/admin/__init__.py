"""Orders admin (05 §2 "Orders"). Phase 3: **read-only** list and detail; the order actions
(cancel, refund, notes) arrive in Phase 4 and go through `orders.services.transition()` and the
refund services, never through this form.

- Who: `orders.view_order` (Super Admin, Ops, Store Manager, Store Staff, Support, Finance;
  DL-46). Nobody adds, edits or deletes an order here, superusers included.
- Store scoping: Store Manager / Store Staff see only their stores (`stores_for`); another
  store's order is a 404 (change and history pages) and never listed.
- Display methods never share a model field's name (Django would render the field instead).
- PII (05 §3 "Customers (PII)", `ops_console.pii`): roles with `accounts.view_customer` (Super
  Admin, Ops, Support) see the customer and delivery address in full and may search by phone.
  Everyone else (Store Manager, Store Staff, Finance) sees the name and a masked phone, the
  address locality only (no house, street, landmark or pin), no free-text note, and searches by
  order number or coupon code only. Free text written by the customer (delivery note, cancel
  note, timeline note) is hidden from them too. `str(user)` (the phone) is never rendered.
- Money is shown exactly as stored at placement (`compute_bill()` snapshot, 08 §6.2); nothing is
  added up here.
- Free cartons (ADR 0002): free lines carry a "Free: volume offer" / "Free: reward" badge and
  their stored ₹0 price. They are not part of the stored item total; the bill adds one row, the
  free cartons' MRP value from the backend (`orders.presenters.free_items_value`), shown only
  when the order has free cartons.
- Payments and refunds appear on the order only for roles that may view them
  (`payments.view_payment` / `payments.view_refund`). Gateway payloads are never shown.
- Phase 4 follow-up (QA BUG-0010): "Issue refund" (a detail action, `/<id>/refund/`) for
  `payments.issue_refund` (Super Admin, Finance; Support up to `SUPPORT_REFUND_LIMIT`). It shows
  the server's refundable amount, posts once (one-time token + `submit_once.js`) and calls
  `order_refunds.manual_refund` through `ops_console.order_actions`; refusals (role limit, cap,
  not paid online, state) are form errors.
- Manual orders (08 §2.2): the order shows how it is fulfilled ("Store sale / No rider" badge in
  the list and on the order), who placed it from the Ops Console and how a store sale was paid.
  "Complete order" (T15, a detail action `/<id>/complete/`) appears only on a PACKED no-rider
  order for `orders.create_staff_order` (Super Admin, Ops, Store Manager own stores); it asks
  how the customer paid (Cash / UPI at the store) and calls `orders.services.complete_self_order`
  through `ops_console.order_actions`.
- Promised delivery time (08 §8, 2026-12-07): shown in IST with the date ("Promised delivery").
  "Change delivery time" (a detail action `/<id>/delivery-time/`) appears before rider pickup
  (PLACED to PACKED) for the roles that may accept (05 §3 packing console,
  `orders.process_order`), own stores only; quick buttons move the time, the save calls
  `orders.store_ops.set_eta` through `ops_console.order_actions` and its refusals are form errors.
- QA BUG-0011: CSV / Excel export (django-import-export, the project's formula-escaping
  formats) of the store-scoped, filtered list. Roles without full PII get the masked phone and
  no address. Money is written as plain numbers ("300.00"); Excel cells are text because of the
  known XLSX type gap (xfail in apps/catalog/tests/test_admin_import_export.py).

Package layout (a pure split of the former `admin.py`): `common` (constants, PII helpers),
`filters`, `resources` (export), `inlines`, `actions` (detail actions mixin) and
`order_admin` (`OrderAdmin`, registered on import).
"""

from apps.orders.admin.actions import OrderDetailActionsMixin
from apps.orders.admin.common import (
    BASIC_SEARCH,
    BILL_ROWS,
    ETA_CHANGEABLE,
    ETA_SHIFTS,
    FREE_VALUE_LABEL,
    FULL_SEARCH,
    HIDDEN_NOTE,
    NOT_PAID_YET,
    customer_text,
    with_pii_flag,
)
from apps.orders.admin.filters import CustomerFilter, OrderDateFilter
from apps.orders.admin.inlines import (
    OrderItemInline,
    PaymentInline,
    ReadOnlyInline,
    RefundInline,
    StatusHistoryInline,
)
from apps.orders.admin.order_admin import OrderAdmin
from apps.orders.admin.resources import OrderResource

__all__ = [
    "BASIC_SEARCH",
    "BILL_ROWS",
    "ETA_CHANGEABLE",
    "ETA_SHIFTS",
    "FREE_VALUE_LABEL",
    "FULL_SEARCH",
    "HIDDEN_NOTE",
    "NOT_PAID_YET",
    "CustomerFilter",
    "OrderAdmin",
    "OrderDateFilter",
    "OrderDetailActionsMixin",
    "OrderItemInline",
    "OrderResource",
    "PaymentInline",
    "ReadOnlyInline",
    "RefundInline",
    "StatusHistoryInline",
    "customer_text",
    "with_pii_flag",
]
