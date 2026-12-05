# Feature: manual orders from the Ops Console

Branch: `feature/manual-orders` (worktree `.worktrees/manual-orders`). Status: plan, not started.

## Goal

Staff can create an order from the Ops Console (`/ops/`). While creating it they choose:

1. **No rider** (self-delivery / counter / walk-in). The order is created; the order page then shows a
   **"Complete order"** button. Pressing it finishes the order and takes the stock out.
2. **Assign rider.** The order is created and then follows the normal flow (accept → pack → dispatch or
   manual rider pick → pickup T9 → delivery OTP T10), unchanged.

## Proposed behaviour (to confirm before coding)

### Create order (both options)
- Screen: Ops Console → Orders → "New order". Pick store, customer (search by phone; create the user if
  new), address (pick saved or type a new one; serviceability checked for the rider option only),
  products + quantities, payment = **Cash/COD** (no online payment from the panel).
- Money comes only from `cart.services.compute_bill()` (no hand-typed prices). Coupons: not in v1.
- New service `orders.services.place_staff_order(...)` reuses `_place` logic: price snapshots, **reserve
  stock** with `select_for_update()` in variant-id order, order number, history. Goes straight to
  `PLACED` (T2-like, new transition **T2s**, actor = staff user, audit log).
- New field `Order.fulfilment` = `RIDER` | `SELF` (default `RIDER` for all existing/customer orders),
  plus `Order.created_by_staff` (FK, null for app orders).
- `SELF` orders: dispatch is never started (skip in dispatch trigger, `ensure_dispatch`, SLA rider alerts).
- `RIDER` orders: after creation, normal T6–T10. Optional "assign this rider now" uses the existing
  manual-assign service.

### Complete order (SELF only)
- New transition **T15**: `PLACED`/`ACCEPTED`/`PACKING`/`PACKED` → `DELIVERED`, only for `fulfilment=SELF`,
  only staff with the right role (store manager / ops), confirm dialog.
- Effects in one transaction: **commit stock** (`on_hand −= qty`, `reserved −= qty`,
  `StockMovement(SALE)`, same helper as T9); payment_status `COD_COLLECTED` (cash taken by store, **no**
  rider cash ledger, no rider earnings); invoice; `OrderStatusHistory`; audit log; on_commit side
  effects (customer push if the customer has the app, board update).
- Cancel for SELF orders uses the existing T12 (releases reservation).

## Work split (one agent at a time)

1. **Docs first (PM):** add T2s + T15 and the `fulfilment` rule to `docs/08`, endpoints to `docs/06`,
   field to `docs/07`, screen + role row to `docs/05`; ADR + decision-log entry.
2. **django-backend-dev:** migration (`fulfilment`, `created_by_staff`), `place_staff_order`,
   `complete_self_order`, dispatch skip, tests (stock reserved/committed, bill, roles, IDOR/store scope,
   cannot complete a RIDER order, double-click safe). Coverage ≥ 90% on orders/inventory.
3. **admin-panel-dev:** "New order" form (HTMX product search, live bill from server), rider/no-rider
   choice, "Complete order" button on the order page for SELF orders, role checks, tests.
4. **code-reviewer** → merge into `main` → migration on the shared DB only with the user's approval.
5. **qa-engineer:** both paths end to end.

No app changes needed (customer sees the order in history if it is under their account).

## User decisions (2026-12-05) — these override the text above

1. **Roles:** ops **and store managers** (for their own stores only, via `StaffStoreAccess`) can create
   and complete these orders.
2. **Payment:** staff pick **Cash** or **UPI at the store**. UPI at the store is only a record (no
   Razorpay, no QR); the server marks it paid when the order is completed. Rider orders keep normal COD.
3. **No shortcut:** no-rider orders still go through accept → packing → packed. "Complete order" shows
   only when the order is `PACKED`, so T15 is `PACKED` → `DELIVERED` only.
4. **Walk-in customers:** name + phone is enough. The service finds the user by phone or creates one
   (no OTP, no app needed; name saved on the order snapshot). An address is needed only for rider orders.
5. **Fees:** no-rider orders have **zero delivery fee and zero handling fee** (and no small-cart fee);
   `compute_bill()` gets a `fulfilment=SELF` flag so the rule lives in one place.
