# Feature: profit and loss (P&L)

Status: plan, not started (2026-12-05). Branch to create when work starts: `feature/profit-loss`.

## What the app has today

- **Sales side is complete:** order lines keep price, GST rate and tax snapshots; invoices keep taxable
  value + CGST/SGST/IGST; refunds, cancellations, coupons, free cartons and COD are all recorded.
- **12 reports exist** (`apps/reports/registry.py`): sales summary, orders, cancellations, refunds, COD
  reconciliation, product sales, stock, stock movements, GST invoices, GST HSN, rider earnings, payouts.
- **Cost side is missing:** no product cost price anywhere, no Razorpay fee stored, no store expenses
  (rent, salary, power). Without these, profit cannot be calculated.

## Plan

### 1. Product cost (needed first)
- New `VariantCost` table: variant, optional store, `unit_cost` (excl. GST), `effective_from`. A new row
  for each price change, so old orders keep their old cost.
- Snapshot `unit_cost` on `OrderItem` when the order is placed (same idea as the price snapshot), so
  profit for an order never changes later. Free cartons get the cost too (they are a real cost).
- Snapshot cost on `StockMovement` rows for DAMAGE / expiry / adjustments (stock loss).
- Bulk upload of costs by CSV in the admin (catalog-data agent can prepare the file from Jivo's sheet).

### 2. Other costs
- **Payment gateway fee:** save Razorpay's `fee` and `tax` from the captured payment on `Payment`.
- **Rider cost:** already in `RiderEarning` (delivery pay). Tips are passed to the rider, not income.
- **Discounts:** coupons, volume offers, referral/welcome free cartons, already on the order.
- **Store expenses:** new `StoreExpense` table (store, month, type: rent / salary / power / other,
  amount, note) entered by staff in the Ops Console.

### 3. The P&L calculation (one service, `reports/pnl.py`)
For a date range, per store (and all stores):

```
Gross sales (without GST)
 − discounts and refunds
 = Net sales
 − cost of goods sold (units delivered × unit_cost, incl. free cartons)
 = Gross profit            (and gross margin %)
 − rider delivery pay
 − payment gateway fees
 − stock losses (damage / expiry × unit_cost)
 + delivery / handling / small-cart fees charged to customers
 = Net profit / loss
```
- Counts only DELIVERED orders (returned ones add back stock, no sale). Money stays `Decimal`.

### 4. Screens and reports
- Ops Console **"Profit & loss"** page: date range + store filter, the table above, a day-by-day chart,
  and a **product margin** table (sold, revenue, cost, profit, margin %), lowest margin first.
- New CSV reports in the existing report list: `pnl_summary`, `product_margin`.
- Only Super Admin and a Finance role can see it (cost prices are sensitive); store managers see
  nothing (or only their store — to decide).

### 5. Work split (one agent at a time)
1. PM: docs 05/06/07 + ADR.
2. django-backend-dev: tables, snapshots, Razorpay fee capture, P&L service, tests.
3. admin-panel-dev: cost upload, expenses screen, P&L page, reports.
4. catalog-data: cost CSV from Jivo's data. 5. code-reviewer → merge. 6. qa-engineer.

Old orders (before costs exist) show cost as "unknown" and are left out of margin, not counted as 0.

## User decisions (2026-12-05) — these override the text above

1. **Cost source:** Jivo has a sheet with the buying cost per product size → CSV upload. The sheet is
   not available yet (2026-12-05): build anyway; owners can also type the cost per size in the admin,
   and P&L shows "cost missing" for sizes without a cost until the sheet arrives.
2. **Same cost for all stores:** `VariantCost` has no store column.
3. **Costs counted:** product cost, rider pay, payment gateway fee, damaged/expired stock.
   **No store rent or salaries:** drop the `StoreExpense` table and screen.
4. **Only owners see it:** Super Admin (and a new Owner/Finance permission if needed). Store managers
   and ops see no cost prices or profit anywhere (admin, ops console, reports, CSV).
5. **Views:** by day, month, store and product — all of them.
