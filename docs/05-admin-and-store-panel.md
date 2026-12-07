# 05: Admin & Store Ops Panel (Web, Django)

The web panel is built **entirely in Django**, in two layers that share login, permissions and the database:

| Layer | URL | Built with | Used for |
|-------|-----|------------|----------|
| **Django Admin** (themed) | `/admin/` | Django Admin + django-unfold, django-import-export, custom admin actions | Master data CRUD: catalog, stores, inventory, coupons, banners, riders, customers, CMS, configuration, users/roles |
| **Ops Console** | `/ops/` | Custom Django views + templates, HTMX for partial updates, Alpine.js for small interactions, Channels WebSocket for live pushes, map JS SDK | Real-time operations: dashboard, live order board, store packing screen, dispatch, rider live map, cash deposits |

The Ops Console exists because Django Admin is good at CRUD but not at real-time, task-oriented screens such as a packing queue with sound alerts.

## 1. Ops Console screens

### 1.1 Dashboard [P7] (`/ops/`)
- KPI cards (today, filterable by store and date): orders, GMV, AOV, delivered, cancelled (%), avg delivery time, avg acceptance time, online riders, active orders
- Charts: orders per hour, GMV trend (7/30 days), top products, payment method split
- Alerts panel: orders waiting > 2 min for store acceptance, orders without a rider > 3 min, low-stock SKUs, riders over cash limit, failed deliveries

### 1.2 Live order board [P4, live updates P6] (`/ops/orders/live/`)
- Kanban columns: **Placed → Accepted → Packing → Packed → Out for delivery**, plus an exceptions lane (payment pending, delivery failed, unassigned rider)
- Each card: order no., store, age timer (turns amber/red against the SLA), items count, payment type, rider (if any)
- Filters: store, payment method, SLA breach
- Actions (by permission): open order, assign/reassign rider, cancel, add note
- Updates live via WebSocket. Falls back to HTMX polling every 10 s.

### 1.3 Store packing console [P4] (`/ops/store/<store>/`)
Designed for a tablet or desktop in the dark store. Store staff see only their store.
- **New orders** queue with an audible alert and a browser notification. Each order shows a countdown to the acceptance SLA. Optional auto-accept (store setting).
- **Accept** → **Start packing** → pick list (item, variant, qty, rack location if configured, checkbox per item) → **Mark packed**
- **Item unavailable**: mark a line (or reduce its qty) as unavailable before packing completes. The system adjusts the order, refunds the difference (prepaid) or reduces COD due, and notifies the customer. If no items remain, the order is cancelled.
- **Print**: order slip/label with order number, **4-character order code**, QR code, item count. Bag label for the rider.
- **Handover**: shows the assigned rider and their status (on the way / at store). Pickup is confirmed by the rider app scanning the code.
- **Returns**: receive failed-delivery returns and mark items restocked or damaged.
- **Store switch**: Store Manager can toggle "Accepting orders" (temporary close) and see store stock alerts.

### 1.4 Dispatch & rider map [P5, live P6] (`/ops/riders/map/`)
- Map with store markers, online riders (colour by status: idle / to store / at store / delivering), and active drop pins
- Side list of riders: status, current task, cash in hand, last ping age
- Manual dispatch: choose an order, see nearby idle riders with distance, assign (bypasses the offer, but the rider still gets a notification)
- Force a rider offline, view a rider's trip path for a task (from location history)
- **Live delivery dashboard data (T-821, backend):** `apps.delivery.services.live_ops.snapshot(user, store_id=None)` returns `{generated_at, stale_after_seconds, stores[], stats{active_orders, riders_online, riders_delivering, awaiting_assignment, to_store, at_store, picked_up, in_transit, delayed, completed_today}, riders[] (marker: state IDLE/TO_STORE/AT_STORE/DELIVERING/RETURNING/OFFLINE, lat/lng/heading, updated_at, is_stale), deliveries[] (order number, customer name, area, drop point, order and task status, rider, placed_at, promised and live ETA, distance remaining, is_delayed, last update, is_stale), truncated}` for the user's `stores_for` scope. Access follows the "Live order board" row: `orders.view_order` + `orders.cancel_order` (Super Admin, Ops, Store Manager own, Support; Finance and Store Staff are refused with `PermissionDenied`). The customer name, drop point and area are shown only with `accounts.view_customer`, `delivery.dispatch_order` or `orders.process_order`; never a phone, street address or codes. The snapshot only reads cached routes (never calls Google), so its query count and cost do not grow with the number of deliveries. Live updates: `delivery.progress`, `rider.location`, `rider.status`, `task.status` on `/ws/ops/live/`. Assign / reassign / cancel reuse the existing services. The `/ops/` view, JSON endpoint and map UI are the admin panel's (MFA and panel access live there).

