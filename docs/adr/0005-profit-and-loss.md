# ADR 0005: Profit and loss (product cost, gateway fees, P&L report)

- **Status:** accepted (user decisions, 2026-12-05; brief `docs/plan/feature-profit-loss.md`).
- **Context:** the sales side is complete, but nothing stores what a product costs Jivo or what Razorpay keeps, so profit cannot be calculated. Owners want a P&L by day, month, store and product.

## Decisions
1. **Product cost per size, the same for every store.** New table `catalog.VariantCost`: `variant`, `unit_cost` (₹, excluding GST, > 0), `effective_from`, `created_by`, `source` (MANUAL / CSV), `note`, `created_at`. No store column. The rows are a **history**: a price change is a new row, never an edit. The cost at a time is the row with the latest `effective_from` at or before that time (a tie: the newest row). Rows are append-only (the model refuses updates and deletes); a mistake is corrected by a new row.
2. **Sources:** owners type a cost per size in the admin (`catalog.costs.set_variant_cost`) or upload a CSV (`sku,unit_cost,effective_from`; `catalog.costs.import_costs_csv`, all rows or none, with a row-by-row report). Jivo's cost sheet is not available yet (2026-12-05); P&L shows "cost missing" until it is.
3. **Snapshots** (like the price snapshot, 08 §6.2): `OrderItem.unit_cost` is set when the order is placed (T1, T2 and T2s), for paid lines **and free cartons**; null when the size has no cost then. `StockMovement.unit_cost` is set on DAMAGE and AUDIT_ADJUSTMENT movements. A snapshot is never changed later. Only when a snapshot is null does the P&L look the cost up in the history at the event time (so a cost entered later with an earlier `effective_from` fills the gap). Lines with no cost either way are **left out of the margin** and counted, never valued at 0.
4. **Gateway fee:** `Payment.gateway_fee` and `Payment.gateway_fee_tax` (₹; Razorpay's `fee`, which includes GST, and its `tax` part) are stored from the captured payment entity (webhook, expiry lookup, COD UPI QR credit; after a verify, `GET /payments/{id}` with a few short retries). Null for COD, old rows and the fake gateway.
5. **No store expenses:** no rent, salaries or power (user). The `StoreExpense` table of the first plan is dropped.
6. **Who sees it:** only owners. New permission `reports.view_profit` (P&L and margin reports), and the model permissions of `catalog.VariantCost` (cost prices). They belong to the **Super Admin** role only (through `SUPER_ADMIN_APPS`) and to Django superusers. No other role (Ops, Store Manager, Store Staff, Catalog Manager, Support, Finance) gets them, and no existing API, serializer, admin column or report shows a cost field. No separate "Owner" role is added: Super Admin is the owner role.
7. **P&L definition:** 08 §10. One service, `apps/reports/pnl.py`; Decimal only; dated by each event's IST day.

## Consequences
- Profit of an order never changes because a cost changes later (snapshot), except for lines that had no cost and get one by a back-dated history row.
- Until Jivo's sheet arrives, gross profit covers only the sizes that have a cost; the report shows how much was left out.
- Open for Jivo/PM (⚠ defaults used): gateway fee counted without its GST (input tax credit assumed); audit corrections are snapshotted but not yet counted as stock loss; refunds of delivered orders are taken without GST pro rata to the order's invoice and shared over the order's lines (08 §10).
