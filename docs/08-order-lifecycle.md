# 08: Order Lifecycle, Dispatch, Stock & Payments

This is the **behavioural contract** of the system. Backend services enforce it, apps display it, and every phase's tests check against it. Any change here must be agreed and reflected in tests.

## 1. Order states

| State | Meaning | Customer-facing label | Terminal? |
|-------|---------|----------------------|-----------|
| `PAYMENT_PENDING` | Online order created, awaiting payment | "Completing payment…" | No |
| `PLACED` | Paid (online) or confirmed (COD). Waiting for the store. | "Order placed" | No |
| `ACCEPTED` | Store accepted the order | "Order confirmed" | No |
| `PACKING` | Store staff are picking and packing | "Packing your order" | No |
| `PACKED` | Packed and waiting for rider pickup | "Packed, rider on the way to store" / "Ready for pickup" | No |
| `OUT_FOR_DELIVERY` | Rider picked up the order | "On the way" | No |
| `DELIVERED` | Delivered with OTP (rider orders), or completed at the store (no-rider orders, T15) | "Delivered" | **Yes** |
| `CANCELLED` | Cancelled before pickup | "Cancelled" | **Yes** |
| `PAYMENT_FAILED` | Payment not completed within the window | "Payment failed" | **Yes** |
| `DELIVERY_FAILED` | Rider could not deliver. Items are returning to the store. | "Delivery unsuccessful" | No |
| `RETURNED` | Returned items received back at the store | "Delivery unsuccessful" | **Yes** |

```mermaid
stateDiagram-v2
    [*] --> PAYMENT_PENDING: place (ONLINE)
    [*] --> PLACED: place (COD)
    [*] --> PLACED: staff places (T2s)
    PAYMENT_PENDING --> PLACED: payment captured
    PAYMENT_PENDING --> PAYMENT_FAILED: failed / window expired
    PAYMENT_PENDING --> CANCELLED: customer cancels
    PLACED --> ACCEPTED: store accepts / auto-accept
    PLACED --> CANCELLED: customer / store / ops cancels
    ACCEPTED --> PACKING: start packing
    ACCEPTED --> CANCELLED: customer / store / ops cancels
    PACKING --> PACKED: mark packed
    PACKING --> CANCELLED: store / ops cancels (all items unavailable, etc.)
    PACKED --> OUT_FOR_DELIVERY: rider pickup (order code)
    PACKED --> CANCELLED: ops cancels
    PACKED --> DELIVERED: completed at the store (no rider, T15)
    OUT_FOR_DELIVERY --> DELIVERED: rider enters correct OTP
    OUT_FOR_DELIVERY --> DELIVERY_FAILED: rider marks failed / ops
    DELIVERY_FAILED --> RETURNED: store receives returned items
    DELIVERED --> [*]
    CANCELLED --> [*]
    PAYMENT_FAILED --> [*]
    RETURNED --> [*]
```

## 2. Order transition table

Every transition goes through `orders.services.transition()`. Anything not listed is rejected with `INVALID_STATE_TRANSITION`. Every transition writes an `OrderStatusHistory` row and sets the matching timestamp field.

| # | From → To | Trigger / actor | Guards | Side effects |
|---|-----------|-----------------|--------|--------------|
| T1 | (new) → `PAYMENT_PENDING` | Customer places an ONLINE order | Cart not empty; a number to call (the account's login phone, or the address's `receiver_phone`, else `PHONE_REQUIRED`); address serviceable by the cart's store; store open and accepting; all lines available; min per order ≤ qty ≤ max per order; item total ≥ min order; units ≥ the store's min units per order (if set); coupon (if any) valid; bill matches the client's displayed total (else `PRICE_CHANGED`) | Create Order + items (price snapshots); **reserve stock** with `expires_at = now + payment window (15 min)`; create Razorpay order + `Payment(CREATED)`; coupon is *held* (counted against limits) |
| T2 | (new) → `PLACED` | Customer places a COD order | Same as T1, plus COD enabled for the store and `grand_total ≤ cod_max_order_value`, and the user is not COD-blocked | Create Order; **reserve stock** (no expiry); redeem coupon; clear cart; payment_status `COD_PENDING`; notify store (sound) + customer; schedule the store-acceptance SLA alert; start dispatch if the trigger is `PLACED` |
| T3 | `PAYMENT_PENDING` → `PLACED` | Payment captured, confirmed by the verify API **or** webhook (whichever comes first; the second is a no-op) | Razorpay signature valid; captured amount = `grand_total`; order still `PAYMENT_PENDING` | `Payment(CAPTURED)`, payment_status `PAID`; reservation expiry cleared; coupon redeemed; cart cleared; notify store + customer; SLA alert scheduled; dispatch if the trigger is `PLACED` |
| T3a | `PAYMENT_FAILED`/`CANCELLED` + late capture | Webhook reports a capture after the order already failed | n/a | Do **not** revive the order. Auto-refund the full captured amount and alert ops. |
| T4 | `PAYMENT_PENDING` → `PAYMENT_FAILED` | `expire_unpaid_orders` job after the window, **after** confirming with the Razorpay API that nothing was captured | No captured payment | **Release stock**; release coupon hold; cart retained so the customer can try again; notify customer |
| T5 | `PAYMENT_PENDING` → `CANCELLED` | Customer abandons ("Cancel order" on the payment-failed screen) | No captured payment | Release stock and coupon hold |
| T6 | `PLACED` → `ACCEPTED` | Store staff accept, or auto-accept (store setting); staff may accept **"with no rider"** (§2.2) | Store user has access to this store. With no rider: a COD order only ("Paid online orders need a rider") and permission `orders.create_staff_order` | Notify customer "Order confirmed"; start dispatch if the trigger is `ACCEPTED` (**default**). With no rider: `fulfilment` → `SELF` in the same transaction (history note "T6: accepted by the store (no rider)", audit `no_rider`), any delivery task cancelled and a pending offer withdrawn; never dispatched |
| T7 | `ACCEPTED` → `PACKING` | Store staff "Start packing" | | None (customer label update only) |
| T8 | `PACKING` → `PACKED` | Store staff "Mark packed" | Every line is either fully picked or marked unavailable (qty reduced); at least one unit remains | Print label with the pickup code; notify the assigned rider "Order ready"; if no rider yet, raise dispatch priority |
| T8a | (item adjustment while `ACCEPTED`/`PACKING`) | Store staff mark items/qty unavailable | Not yet PACKED | Recalculate the bill (see §6.3); release reserved qty for removed units; ONLINE → partial refund of the difference; COD → reduced amount due; notify the customer with details; if nothing remains, go to T11 |
| T9 | `PACKED` → `OUT_FOR_DELIVERY` | Rider "Picked up" with the correct pickup code | Rider is the assigned rider on an active task; task status `AT_STORE` | **Commit stock** (`on_hand −= qty`, `reserved −= qty`, `StockMovement(SALE)`); generate the **delivery OTP**; notify the customer with rider details + OTP; start live tracking |
| T10 | `OUT_FOR_DELIVERY` → `DELIVERED` | Rider enters the correct delivery OTP (≤ 5 attempts) | COD: rider confirms the collected amount = amount due (cash) or a UPI QR payment is confirmed | COD → `RiderCashLedger(+amount)` for cash, payment_status `COD_COLLECTED`; create rider earnings (+ tip); generate the invoice; notify the customer and ask for a rating; free the rider |
| T11 | `PLACED`/`ACCEPTED` → `CANCELLED` | Customer cancels | Before `PACKING` (configurable) | Release stock; reverse the coupon redemption; ONLINE → **full refund**; withdraw the pending offer / free the assigned rider; notify store + rider |
| T12 | `PLACED`/`ACCEPTED`/`PACKING`/`PACKED` → `CANCELLED` | Store manager / ops / support cancels (reason required) | Role permission | Same as T11. If already PACKED, store staff put items back (stock is still only reserved, so no restock movement is needed). Audit log. |
| T13 | `OUT_FOR_DELIVERY` → `DELIVERY_FAILED` | Rider marks failed (reason; "not reachable" requires call attempts + the 10-min wait timer) or ops marks it | | Task → `RETURNING`; notify the customer and ops; refund policy applies (§6.4) |
| T14 | `DELIVERY_FAILED` → `RETURNED` | Store staff "Receive return" | Rider is at the store | Good items → `StockMovement(RETURN)`, `on_hand += qty`; damaged → `StockMovement(DAMAGE)` record only; COD → nothing to collect; task `RETURNED`; rider freed |
| T2s | (new) → `PLACED` | Ops or a store manager places an order for a customer from the Ops Console (§2.2) | Permission `orders.create_staff_order` and the store in the staff member's stores; customer name + valid Indian mobile; all lines available; min per order ≤ qty ≤ max per order; item total ≥ min order; units ≥ the store's min units per order (if set); bill matches the total the panel showed (if sent, else `PRICE_CHANGED`). **RIDER only:** an address of the customer (saved, or typed and saved now) served by the store; store open and accepting; the T2 COD checks (COD enabled, `grand_total ≤ cod_max_order_value`, customer not COD-blocked) | Customer user found by phone or created (no OTP); create Order (`created_by_staff`, `fulfilment`) + items (price snapshots), no coupon, no tip; **reserve stock** (no expiry); payment_method `COD`, payment_status `COD_PENDING`; history (actor = the staff user) + audit log; then exactly as T2: notify store + customer, SLA alert, dispatch at the trigger (RIDER only). RIDER with a rider chosen: the existing manual assign (§5 step 7) in the same transaction |
| T15 | `PACKED` → `DELIVERED` | Ops or a store manager "Complete order" | `fulfilment = SELF` only; permission `orders.create_staff_order` and the order's store in the staff member's stores | **Commit stock** (`on_hand −= qty`, `reserved −= qty`, `StockMovement(SALE)`, the same helper as T9); payment_status `COD_COLLECTED` (cash or UPI taken at the store; **no** rider cash ledger, no rider earnings, no delivery OTP); generate the invoice; history + audit log; notify the customer (push only if they have the app) and the board. A repeat on a DELIVERED order changes nothing |