### 1.5 Cash deposits [P5] (`/ops/cash/`)
- Store Manager selects a rider, sees cash-in-hand, enters the amount received, and confirms. A ledger entry is created and the rider's balance is updated.
- Day-end report per store: COD collected vs deposited, and the difference.

### 1.6 New order (manual orders) [P8, 2026-12-05] (`/ops/orders/new/`)
Staff place an order for a customer at the counter or on the phone (08 §2.2, T2s). Who: Super Admin, Ops and Store Managers (own stores), permission `orders.create_staff_order`.
- **Store and customer:** pick one of your stores; type the customer's mobile and name. An existing customer is shown (masked phone and locality-only addresses for roles with limited PII); a new number gets an account when the order is placed (no OTP, no app needed).
- **Assign a rider?** **No** = store sale: the customer pays at the store by **Cash** or **UPI at the store** (a record only). No delivery, handling or small-cart fee. **Yes** = rider delivery, cash on delivery: pick a saved address of the customer or type a new one (saved to the customer; map pin as latitude, longitude), and optionally a free online rider of the store (assigned at once with manual assign).
- **Products:** search the store's products (name, size, SKU), add them, change quantities with + / −. The **live bill** is the server's (`staff_order_bill` → `compute_bill()`), never computed in the page; it is checked again at placement (prices moved → refused).
- **Place order:** confirm dialog; a one-time form token makes a double submit return the first order. Opens the order page; the order then goes Accept → Packing → Packed in the packing console.
- **Complete order** (T15): on a **packed store sale** only, in the packing console (Packed queue) and on the order page. Confirm how the customer paid (Cash / UPI at the store); the order becomes Delivered and paid and its stock leaves the store. Store sales show a "Store sale / No rider" badge on the live board, the packing console and the order list, have no pickup code, and the printed slip says "Store sale". The slip shows the store's GSTIN next to its name when the store has one.

### 1.7 Profit & loss [P8, 2026-12-05] (`/ops/profit/`)
Owners only (ADR 0005): **Super Admin** and superusers. Every other role gets 403 on every page and button, no sidebar link (sidebar group "Profit"), no profit report in the report list, and no cost entry in the audit log. Three tabs; every number is the backend's (`apps.reports.pnl`, `apps.catalog.costs`, 08 §10), never computed in the page.
- **Profit & loss** (`/ops/profit/`, `reports.view_profit`): date range (IST days, default this month), store (all or one), group by day / month / whole period, optional split by store. A formula table for the range (gross sales, discounts, refunds, net sales, sales with no cost price, cost of goods, gross profit and margin %, customer fees, rider pay, gateway fees, stock losses, net profit; all without GST), a bar chart of net sales and net profit per day or month (a loss in red), and a table per period (and store). Money as ₹ with 2 decimals, negative amounts in red. Plain warnings when data is missing: "N order lines have no cost price" (their sales are left out of gross profit, with a link to Cost prices), "N damaged units have no cost price", "N payments missing fee". Links to the CSV reports `pnl_summary`, `pnl_monthly`, `product_margin` (05 §4).
- **Product margins** (`/ops/profit/margins/`, `reports.view_profit`): the same filters; per size (and store when split): units (free cartons shown), revenue, cost, profit, margin %, lowest margin first; sizes without any cost are marked "cost missing", sizes with some units missing a cost show how many.
- **Cost prices** (`/ops/profit/costs/`, `catalog.view_variantcost`; changes `catalog.add_variantcost`): every size with its cost now and its selling price (with GST), searchable by product, size, SKU or SAP code; "cost missing" for sizes without one. **Change** opens a small form (cost in ₹ without GST, optional from-date, note) behind a confirm dialog (`set_variant_cost`; a new history row, old orders keep their snapshot). **History** per size (newest first, source, who, note). **Upload CSV** (`sku,unit_cost,effective_from`, at most 5000 rows, 1 MB): first a dry run with a row-by-row report (errors and warnings such as "cost not below the selling price"); nothing is saved until **Import** is confirmed, and any error saves nothing. **CSV template**: every active size with product and size names and an empty cost.
- Admin: a read-only "Variant costs" list for owners (`/admin/catalog/variantcost/`); nothing can be added or changed there.

