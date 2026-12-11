# Jivo Quick – To-do list

Last updated: 11 December 2026. Tick items off (`[x]`) as they are done.
The detailed project tracker is still `docs/task-tracker.md`; this file is the short, plain list.

## 1. Waiting on you (owner)

- [ ] **Send the v3 app files to developer@jivo.in**
  - The zip is ready: `apk_production_v3.zip` (129 MB, too big for email).
  - Upload it to Google Drive, then run `/mcp` → "claude.ai Gmail" → sign in, and tell Claude "done".
  - Claude then shares the Drive file and sends the email (message text is already written).
- [ ] **Upload the new apps to the Play Console** (version 1.1.2, code 22)
  - Files and steps: `apk_production_v3/README.txt`.
  - No Play forms need changes (no new permissions, no data-safety change).
- [ ] **iPhone (iOS) builds for 1.1.2** – needs a Mac (`mac-ios-setup` skill).
- [ ] **Tell the server team about 5 other Jivo sites that stopped opening** on 10 Dec
  (someone else changed the server's website setup): bi, www.bi, hr, sapportal, offer.jivomart.in. Not our sites.

## 2. Decisions to confirm (money rules we chose for now)

Staff orders, "pay later" and the customer ledger (decision log DL-87 and DL-88):
- [ ] A pay-later order can take payments at any time (before or after delivery).
- [ ] A pay-later rider order skips the cash-on-delivery checks (COD on/off, COD limit, COD-blocked customer).
- [ ] The minimum order value uses the custom (changed) price total.
- [ ] A cancelled pay-later order with money already received shows "needs settlement" until staff record a refund.
- [ ] When the final payment is by bank or cheque, the order's "paid at store by" field stays empty (the payment history keeps the method).
- [ ] Who may see the ledger: staff who make orders + Finance (view only). OK?

## 3. Server and security

- [ ] Live database connection is not encrypted (`POSTGRES_SSLMODE` is off; warning core.W002). Safe today because the database is on the same server; decide whether to turn it on or silence the warning.
- [ ] Jivo inputs still pending (see `docs/task-tracker.md`): Razorpay live keys + KYC + QR Codes API, GST/HSN data, and the other H-items.

## 4. Code improvements left from the code check (not urgent)

Backend / admin:
- [ ] Split very big files: `apps/orders/services.py` (~2,100 lines), `apps/cart/services.py` (~1,500), large admin files (`inventory`, `delivery`, `accounts`).
- [ ] Add a database index for "newest orders first" on the All orders page (needed once orders grow).
- [ ] Admin pages: accessibility check (keyboard, screen reader) and load heavy dashboard blocks lazily.
- [ ] Make tests faster on this PC (one-time test database template; today tests must run one at a time).
- [ ] Make the rider API field `pay_later` optional in the schema (the rider app works around it today).

Rider app:
- [ ] Review the battery-optimisation permission (Play may question it) and battery use of location tracking.
- [ ] Turn on app shrinking for the rider app (the customer app already has it).
- [ ] Move the fake test backend out of the release build.
- [ ] Split very big screens (task screen ~1,200 lines, online toggle ~970).

Customer app:
- [ ] Split very big screens (order detail, support tickets, addresses, cart).
- [ ] Measure test coverage (target 60% for logic code).
- [ ] Connect the new `reportError` hook to Crashlytics or Sentry.

## 5. Housekeeping

- [x] Removed 32 finished work copies (incl. `.worktrees/staff-orders` and `.worktrees/ledger`) on 11 Dec.
  10 are kept because they have unsaved changes or unmerged work (bhashsms, biz-app, cus-perf, cus-speed,
  email-otp, fix-admin, improve-be, msg91, order-back, qa).
- [x] `rider_app_v2/` folder: owner said keep it (it has changes not in the real rider app).
- [ ] Local test database (Redis) on this PC was stopped for low memory; start it again only when needed.