**Phase 5 implementation notes (slice 5.3):**
- **T13 refund mapping (D-10 default, ⚠ to confirm):** "customer fault" (delivery fee kept) = CUSTOMER_NOT_REACHABLE and CUSTOMER_REFUSED; WRONG_ADDRESS and OTHER are refunded in full, following the §6.4 table literally.
- **T14 damaged items:** recorded as a RETURN followed by a DAMAGE of the same units, so `on_hand` is unchanged and both movements exist (the ledger refuses zero-delta rows).
- **T10:** the COD collection is validated before the OTP, so a wrong amount never uses an OTP attempt. After 5 wrong OTPs only ops can resolve the delivery.
- **T10 COD by UPI QR (Phase 5 slice 5.4):** the QR is for exactly `grand_total` and only the server marks it paid (webhook or gateway lookup). Cash taken while the QR is open closes it; cash is refused once the QR is paid (no double collection). Any QR payment that is not needed (QR closed or expired, wrong amount, delivery failed) is refunded in full to the UPI payment automatically. UPI collections do not enter the rider's cash ledger. Ops resolve a locked OTP by unlocking it (same OTP) or by checking the OTP with the customer and completing T10 themselves (actor `ops`).
- **Rider earnings (D-16 default ⚠, DL-61 c):** the per-delivery fee (base + distance pay on the server's route distance) is earned at pickup (T9) and kept for failed, returned and cancelled-after-pickup deliveries; nothing is earned before pickup. The tip is added on delivery (T10) only.
- **T13 by ops:** ops may mark a delivery failed without the rider's 10-minute wait; refunds as in §6.4. COD with a paid UPI QR: the QR payment is refunded (nothing is due).

"A number to call" (T1/T2, 2026-11-28, email OTP review): the rider and the store must be able to phone the customer. An account created by email sign-in has no login phone and SMS does not deliver in production yet, so the delivery address's `receiver_phone` (a valid Indian mobile, entered without OTP, a contact number only, never a login) satisfies it. Only with neither is placement refused with 422 `PHONE_REQUIRED` (`details.address_id`), before serviceability; the cart shows the same `PHONE_REQUIRED` blocker. One check, `accounts.services.contact.has_delivery_contact()`. A replay of an already placed order (same `Idempotency-Key`) is not re-checked. No money, stock or state rule changes.

"Address serviceable by the cart's store" (T1/T2, the cart blocker and the cart address) is one check, `cart.services.serves()`: the address pin is inside the store's service area or, for a store with delivery pincodes (ADR 0004 §1, pincode mode), the address pincode is one of the store's **active** pincodes (the service area is then not used).

### 2.1 Dispatch trigger
Setting `DISPATCH_TRIGGER` = `ACCEPTED` (default) or `PLACED`. Dispatching in parallel with packing keeps the overall time low. The rider usually arrives as packing finishes.

### 2.2 Fulfilment: staff-placed orders (feature "manual orders", user decisions 2026-12-05)
Every order has `fulfilment` = `RIDER` (default: every app order and every order before this feature) or `SELF` (no rider: a counter sale or the store hands it over itself). A staff-placed order (T2s) can be `SELF`, and so can a **COD app order the store takes on without a rider** (below).
- **No rider on an app order (user decision 2026-12-18):** staff with `orders.create_staff_order` may accept a `RIDER` COD order "with no rider" (`store_ops.accept_order(order_id, by=, no_rider=True)`, T6), or switch it later while it is still at the store (ACCEPTED / PACKING / PACKED: `store_ops.set_no_rider(order_id, by=)`; audit `order.set_no_rider`, no status change). An order paid online is refused ("Paid online orders need a rider"). The order becomes `SELF`: its delivery task (if any) is CANCELLED, a pending offer WITHDRAWN (reason `REASSIGNED`), an assigned rider freed and told as on an unassign; nothing dispatches it again (T8 included). The store completes it with T15 (COD_COLLECTED, stock committed, invoice, customer push). **The bill is not changed**: the fees the customer agreed to stay (a later T8a only lowers them as usual, never to zero because of the switch). The customer app needs no change (PACKED → DELIVERED; `track/` has no rider and no OTP). Like every SELF order it sends no order SMS and never counts toward a referral (⚠ PM default, to confirm).
- **Who:** Super Admin, Ops and Store Managers (their own stores, `StaffStoreAccess`) place them (T2s) and complete them (T15): permission `orders.create_staff_order`. An order of another store is "not found".
- **Customer:** name + phone. The user is found by phone or created without OTP (no app needed); the name typed is kept on the order's address snapshot (`receiver_name`). A new user also gets it as `User.name`; an existing user's name is never changed. A staff, blocked, deleted or anonymised account is refused.
- **Address:** needed only for `RIDER` (and checked for serviceability). A `SELF` order's address snapshot is the store's own address (label `other`, custom label "Store pickup") with the customer's name and phone, and its `delivery_location` is the store's location.
- **Payment:** always `payment_method = COD` (pay at handover, never online from the panel). `RIDER` orders keep normal COD (the rider collects cash or the UPI QR at T10). `SELF` orders record how the store was paid in `store_payment_mode`: `CASH` or `UPI` ("UPI at the store": a record only, no Razorpay, no QR). It can be corrected when the order is completed; the server marks the order paid (`COD_COLLECTED`) only at T15.
- **Bill:** only `compute_bill()`, with the `fulfilment` flag: `SELF` has **no delivery fee, no handling fee and no small-cart fee**. No coupons and no tip from the panel. The store's volume offer (free cartons, ADR 0002/0003) applies exactly as for an app order. ⚠ PM default, to confirm: the min order value and min units per order apply to staff orders too.
- **No shortcut:** `SELF` orders still go PLACED → ACCEPTED (T6) → PACKING (T7) → PACKED (T8) with the normal packing console actions (T8a and T12 work unchanged; T12 releases the reservation). "Complete order" (T15) exists only for `PACKED` `SELF` orders.
- **Never dispatched:** a `SELF` order never gets a delivery task: dispatch (the trigger, the sweep, retries, "order packed" priority) skips it and manual assign refuses it (409 `INVALID_STATE_TRANSITION`). T9 (pickup) is `RIDER` only and T15 is `SELF` only, enforced by `transition()`.
- **`RIDER` staff orders** follow T6–T10 unchanged (fees as for any order).
- **Referrals (user decision 2026-12-05):** a delivered `SELF` order (a store sale) never counts toward the referral program: it does not trigger or unlock the referrer's or the customer's reward, and the "first delivered order" check skips it, so the customer's later delivered app (or staff `RIDER`) order still rewards a pending referral.
- **No SMS:** `SELF` orders never queue an order SMS (push and the inbox as for any order). `RIDER` staff orders keep the normal notifications.
- **Custom unit price (owner decision 2026-12-10, DL-87):** a staff order line may carry `unit_price`. Default (omitted, or equal to the normal price = the store price after volume tiers): no override. Any other price needs permission `orders.set_custom_price` (Super Admin, Store Manager, or the explicit permission; else "permission denied") and `0 ≤ price ≤ the variant's MRP` (else a form error with code `PRICE_ABOVE_MRP`; a malformed price `PRICE_INVALID`). The price is applied only by `compute_bill(price_overrides=...)` (`cart.services.apply_price_overrides`), so the bill preview and the order match. The line stores it as `selling_price`/`line_total` with `price_overridden` and `default_price`; MRP unchanged; the custom prices are in the creation history note and the `order.staff_create` audit (`custom_prices`). **Rules:** the custom price replaces any tier price for that line; the line still counts as paid units for tiers, min units and the volume offer (a ₹0 line too); the volume offer's cheapest-size choice uses the normal price, never the custom one; free cartons stay ₹0. Min order value, COD limit and fees use the billed (custom) item total. Staff orders carry no coupon; if `compute_bill` ever gets both, the coupon is computed on the billed lines. T8a recalculates from the stored line prices.
- **Remove offer (owner decision 2026-12-10):** `staff_order_bill(..., remove_offer=True)` / `place_staff_order(..., remove_offer=True)` drop every free item for that order (the volume-offer free cartons and any other automatic free line; staff orders carry no reward coupon). Paid lines, tier prices, custom prices and fees are unchanged; the bill still comes only from `compute_bill()` (no `free_lines`), so preview == order. Needs `orders.set_custom_price` (Super Admin, Store Manager), else "permission denied". Recorded as `Order.offer_removed`, in the creation history note ("offer removed") and in the `order.staff_create` audit (`offer_removed`). T8a recalculates from the stored lines, so the offer stays removed.
- **Pay later (owner decision 2026-12-10, DL-87):** staff may choose `payment_mode` `PAY_LATER` (SELF or RIDER). The order gets `pay_later = true`, `payment_method` COD and the staff-only `payment_status` `PAYMENT_PENDING` ("Payment pending"); the RIDER T2 COD checks are skipped (no cash carried). T15 leaves it `PAYMENT_PENDING` (unless a payment mode is given at completion: then `COD_COLLECTED`). RIDER: the rider collects nothing (`payment_type` PREPAID, no COD amount, no QR, no cash ledger entry, no cash-limit check; the rider offer, task and history payloads also carry the additive boolean `pay_later` = true so the app can show "Pay later", the enum is unchanged for old apps); T10 leaves `PAYMENT_PENDING`. `orders.services.mark_staff_order_paid(by, order_id, mode=CASH|UPI)` moves a pay-later order to `COD_COLLECTED` (`store_payment_mode`, `paid_later_at`, audit `order.mark_paid`); idempotent; same permission and store scope as T15 (since DL-88 any time, through the customer ledger below). Cancel (T12) / failed delivery (T13) set `FAILED` as for COD. The apps never see `PAYMENT_PENDING`: the customer API and sockets publish it as `COD_PENDING` (`PaymentStatusEnum` unchanged). Reports: the sales summary shows `payment_pending` (owed, still in GMV and net revenue).
- **Customer ledger (owner decisions 2026-12-11, DL-88; `orders.staff_payments`, `orders.ledger`, `orders.customer_book`):**
  - **Payments on pay-later orders only.** Staff record money against **one** pay-later order (app COD/online flows unchanged): `record_staff_payment(by, order_id, amount, method, reference, note, paid_at, client_token)`, method CASH / UPI / BANK_TRANSFER / CHEQUE with an optional reference and note, `paid_at` default now (never in the future, never before the order's day). **Any time**, before or after delivery. `0 < amount ≤ amount due` (2-decimal Decimal; **no overpayment**: `AMOUNT_ABOVE_DUE`; nothing due: `NOTHING_DUE`). Permission `orders.create_staff_order` and the store scope (another store's order is "not found"). Under the order row lock; one append-only `OrderPayment` row; audit `order.payment_record`; the same `client_token` again returns the first payment (double submit).
  - **What is owed.** `amount_received` = payments − reversals − refunds. `billable` = `grand_total`, or 0 once the order is CANCELLED / PAYMENT_FAILED / DELIVERY_FAILED / RETURNED. `amount_due` = max(billable − received, 0). While billable, `payment_status` follows the money: nothing received `PAYMENT_PENDING`, some `PARTIALLY_PAID` (staff-only; the apps see COD_PENDING, like PAYMENT_PENDING), all `COD_COLLECTED` (`paid_later_at` = when, `store_payment_mode` = the last payment's method when CASH or UPI, else empty). A T8a lower bill re-applies this (a partly paid order may become paid).
  - **Cancelled or failed with payments.** T12/T13 still set `FAILED`; the payments stay; nothing is refunded automatically. The order **needs settlement** (`amount_received > billable`); staff record a **REFUND** (money handed back, at most the extra, reason required) to settle it. **Reversal:** a recorded payment that was a mistake gets a REVERSAL row of the same amount (reason required; once per payment; refused if a refund already gave the money back). REFUND and REVERSAL need `orders.reverse_payment` (Super Admin, Store Manager).
  - `mark_staff_order_paid(by, order_id, mode)` (CASH or UPI) is now a thin wrapper: one payment of the whole amount still due, **any time** (no longer only after delivery); a repeat, a paid or a cancelled order: unchanged; a ₹0 bill: COD_COLLECTED with no row. T15 with a payment mode on a pay-later order records the rest as one payment.
  - **Saved customers.** A store's customer book (`StaffCustomer`, one per store and customer phone): name, business name, GSTIN, email, default address, notes, active. A staff order saves its customer automatically (`save_customer=False` opts out; an existing entry is never overwritten, it only gets the RIDER address as default when it has none). `place_staff_order(saved_customer_id=...)` uses the entry's phone and name (and, for RIDER without an address, its default address). Same permission and store scope as staff orders.
  - **Ledger** (`customer_ledger`): per saved customer and store, chronological entries with a running balance: pay-later order placed = debit of its `grand_total`; cancelled/failed pay-later order = credit of its whole `grand_total` (so money received on it shows as owed back, and the order is flagged); PAYMENT = credit; REVERSAL / REFUND = debit. Other orders (paid at the time) are listed for history with no balance effect. Totals: billed, received, outstanding (= billed − received = the final balance; negative = money to give back). `customer_balances` lists saved customers with these totals (subqueries, no N+1).
  - **Reports and invoice.** Sales summary `payment_pending` = `grand_total − amount_received` of live PAYMENT_PENDING / PARTIALLY_PAID orders. The invoice shows "Amount received" and "Amount due (pay later)" (or "Amount paid" once paid); its stored PDF is re-rendered after a payment (same number and totals).
- **Vehicle details (DL-87):** optional `vehicle_number`, `driver_name`, `driver_phone` (an Indian mobile, stored +91…, when given) on any staff order.

## 3. Delivery task states

| State | Meaning |
|-------|---------|
| `SEARCHING` | No rider yet. The dispatch engine is offering. |
| `OFFERED` | An offer is pending with one rider (30 s) |
| `ASSIGNED` | Rider accepted and is heading to the store |
| `AT_STORE` | Rider marked arrived at the store (within the geofence) |
| `PICKED_UP` | Order picked up (order is `OUT_FOR_DELIVERY`) |
| `AT_CUSTOMER` | Rider arrived at the drop location |
| `DELIVERED` | Done |
| `FAILED` → `RETURNING` → `RETURNED` | Failed delivery, items travelling back, received by the store |
| `UNASSIGNED` | Dispatch gave up after max attempts/time. **Ops alerted** for manual assignment. Ops can also retry auto-dispatch. |
| `CANCELLED` | Order cancelled before pickup |

```mermaid
stateDiagram-v2
    [*] --> SEARCHING
    SEARCHING --> OFFERED: rider found
    OFFERED --> SEARCHING: reject / timeout
    SEARCHING --> UNASSIGNED: max attempts or time exceeded
    UNASSIGNED --> ASSIGNED: ops manual assign
    UNASSIGNED --> SEARCHING: ops retries auto
    OFFERED --> ASSIGNED: rider accepts
    ASSIGNED --> AT_STORE
    AT_STORE --> PICKED_UP: pickup code ok (order PACKED)
    PICKED_UP --> AT_CUSTOMER
    AT_CUSTOMER --> DELIVERED: OTP ok
    PICKED_UP --> FAILED
    AT_CUSTOMER --> FAILED
    FAILED --> RETURNING
    RETURNING --> RETURNED
    SEARCHING --> CANCELLED
    OFFERED --> CANCELLED
    ASSIGNED --> CANCELLED
    AT_STORE --> CANCELLED
```

Reassignment: ops may unassign a rider in `ASSIGNED`/`AT_STORE` (e.g., vehicle breakdown). The task goes back to `SEARCHING` and the previous rider is freed.

## 4. Payment states (online)

| Payment.status | Meaning |
|----------------|---------|
| `CREATED` | Razorpay order created, checkout not completed |
| `AUTHORIZED` | Authorised but not captured (should be brief; auto-capture is enabled on Razorpay) |
| `CAPTURED` | Money received |
| `FAILED` | Attempt failed. A retry creates a new Payment row. |

Rules:
1. The **server** decides payment success: signature verification on `/verify/` plus the webhook. The app's callback is never trusted alone.
2. Webhook processing is **idempotent** (`PaymentWebhookEvent.event_id` unique) and order-insensitive (a capture can arrive before or after verify).
3. Before failing an order on timeout, the job **queries Razorpay** for payments on that Razorpay order (handles missed webhooks).
4. Refunds always go back to the original payment via the Razorpay refund API. Order `payment_status` becomes `REFUND_PENDING`, then `REFUNDED` / `PARTIALLY_REFUNDED` on `refund.processed`. A refund call the gateway refuses (4xx) is tried again later with backoff (`REFUND_REFUSAL_RETRY_DELAYS_SECONDS`, ~2 h; the refund stays PENDING and each try first looks for a refund already made, so it is never paid twice) unless the refusal is clearly final (amount); only then is it FAILED with the ops alert (doc 06 Phase 3 notes, 2026-11-21).
5. **Cash on delivery only switch** (DL-85, 2026-11-26): with `ONLINE_PAYMENTS_ENABLED=false` (default true) T1 is not offered. The cart lists ONLINE with `is_available: false` (`unavailable_reason: ONLINE_DISABLED`); `POST /orders/` with ONLINE, `retry-payment`, `verify` and the rider's COD UPI QR answer 503 `SERVICE_UNAVAILABLE` with `details.reason: ONLINE_PAYMENTS_DISABLED` before any gateway call, and nothing is created or reserved. T2 (COD) and everything after it are unchanged. Orders show `can_retry_payment: false`. The webhook still applies signed events when a webhook secret is set (a payment started before the switch went off), else answers 503 and stores nothing. `check --deploy` then skips `payments.E003` (Razorpay keys), so production can run before the live keys exist; the fake gateway stays refused (`payments.E001`). Turn it off only when no ONLINE order is awaiting payment.

## 5. Rider dispatch algorithm (v1)

When dispatch starts for an order:

1. **Candidate riders** = riders where: `status=ACTIVE`, `is_online=true`, `home_store = order.store`, no active task (v1: one order at a time), last ping ≤ 2 min old, not already offered this task in the current dispatch round (offers since the round's `search_started_at`; a re-dispatch after UNASSIGNED or an unassign starts a new round), and **for COD orders** `cash_in_hand + order.grand_total ≤ cash_limit` (DL-61 b: no ops override; a rider left out for cash gets a "deposit cash" flag, `deposit_required`, until a deposit).
2. **Rank** by: (a) riders *at the store* (within 200 m) first, ordered by longest idle time (fairness); then (b) others by distance to the store (PostGIS), nearest first.
3. **Offer** to the top candidate: create `DeliveryOffer(PENDING, expires_at=now+30s)`, task `OFFERED`, send FCM high-priority + WebSocket. Schedule `expire_offer` at expiry.
4. **Accept** (inside a transaction with a row lock on the task): task `ASSIGNED`, rider bound, all other pending offers withdrawn. A late accept after expiry returns `OFFER_EXPIRED`.
5. **Reject / expire**: offer closed, task back to `SEARCHING`, go to step 1.
6. **Give up** after `MAX_OFFER_ATTEMPTS` (default 5) or `DISPATCH_TIMEOUT` (default 3 min) with no acceptance: task `UNASSIGNED`, ops alert on the live board (red), and the auto-retry loop pauses for 60 s then resumes until ops assigns manually.
7. **Manual assignment** by ops bypasses the offer: the task becomes `ASSIGNED` immediately and the rider is notified.

v2 ideas (not v1): batching two orders on one trip, predictive ETA, multi-store riders.

## 6. Stock, pricing & money rules

### 6.1 Stock movements per event
| Event | `on_hand` | `reserved` | Ledger |
|-------|-----------|-----------|--------|
| Order placed (T1/T2) | – | + qty (paid + free cartons, ADR 0002) | – |
| Payment failed / order cancelled before pickup / item marked unavailable | – | − qty | – |
| Picked up (T9) | − qty (paid + free) | − qty | `SALE` |
| Completed at the store, no rider (T15) | − qty (paid + free) | − qty | `SALE` |
| Returned, good (T14) | + qty | – | `RETURN` |
| Returned, damaged | – | – | `DAMAGE` (record) |
| Store inward / audit / damage adjustment | ± qty | – | `INWARD` / `AUDIT_ADJUSTMENT` / `DAMAGE` |

**Cost snapshots** (ADR 0005, §10): order lines get `unit_cost` at placement (paid and free), DAMAGE and AUDIT_ADJUSTMENT movements get it when written. Owners only; no stock or money rule depends on it.

Customers can add to the cart up to `available`. The cart **does not** reserve stock. Only order placement does.

**Free cartons** (ADR 0002, 2026-11-25): free cartons (the volume offer and a free-carton reward) are reserved at order placement together with the paid units: the same transaction and `select_for_update`, rows locked in variant-id order, one reservation per variant for its paid + free units. They are committed at pickup (T9) with the paid units (`on_hand` and `reserved` drop by paid + free, one `StockMovement(SALE)` per variant) and released with them on payment failure or cancellation. A free carton is never limited by `max_qty_per_order`, only by the store's stock (`on_hand − reserved`). Placement re-checks the free cartons on the **locked** stock rows (a carton may have run out since the cart was read), and a free carton never blocks the order: the paid units must still fit (else 409 `STOCK_UNAVAILABLE` listing the paid quantities); a reward carton that no longer fits is left out and the reward is not used (its redemption is removed in the same transaction, so it stays AVAILABLE); the volume-offer carton is chosen again on the locked stock (the store's fixed free size, ADR 0003; else the cheapest size, then the fallback) or left out when no size fits. A reward of several cartons (ADR 0003) is reserved, committed, released or dropped as a whole. Never more free cartons than the cart showed.

**Minimum per order** (added 2026-11-13): each variant has `min_qty_per_order` (default 1 = no minimum, never above `max_qty_per_order`).
- A cart line of 1 to `min − 1` units is refused (`MIN_QTY_REQUIRED`), whether adding or lowering. Quantity 0 (remove) is always allowed.
- A variant is orderable only when `min(available, max_qty_per_order) ≥ min_qty_per_order`. Otherwise its `orderable_quantity` is 0 and it shows as out of stock.
- Order placement (T1/T2) re-checks it: a line below the minimum (e.g. the minimum was raised after the line was added) is flagged in the cart and refused with `MIN_QTY_REQUIRED`. Reorder never puts a line back below the minimum.

### 6.2 Bill calculation (pricing engine, `cart.services.compute_bill`)
```
mrp_total        = Σ mrp × qty
item_total       = Σ unit price × qty             (unit price: the volume tier reached, else the store price_override if set, else selling_price)
product_discount = mrp_total − item_total
coupon_discount  = coupon rule on eligible item subtotal, capped by max_discount, ≤ item_total
delivery_fee     = 0 if item_total ≥ free_delivery_threshold else delivery_fee
small_cart_fee   = small_cart_fee if item_total < small_cart_threshold else 0
handling_fee     = handling_fee
tip              = customer-chosen
grand_total      = item_total − coupon_discount + delivery_fee + small_cart_fee + handling_fee + tip
free_items_value = Σ mrp × free qty                (free cartons, ADR 0002; never in item_total)
total_savings    = product_discount + coupon_discount + free_items_value
```
- Thresholds compare against `item_total` (before the coupon). This must be confirmed with Jivo (D-09).
- **No-rider orders** (§2.2, `fulfilment = SELF`): `delivery_fee = small_cart_fee = handling_fee = 0`. `compute_bill(..., fulfilment=SELF)` applies it, so the rule lives only there. The T8a recalculation caps every fee at the order's own fees, so a staff SELF order stays at zero fees and an app order switched to no rider keeps its placed fees.
- **Volume (slab) prices** (added 2026-11-13, ADR 0001; Jivo Water per-box rates): a variant may have price tiers `{min_order_units, price}`. The tier is chosen once for the whole order by the **tier units** = Σ min(qty, orderable qty) over every line whose variant has tiers (any mix of sizes; units the store cannot supply do not count). Each tiered line then takes its own variant's price at the highest tier reached; below the lowest tier it keeps the normal price. A tier never raises a price (a lower store override stays). The unit price is fixed before `compute_bill`, in one place (`cart.services.load_lines`), so the cart, checkout and order placement agree; `item_total`, fee thresholds, the minimum order value and coupons all use it. Variants without tiers are priced exactly as before. The order line snapshots the unit price; §6.3 recalculation uses that snapshot and never re-tiers. Since ADR 0002 (2026-11-25) Jivo Water uses flat rates and its tiers are removed (`manage.py set_flat_rates`); the tier code stays, unused.
- **Minimum units per order** (added 2026-11-13; e.g. 5 water cartons): a store's `min_order_units` (0 = off) counts every line together, any mix of items, as Σ min(qty, orderable qty), so units that cannot be supplied do not count. Below it, the cart shows `units_to_min_order`, checkout is blocked and order placement (T1/T2) is refused with `MIN_UNITS_NOT_MET`, exactly like the minimum order value. It is not money and does not change the bill.
- **Free cartons** (added 2026-11-25, ADR 0002; Jivo Water by the carton at flat rates, MRP = selling price; amended 2026-11-26 by **ADR 0003**):
  - **Fixed free size (ADR 0003):** when the store has `PricingConfig.free_unit_variant` (GGN-01: the 1 L × 12 carton), **every** free carton (the volume offer and rewards) is that size, whatever the paid sizes (10 × 250 ml → 1 free 1 L; 20 × 500 ml → 2 free 1 L). It replaces the cheapest-size rule, its fallback and the customer's size choice. If it has no stock for its paid units + the free ones, no free carton is given and `free_offer.notice` is set (never a blocker); a reward of that size cannot be applied (422 FREE_VARIANT_UNAVAILABLE) and, once applied, stops applying with a blocker, as in ADR 0002. When the setting is empty, the ADR 0002 rules below apply unchanged.
  - **Volume offer:** a store's `free_unit_every` N (0 = off; GGN-01: 10) gives `paid_units // N` free cartons, where `paid_units` is counted like the minimum units (Σ min(qty, orderable qty) over the paid lines). The free cartons are of the **cheapest size in the order** (lowest unit price among the paid lines; a tie goes to the size with more paid units, then the lowest variant id). That size must have the stock for its paid units, any other free carton of it and these free ones; else the next-cheapest size that can; when no size can, no free carton is given and the cart shows a notice (`free_offer.notice`), never a blocker. Computed in `cart.services` next to `load_lines()` (`volume_offer`).
  - **Free-carton reward** (welcome or referral; a personal coupon with `discount_type` FREE_UNIT; `value` = its number of cartons, ADR 0003: `ReferralSettings.welcome_reward_quantity` / `reward_quantity` when it is created, 2 on staging): with a fixed free size it is applied without a size and uses that size (no category rule; any other `free_variant_id` is 422 FREE_VARIANT_UNAVAILABLE); else applied with the size the customer picks (`free_variant_id`: a variant sold at the cart's store, of the same product category as at least one paid line of the cart, so a water reward goes on a water order (PM, 2026-11-25)). Either way the size needs the stock for its paid units + the reward's cartons. It adds `value` free cartons of that size (reserved and committed together), gives no money off, takes the order's single coupon slot, stacks with the volume offer and needs the store's minimum paid cartons (at least 1). Statuses (derived): AVAILABLE; CLAIMED while its order is not finished; USED once the order is delivered (a failed delivery, DELIVERY_FAILED/RETURNED, also uses it up); EXPIRED. Cancellation (T5/T11/T12) and payment failure (T4) give it back (AVAILABLE again unless it has expired); nothing else does. Its usage limit (1) is re-checked on the locked coupon row at placement, so it is never used twice.
  - Free cartons cost ₹0. They are passed into `compute_bill()` separately and only add `free_items_value` (MRP × quantity) to `total_savings`: `item_total`, the fees and their thresholds, coupon minimums, the minimum order value, the COD limit, `grand_total` and the payment amount are what they would be without them. **Free cartons never count toward `min_order_units`.**
  - Placement stores them as `OrderItem` rows with `is_free` = true, `selling_price` = `line_total` = 0 and `free_source` VOLUME_OFFER / REWARD; the order's bill shows `free_items_value` (from those lines) and invoices list them at ₹0, marked "(free)" (their GST treatment is an open item for Jivo's accountant). Reorder never copies them; the cart computes its own.
- **Price changes** (ADR 0004 §2): staff change a bottle's price only through `catalog.services.set_variant_price` (MRP = selling price = the new price; refused while the variant has price tiers). Carts and checkout read the live price at once (a client still showing the old total gets `PRICE_CHANGED`); **placed orders keep their price snapshot**: nothing re-prices an order. A store `price_override` still wins at its store.
- Rounding: all amounts are rounded to 2 decimals, half-up. `grand_total` is not rounded to the rupee in v1.
- The same function is used for the cart display, order creation and partial-unavailability recalculation. The client never computes money.

### 6.3 Partial unavailability (T8a)
- Removed units → recalculate `item_total`. Coupon: keep the original discount, capped at the new `item_total` (customer is not penalised for store stock errors). Fees: recalculate, but **never increase** the amount payable.
- ONLINE: refund `old grand_total − new grand_total`. COD: the new amount due is shown to the rider.
- **Free cartons are fixed after ordering** (ADR 0002 §6, like the ADR 0001 prices): removing paid units keeps the free cartons already earned (never re-computed). A free carton the store cannot supply is dropped like any line (`quantity_unavailable`, its reservation released); it is ₹0, so the bill and refunds do not change. "Nothing left" (→ T12) counts paid units only: an order is never left with free cartons alone.
- **Implementation (Phase 4, PM default ⚠ to confirm with D-10):** "never increase" is applied per fee: each fee (delivery, small cart, handling) is recalculated and capped at the fee the order already had, so a fee that removing items would newly trigger (e.g. falling below free delivery) is not charged. Prices are the order's own snapshot; the tip is unchanged. Removing the last units does not leave an empty order: the whole order is cancelled (T12, reason `ITEMS_UNAVAILABLE`, full refund) and its lines keep their quantities. `Order.amount_paid` records what was captured, so refunds after a lower `grand_total` stay bounded by what was paid.

### 6.4 Refund policy (defaults, to be confirmed in D-10)
| Situation | Online paid | COD |
|-----------|-------------|-----|
| Customer cancels before packing | Full refund | Nothing due |
| Store/ops cancels | Full refund | Nothing due |
| Item unavailable | Refund difference | Reduced due |
| Delivery failed: customer not reachable / refused | Refund item value; delivery fee kept (configurable) | Nothing due; after 2 refused COD deliveries the user is blocked from COD (online only; DL-61 d; ops can lift it, and the count restarts) |
| Delivery failed: Jivo's fault (wrong address resolved by ops, rider issue) | Full refund | Nothing due |
| Late capture on a failed/cancelled order (T3a) | Full auto-refund | n/a |

Phase 4 defaults (D-10 not decided, DL-47): the table is implemented as written. "Full refund" on a cancellation = everything still refundable (after a T8a partial refund, the rest). The failed-delivery "item value" is implemented as everything still refundable minus the delivery fee when `REFUND_KEEP_DELIVERY_FEE_ON_CUSTOMER_FAULT` is true (tip and other fees refunded) — ⚠ to confirm. A cancelled COD order gets `payment_status` FAILED ("Not paid"). Staff refunds outside these rules (05 §3 Refund) are capped by what is still refundable.

## 7. Customer cancellation window
Allowed in `PAYMENT_PENDING`, `PLACED` and `ACCEPTED`. Blocked from `PACKING` onward (setting `CUSTOMER_CANCEL_UNTIL = ACCEPTED`). After that, the app shows "Contact support".

## 8. ETA (v1)

**Promised delivery time (owner request 2026-12-07; replaces the distance formula for the promise).**
- `Order.eta_at` (the promise) = the placement time + `AppConfig.delivery_promise_minutes` (admin setting, **default 1440 = 24 hours**, 10 min to 7 days; applies to orders placed after a change). Set at T2 (COD), T3 (online, at capture) and T2s (staff orders) by `orders.services.default_eta_at()`. A PAYMENT_PENDING order has no promise.
- **Staff may change it**, earlier or later, while the order is PLACED, ACCEPTED, PACKING or PACKED (before rider pickup): `orders.services.set_eta(order, eta_at, *, by_user, reason="")` (= `orders.store_ops.set_eta`), or in the accept step (`store_ops.accept_order(..., eta_at=...)`). Same roles and store scope as accepting (`orders.process_order`, 05 §3); another store's order is "not found". The new time must be in the future and at most 7 days ahead; from OUT_FOR_DELIVERY on (and before PLACED) it is refused with `INVALID_STATE_TRANSITION`. An unchanged time is a no-op. Each change writes audit `order.eta_changed` (before, after, status, reason length only) and emits `order.eta_changed`: the order socket and store board get `order.status` with the new `eta_at`, and the customer gets a push (no SMS) "Delivery time updated: Order X is now arriving by <IST time>".
- Serviceability (`GET /serviceability/`) shows the promise: `delivery_promise_minutes` and `delivery_promise_text` ("Delivery in 24 hours"); `eta_minutes` carries the same minutes for older apps. All three are null when not serviceable or closed.
- "Late" (reports: delivered after `eta_at`; live ops `is_delayed`: now past `eta_at`, or the live ETA past `eta_at` + grace) keep comparing with the promise, so with a 24-hour window an order is late only if it misses the (possibly staff-changed) promised time.

The live ETA below is unchanged:
```
eta_minutes = store.avg_prep_minutes
            + rider_to_store_minutes (0 if dispatch not started; else distance / avg speed)
            + store_to_customer_distance_km / avg_speed_kmph × 60
            + buffer (2 min)
```
- `avg_speed_kmph` is configurable (default 20). Distance is a straight line × a road factor (1.3).
- The serviceability ETA used the same formula with the typical rider wait until 2026-12-07; it now shows the configured promise (above). `stores.services.eta_minutes` keeps the formula.
- Recomputed on status changes and on each rider location update while out for delivery. Displayed as a range if confidence is low (v2).
- Terms (T-612, `apps.delivery.services.eta`): prep left = `avg_prep_minutes` minus the time since acceptance (or placement), 0 once PACKED; rider-to-store = the typical rider wait (`ETA_RIDER_WAIT_MINUTES`) while no rider is assigned, the rider's latest point to the store while ASSIGNED, 0 at the store; once picked up, rider's latest point to the drop + buffer (buffer only at the door). The live ETA is published (`order.eta`) and returned by `track/` (`live_eta_*`); `Order.eta_at` keeps the promise (placement + the configured window, or the time staff set).
- Road routes (T-821, `apps.maps`): when `GOOGLE_MAPS_SERVER_KEY` is set, the rider legs (rider -> store while ASSIGNED, rider -> drop once picked up) and the store -> drop leg use the Google Routes API duration (two-wheeler, traffic-aware) instead of straight line x road factor. Routes are cached: a rider leg is recomputed only after the rider moved `MAPS_ROUTE_RECOMPUTE_DISTANCE_M` (150 m) or every `MAPS_ROUTE_MAX_AGE_SECONDS` (120 s), never more often than `MAPS_ROUTE_MIN_INTERVAL_SECONDS` (20 s), and scaled by the straight-line progress in between; the store -> drop leg is cached per order. Without a key, on any provider error (then skipped for `MAPS_PROVIDER_COOLDOWN_SECONDS`) and in tests, the straight-line formula above applies unchanged. The placement promise (`eta_at`) and the serviceability promise use the configured window (above), not a route. No state, money or stock rule changes.

## 9. Notifications per transition

| Transition | Customer | Store console | Rider | Ops |
|------------|----------|---------------|-------|-----|
| T2/T3 → PLACED | Push + SMS "Order placed" | New-order alert (sound) | – | Board update |
| T4 PAYMENT_FAILED | Push | – | – | – |
| T6 ACCEPTED | Push | – | – | Board |
| Promised time changed (08 §8, no status change) | Push "Delivery time updated" | Board | – | Board |
| Offer created | – | – | Offer (FCM + WS) | – |
| Task ASSIGNED | (rider name shown in tracking) | Rider en route | – | Board |
| T8 PACKED | – | – | Push "Order ready" | Board |
| T8a items adjusted | Push + SMS with refund/new amount | – | Updated amount due | Board |
| T9 OUT_FOR_DELIVERY | Push (+SMS) with OTP | Handover done | – | Board |
| AT_CUSTOMER | Push "Rider has arrived" | – | – | – |
| T10 DELIVERED | Push + rating prompt | – | Earnings shown | Board |
| T15 DELIVERED (no rider) | Push + rating prompt (only with the app) | – | – | Board |
| T11/T12 CANCELLED | Push + SMS (+ refund info) | Alert | Offer withdrawn / task cancelled | Board |
| T13 DELIVERY_FAILED | Push | Expect return | Return instructions | **Alert** |
| Dispatch UNASSIGNED | – | – | – | **Alert** |
| Store not accepting within SLA (60 s) | – | Re-alert | – | **Alert** |
| Refund processed | Push + SMS | – | – | – |

## 10. Profit and loss (ADR 0005, user decisions 2026-12-05)

**Cost snapshot rule.** Like the price snapshot (§6.2), cost is copied at the moment it matters and never changed later:
- **Order placement** (T1, T2, T2s): every `OrderItem` (paid lines **and free cartons**) gets `unit_cost` = the variant's cost at that moment (`catalog.VariantCost`, the row with the latest `effective_from ≤ now`). No cost then → null ("cost missing"). T3 does not re-snapshot (the cost is the one at T1).
- **Stock loss rows:** `StockMovement` rows of type DAMAGE (manual damage, and damaged units of a returned order at T14) and AUDIT_ADJUSTMENT get `unit_cost` the same way.
- **Purchase price at inward** (ADR 0005 §8, owner decision 2026-12-07, option A): a stock INWARD (single adjustment, batch or CSV) may carry the purchase price per unit (excl. GST) and the supplier bill number. The INWARD `StockMovement` stores both (`unit_cost`, `bill_no`), and in the **same transaction** the price becomes the size's cost from that moment (a `VariantCost` row, source INWARD, `effective_from` = now, note "Inward <store> bill <no>", audited as `catalog.cost_set`). So orders placed after the inward snapshot it; orders placed before keep theirs. The newest price wins, whatever the store (one cost per size). A price at or above the selling price is saved with a warning. An inward without a price changes no cost. Store staff who may do inward may enter the price and see the last purchase price pre-filled (`catalog.costs.last_purchase_prices`: the newest priced inward, else the cost now); the purchase history (`inventory.services.purchase_history`), cost history and P&L stay owner-only.
- Costs are the same for every store and exclude GST. Nothing here changes prices, bills, stock or payment rules.
- Only when a snapshot is null does the P&L look the cost up in the history at the event time (placement for a line, the movement time for a loss), so a cost entered later with an earlier `effective_from` fills old gaps. A line with no cost either way is **left out of the margin** and counted (`missing_cost_lines`), never valued at 0.

**Gateway fee.** `Payment.gateway_fee` / `gateway_fee_tax` come from Razorpay's captured payment entity (`fee` includes GST, `tax` is its GST part): the `payment.captured` webhook (also when the verify call got there first), the expiry job's lookup and the COD UPI QR credit; after a verify, the `payments.record_gateway_fee` task asks `GET /payments/{id}` (retried 3 times, 60/120/180 s, while Razorpay has no fee yet or cannot be reached). Null for COD and old rows (counted as `payments_missing_fee`).

**Formula** (`apps.reports.pnl`, Decimal only, every amount **excluding GST**, rounded half-up to the paisa per line):
```
gross_sales     = Σ delivered paid units × selling price, without GST          (DELIVERED orders)
discounts       = the coupon share of those lines, without GST                  (invoice rule: pro rata to line value)
refunds         = PROCESSED manual refunds of those orders, without GST         (pro rata to the order's invoice taxable/total; then shared over the order's lines)
net_sales       = gross_sales − discounts − refunds
cogs            = Σ delivered units (paid + free cartons) × unit_cost            (lines with a cost)
gross_profit    = net_sales − missing_cost_sales − cogs                          (missing_cost_sales: after those lines' refund share)
gross_margin_%  = gross_profit / (net_sales − missing_cost_sales) × 100         (empty when the base is 0)
customer_fees   = delivery + small-cart + handling fees of those orders, without GST (INVOICE_FEE_GST_RATE)
rider_pay       = RiderEarning BASE + DISTANCE + INCENTIVE + PENALTY (tips excluded: passed to the rider)
gateway_fees    = Σ (gateway_fee − gateway_fee_tax) of captured payments
stock_losses    = Σ DAMAGE units × unit_cost
net_profit      = gross_profit + customer_fees − rider_pay − gateway_fees − stock_losses
```
- **Which orders:** only `DELIVERED` orders (T10 and T15), on the IST day of `delivered_at`; units = `quantity − quantity_unavailable` (T8a units were never sold; the T8a refund is already in the lower bill, so `item_unavailable` refunds are not subtracted again). SELF orders (§2.2) count like any other (no fees, no rider pay).
- **Tips** are neither income nor cost (passed to the rider).
- **DELIVERY_FAILED / RETURNED:** no sale and no COGS (good units went back on the shelf at T14). Their real costs still count on the day they happen: the rider's pay (earned at pickup, kept, §2 notes), the gateway fee of their payment and the DAMAGE of damaged returned units. A delivery fee kept on a customer-fault failure (§6.4) is ⚠ not counted as income yet. CANCELLED and PAYMENT_FAILED orders: only their gateway fees (Razorpay keeps the fee on a refund).
- **Dating:** each part on its own IST day: sales, COGS, discounts, refunds and fees by `delivered_at`; rider pay by `earned_at`; gateway fees by `captured_at`; stock losses by the movement's `created_at`. Month = the IST calendar month.
- **Store:** the order's store; rider pay by the task's order store, else (an incentive or penalty without a task) the rider's home store, else the store applied for; a payment by its order's store.
- **Refund share:** an order's manual refund (without GST) is shared over its lines pro rata to their net sales (after the coupon share; the last line with sales takes the rounding remainder). So a line without a cost is left out of the margin together with its part of the refund, and a refund never lowers the margin base of the costed lines for a sale that was excluded.
- **Missing data** is shown, never hidden: `missing_cost_lines` and `missing_cost_sales` (net sales of lines without a cost, left out of gross profit), `missing_cost_damage_units`, `payments_missing_fee`.
- **Product margin:** per size (and per store when split): units delivered (incl. free cartons), net sales (after the coupon and refund shares, without GST), cost, profit and margin % on the lines with a cost, plus the units without a cost; lowest margin first.
- **Who:** permission `reports.view_profit` (Super Admin and superusers only). ⚠ PM defaults to confirm: gateway fee without its GST (input tax credit assumed); AUDIT_ADJUSTMENT rows are snapshotted but not counted as stock loss.