## 2. Django Admin modules

| Module | Features | Phase |
|--------|----------|-------|
| **Users & roles** | Staff users, groups/roles, store assignment for store staff/managers, activate/deactivate | P1 |
| **Customers** | List/search by phone/name, detail with addresses, orders, tickets. Block/unblock. Anonymise on deletion request. | P1/P4 |
| **Dark stores** | Name, code, address, location pin, **service-area polygon drawn on a map** (GeoDjango map widget), opening hours per weekday, accepting-orders toggle, prep time, contact, GSTIN, FSSAI licence, invoice series prefix | P2 |
| **Pricing config** | Per store: min order, delivery fee, free-delivery threshold, small-cart fee + threshold, handling fee, COD enabled + max amount | P3 |
| **Categories** | Tree (parent/child), image, sort order, active toggle | P2 |
| **Products & variants** | Product with inline variants and images. HSN, GST rate, MRP, selling price, max qty per order, barcode, SAP item code, attributes (ingredients, nutrition JSON, shelf life), active toggle. **Bulk import/export (CSV/Excel).** | P2 |
| **Collections** | Name, slug, ordered list of variants, show on home, sort | P2 |
| **Banners** | Image (mobile ratio), link type + target, stores (all or selected), start/end datetime, sort, active | P2 |
| **Inventory** | Stock per store × variant: on hand, reserved, available (read-only), low-stock threshold, availability toggle, optional store price override. **Stock adjustment** action (inward / damage / audit correction, with a reason) creates StockMovement rows. Bulk inward via CSV. Stock ledger view. | P2 |
| **Orders** | List with filters (store, status, payment, date range, coupon). Detail with items, bill, timeline (status history), payments/refunds, delivery task, rider, notes. Actions: cancel, refund (full/partial, within role limit), resend invoice, export CSV. | P4 |
| **Payments & refunds** | Payment attempts with gateway IDs and status, refunds with status, webhook event log, reconciliation report | P3/P4 |
| **Riders** | Applications with KYC document viewer, approve/reject (reason), assign home store, set cash limit, suspend. Shifts, tasks, ratings. | P5 |
| **Rider earnings & payouts** | Earnings rules (base, per-km, incentives), per-rider earnings, payout batches (mark paid with reference), CSV export | P5/P7 |
| **Coupons** | Code, description, flat/percent, value, max discount, min order, validity window, total and per-user usage limits, first-order-only, applicable stores/categories, active. Redemption list. | P3 |
| **Notifications** | Templates (push/SMS per event), manual push campaign to a segment (all / store / inactive N days) with scheduling | P6/P7 |
| **Support** | Tickets (status, priority, assignee, conversation thread, linked order), canned replies, FAQs (category, question, answer, app = customer/rider) | P7 |
| **Ratings** | Order and rider ratings, low-rating filter | P7 |
| **CMS & app config** | Pages (About, Terms, Privacy, Refund policy) with a rich-text editor. App config: min/latest versions per app per platform, maintenance mode + message, support phone/email, global settings (payment window, cancel window, offer timeout, OTP settings) | P1/P7 |
| **Serviceability requests** | "Notify me" leads by location, shown on a map, for expansion planning | P2 |
| **Reports** | See §4 | P7 |
| **Audit log** | Who changed what and when (staff actions on orders, stock, prices, refunds, riders, config). Read-only. | P4 → P8 |

## 3. Roles & permissions

Implemented with Django Groups + model permissions + **store scoping**. Store staff and managers are linked to one or more stores and only see data for those stores.

| Capability | Super Admin | Ops/Dispatch | Store Manager | Store Staff | Catalog Mgr | Support | Finance |
|------------|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Manage staff users & roles | ✔ | | | | | | |
| App config, global settings | ✔ | | | | | | |
| Stores & service areas | ✔ | view | view own | | | | |
| Pricing config | ✔ | | | | | | view |
| Catalog, collections, banners | ✔ | view | view | view | ✔ | view | |
| Inventory adjust | ✔ | | ✔ own store | | | | view |
| Inventory view | ✔ | ✔ | ✔ own | ✔ own | ✔ | | ✔ |
| Live order board | ✔ | ✔ all | ✔ own | | | ✔ view | |
| Packing console | ✔ | ✔ | ✔ own | ✔ own | | | |
| Cancel order | ✔ | ✔ | ✔ own (before pickup) | | | ✔ (before pickup) | |
| Refund | ✔ | | | | | ✔ up to ₹500 per order, ₹5,000 per day (DL-59) | ✔ |
| Rider approval / suspend | ✔ | ✔ | view own | | | | |
| Manual dispatch | ✔ | ✔ | ✔ own | | | | |
| Manual orders: create, complete store sale (§1.6) | ✔ | ✔ | ✔ own | | | | |
| Cash deposit entry | ✔ | ✔ | ✔ own | | | | ✔ |
| Payouts | ✔ | | | | | | ✔ |
| Coupons | ✔ | | | | ✔ | view | view |
| Customers (PII) | ✔ | ✔ | limited (name, masked phone on orders) | limited | | ✔ | |
| Support tickets | ✔ | ✔ | | | | ✔ | |
| Reports | ✔ | ✔ | own store | | catalog | | ✔ |
| Audit log | ✔ | | | | | | ✔ view |
| Store management: bottle prices (ADR 0004) | ✔ | | | | | | |
| Store management: offers (ADR 0004) | ✔ | | | | | | |
| Store management: delivery locations / pincodes (ADR 0004) | ✔ | | | | | | |
| Profit & loss, product margins, cost prices and cost CSV upload (§1.7, ADR 0005; `reports.view_profit`, `catalog.*_variantcost`; cost entries in the audit log too) | ✔ | | | | | | |

Refund limits and other thresholds are settings, not hard-coded.

Store management (ADR 0004, user decision 2026-11-26): `catalog.manage_prices`, `promotions.manage_offers` and `stores.manage_delivery_pincodes` (`roles.STORE_MANAGEMENT`) belong to Super Admin only (and superusers), through `roles.sync_roles()`; no other role may hold them (tested). The pages call only the services named in 06 §2.3, which re-check these permissions and write the audit log.

Phase 2 store scoping (P2 R3, code review #2): `apps.stores.services.stores_for(user)` fails closed. Superusers and the global roles (Super Admin, Ops, Catalog Manager, Support, Finance: `roles.GLOBAL_ROLES`) see every store. Anyone in a store role (Store Manager, Store Staff) sees only their `StaffStoreAccess` stores, **even if they also hold a global role** (the stricter role wins; PM decision, 2026-11-03). Unknown groups never widen access; no role means no store.

Customer moderation (P2 R3): the Customers admin blocks and unblocks through `apps.accounts.services.customers.block_customer(user_id, by=)` / `unblock_customer(user_id, by=)`. Block deactivates the account, revokes every refresh token and deactivates push devices. Both refuse staff and anonymised accounts, return whether anything changed, and record the actor as an admin log entry (no personal data in it; scrubbed again on anonymisation) until the full audit log (P4–P8). "Anonymise now" needs `accounts.anonymise_customer`, which only Super Admin holds (DL-35). Stores: pausing or resuming orders goes through `apps.stores.services.set_accepting_orders(store, accepting, actor=)` (atomic, actor in the admin log, caches refreshed).

Phase 5 slice 5.4 permissions (`apps.accounts.roles`; services re-check them and the store scope; all audited):
- **Cash deposit entry (DL-61 a):** `delivery.record_cash_deposit` and `delivery.view_ridercashledger` (the ledger and the day-end report) for Super Admin, Ops, Finance and Store Manager (riders whose home store is theirs). Support has none. Cash **adjustments** (`delivery.adjust_cash`) are Super Admin only (⚠ PM default: no row above).
- **Payouts:** `delivery.manage_payouts` (create, mark paid, void, incentives and penalties) plus views of payouts, earning lines and earning rules for Finance; Super Admin has all. Earning rules are changed by Super Admin only, Finance views them (⚠ PM default, like pricing config).
- **Ops delivery actions (DL-61 a):** force offline, set cash limit, unlock pickup, unlock delivery OTP, retry / manual assign / unassign dispatch, ops-verified delivery, ops-marked delivery failure (T13) and receive return (T14): `delivery.dispatch_order`, i.e. the "Manual dispatch" row (Super Admin, Ops, Store Manager own stores). Support, Store Staff and Finance have none. Ops cannot override the COD cash limit.
- **COD block lift (DL-61 d):** `delivery.lift_cod_block` (Super Admin, Ops) is needed by both paths that lift a block: `delivery.services.ops.lift_cod_block` and `accounts.services.customers.set_cod_blocked(user_id, False, by=...)` (the Customers admin's "Allow cash on delivery again"; T-405c code review). Both refuse anyone else with `PermissionDenied` and restart the refusal count (`cod_block_lifted_at`). Blocking COD stays with the Customer `change` permission (Super Admin, Ops, Support).

Phase 3 permissions (R2a, PM default ⚠ until the Phase 4 order and refund screens refine them; `apps.accounts.roles`): Super Admin has every cart, coupon, order and payment permission. Catalog Manager manages coupons and views redemptions (05 §3 Coupons ✔). Support and Finance view coupons and redemptions, orders and payments/refunds (Finance also webhook events). Ops, Store Manager and Store Staff view orders (live board, packing console; store roles scoped with `stores_for`). Nobody but Super Admin may change orders through model permissions: order state changes go through `orders.services.transition()`.

Phase 4 permissions and services (R2, `apps.accounts.roles`; ⚠ PM default, T-407c): custom permissions `orders.process_order` (packing console: Super Admin, Ops, Store Manager, Store Staff), `orders.cancel_order` (T12: Super Admin, Ops, Store Manager, Support), `payments.issue_refund` (Super Admin, Finance, Support up to `SUPPORT_REFUND_LIMIT` ₹500 **in total per order** and `SUPPORT_REFUND_DAILY_LIMIT` ₹5,000 per agent per IST day, DL-59/T-814; an ops alert `payment.refund_volume_high` fires when one staff member issues more than `REFUND_VOLUME_ALERT_PER_HOUR` refunds in an hour) and `core.view_auditlog` (Super Admin, Finance view). Store roles stay scoped by `stores_for`. The screens call `apps.orders.store_ops` (accept, start packing, item unavailable, packed, cancel; 2026-12-07: change the promised delivery time `set_eta` / `accept_order(eta_at=)`, same `orders.process_order` permission and store scope, before pickup, 08 §8) and `apps.payments.order_refunds` (`manual_refund`, `retry_refund`), which re-check the permission and scope and write `core.AuditLog`. COD blocking is `apps.accounts.services.customers.set_cod_blocked(user_id, blocked, *, by)` (T-405c). `PricingConfig.clean()` bounds fees and thresholds (T-406c).

Import/export (P2 R3): CSV and Excel (`.xlsx`) only (`apps.core.export_formats`). On export, any text cell starting with `=`, `+`, `-`, `@`, a tab or a carriage return is written with a leading apostrophe, so a spreadsheet shows it as text and never runs it as a formula (CSV/formula injection); plain numbers are unchanged. The import preview is kept in Redis between the preview and confirm requests (`IMPORT_EXPORT_TMP_STORAGE_CLASS`), so it works across web processes.

Phase 7 permissions (T-711, ⚠ PM default): `support.handle_ticket` plus view on tickets and messages for Super Admin, Ops and Support (the "Support tickets" row). The admin calls `apps.support.services` (`staff_reply`, `change_status`, `assign`, `set_priority`), which re-check the permission; support is not store scoped. FAQs belong to the Support module, so Support also adds/changes/deletes FAQs; CMS pages stay Super Admin only.

Phase 7 permissions (backend P7, ⚠ PM default): `reports.view_reports` for Ops, Store Manager (own stores) and Finance; `reports.view_catalog_reports` for Ops, Store Manager, Catalog Manager and Finance; `reports.view_finance_reports` (GST, rider earnings and payouts) for Finance only (the "Payouts" row); Super Admin has all. `orders.view_rating` (Ratings module) for Ops, Support and Store Manager (own stores).

Phase 1 implementation: the seven roles are Django Groups (`Super Admin`, `Ops / Dispatch`, `Store Manager`, `Store Staff`, `Catalog Manager`, `Support`, `Finance`), synced idempotently after every `migrate` (`apps.accounts.roles.sync_roles`). Each phase adds the permissions for its models. Store scoping (`StaffStoreAccess`) arrives in Phase 2 with stores. In Phase 1, Super Admin manages staff users, roles and app config; Ops and Support can view customers and block/unblock them (Customers admin, a proxy model so they cannot edit staff accounts).

## 4. Reports [P7]

All reports filter by date range and store, and export to CSV/Excel.

**Built in P7 (backend, `apps.reports`):** reports `sales_summary`, `orders`, `cancellations`, `refunds`, `cod_reconciliation` (`reports.view_reports`), `product_sales`, `inventory_stock`, `inventory_movements` (`reports.view_catalog_reports`), `gst_invoices`, `gst_hsn_summary`, `rider_earnings`, `payouts` (`reports.view_finance_reports`). Services: `available_reports(user)`, `run_report(user, key, *, start, end, store_id, limit)`, `report_csv(...)` (≤ `REPORT_SYNC_MAX_ROWS`), `request_export(...)` → Celery CSV in the private bucket, `user_exports`, `export_download_url`. Rows are scoped with `stores_for`. Definitions (⚠ PM default; net revenue fixed after the P7 code review, 2026-11-09): an order counts on the IST day of `placed_at`; **live** orders = counted orders not CANCELLED. **GMV** = Σ current `grand_total` of live orders (after a T8a partial unavailability this is already the reduced bill). **AOV** = GMV / live orders. **Tips** = Σ `tip` of live orders except DELIVERY_FAILED / RETURNED (a tip is passed to the rider on delivery; a failed delivery refunds it to an online customer inside the failed-delivery refund, 08 §6.4). **Refunded** = Σ processed refunds (`amount_refunded`) of live orders minus their processed T8a (`item_unavailable`) refunds, which the reduced `grand_total` already reflects. **Uncollected COD** (`uncollected_cod`, DL-65) = Σ `grand_total` of live COD orders that ended DELIVERY_FAILED or RETURNED: no cash was collected, so they stay in GMV (value ordered) but are excluded from net revenue; any refunds on those orders are left out of Refunded (and of unavailable_refunds) so nothing is subtracted twice. **Net revenue** = GMV − tips − refunded − uncollected COD. Two reconciliation columns are not part of net revenue: **unavailable_refunds** (those T8a refunds of live orders) and **cancelled_refunds** (processed refunds of CANCELLED orders, which are not in GMV). Refunds are attributed to the order's `placed_at` day, not the refund day (the `refunds` report lists them by refund date). Product sales use DELIVERED orders by `delivered_at`; GST follows the invoice maths per invoice, HSN/SAC and rate (`orders.invoices.is_intra_state`). Rider earnings and payouts are filtered by the rider's home store (else preferred store) for store-scoped users; global roles without a store filter see every rider. Async exports: a deleted export is a no-op, a RUNNING one started less than `REPORT_EXPORT_STALE_MINUTES` (15) ago is not run twice, an unexpected error is retried and the last attempt marks it FAILED (generic message); the daily purge fails exports stuck PENDING/RUNNING for a day. Downloads are audited (`reports.export_download`). Not built yet: Order SLA percentiles, Payments success rates, Rider performance, Coupons, Customers cohort. Dashboard (§1.1): `apps.reports.dashboard.kpis / charts / alerts` (`reports.view_reports`, store-scoped).

| Report | Contents |
|--------|----------|
| Sales summary | Orders, GMV, discounts, fees, net revenue, AOV by day/store |
| Product sales | Units and revenue per SKU, per store |
| Order SLA | Acceptance, packing, assignment, pickup-to-delivery and total time percentiles |
| Cancellations | By reason, by actor (customer/store/ops/system), by store |
| Payments | Online vs COD, success/failure rates, refunds |
| GST report | Invoice-wise taxable value, CGST/SGST/IGST by HSN and rate, for GSTR-1 preparation |
| Inventory | Current stock, low stock, stock movement ledger, stock valuation (if cost price is captured) |
| Rider performance | Deliveries, acceptance rate, avg delivery time, ratings, online hours, failed deliveries |
| Rider earnings & payouts | Per rider per period |
| COD reconciliation | Collected vs deposited per rider/store/day |
| Coupons | Redemptions, discount given, orders influenced |
| Customers | New vs repeat, cohort retention (basic) |
| Profit & loss (ADR 0005, owners only) | `pnl_summary` (day × store), `pnl_monthly` (month × store), `product_margin` (size × store): gross sales, discounts, refunds, net sales, COGS, gross profit and margin, customer fees, rider pay, gateway fees, stock losses, net profit, all without GST; missing costs and fees counted (08 §10) |

## 5. Panel non-functional notes
- Responsive down to tablet width (packing console). The admin is desktop-first.
- Session timeout 8 hours (store staff) / 2 hours idle (admin roles). CSRF protection. Login rate limiting.
  - Implemented in P2 R3 (BUG-0006, `apps.accounts.middleware`): **every** staff session ends 8 hours after login however active it is (`DJANGO_STAFF_SESSION_MAX_AGE_SECONDS`, stamped at login so later session saves never extend it; `DJANGO_SESSION_COOKIE_AGE` now also defaults to 8 hours). **Admin roles** also end after 2 hours without a request (`DJANGO_STAFF_SESSION_IDLE_SECONDS`). "Admin roles" = everyone except staff whose only roles are Store Manager / Store Staff: superusers, global roles, mixed roles and staff with no role all get the stricter rule. The 8-hour cap also applies to admin roles (PM decision, 2026-11-03). Automatic Ops Console refreshes (htmx with `X-Ops-Background: 1`, sent by `ops.js` on timed polls and live refreshes) are not activity and never move the idle clock, so an open Ops tab still goes idle after 2 hours (2026-11-16).
  - Signed-in staff see `/admin` and `/ops` in IST (`STAFF_TIME_ZONE`); storage stays UTC.
  - Two-step sign-in (TOTP, DL-59 + DL-70; details in 09 §3.1): superusers, Super Admin, Finance, Support, Catalog Manager and Store Manager, plus Ops / Dispatch when `STAFF_MFA_INCLUDE_OPS` is on, enter an authenticator code once per login before any `/admin/` or `/ops/` page. Store Staff signs in with the password only. The first setup needs a Super Admin (⚠ PM default): Staff users → "Allow two-step sign-in setup" (the staff user page shows "Set up", "Setup allowed: waiting…" or "Not set up"); without it the person sees "Ask a Super Admin to set up two-step sign-in". Lost phone: "Reset two-factor device", then "Allow two-step sign-in setup" again. The very first Super Admin of an environment is allowed from the server with `manage.py allow_mfa_setup <email>`.
- Every staff mutation on orders, stock, prices, refunds, riders and config is written to the audit log.
- Large lists use server-side pagination and DB indexes. Exports above ~10k rows run as Celery jobs and email or download a file.
