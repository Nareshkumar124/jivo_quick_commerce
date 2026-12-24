# 09: Non-functional Requirements, Security & Compliance

## 1. Performance targets

| Area | Target |
|------|--------|
| API latency (read endpoints: home, catalog, cart) | p95 < 300 ms at expected load |
| API latency (order placement) | p95 < 800 ms (excluding the payment gateway UI) |
| Serviceability check | p95 < 150 ms |
| Rider location → customer map | < 5 s end to end |
| Offer delivery to rider | < 3 s from dispatch decision |
| Store new-order alert | < 3 s from PLACED |
| Customer app cold start (mid-range Android) | < 3 s to home with cached data |
| App size | Customer APK (per-ABI) < 30 MB; rider < 25 MB |
| Initial load capacity | 50 orders/min peak and 500 concurrent app sessions without degradation. Tested in Phase 8. |

Techniques: Redis caching of catalog/home per store (invalidated on change), `select_related`/`prefetch_related` everywhere (enforced with tests using `django_assert_max_num_queries`), DB indexes per [07 §3](07-data-model.md#3-key-indexes--constraints), CDN for images, image resizing (thumbnail sizes) at upload. Static files (admin, Ops Console) get content-hashed names in deployed settings (`ManifestStaticFilesStorage` via `apps.core.staticfiles`, T-817), so nginx can cache `/static/` for days and a deploy still serves the new files; the image build runs `collectstatic` with `DJANGO_STATIC_MANIFEST=true`. Slow Celery jobs (exports, invoice PDFs, purges) run on their own `slow` queue so they never delay dispatch, OTP or push (06 §5).

## 2. Availability & resilience
- Target 99.5% monthly uptime for the API in v1.
- Managed Postgres with automated daily backups + point-in-time recovery (7–30 days). **Restore tested in Phase 8.**
- Redis loss must not lose orders. Redis holds only cache, broker messages and ephemeral locations. Celery tasks are idempotent and critical jobs are re-derivable from DB state (e.g., `expire_unpaid_orders` scans the DB).
- Graceful degradation: if FCM/SMS fails, retry with backoff. If Redis is down, app config and the force-update/maintenance guard are read from the database; OTP sends/verifies are deliberately fail-closed (503 `SERVICE_UNAVAILABLE`), because OTP abuse limits live in Redis (Phase 1). If WebSockets fail, apps poll. If the maps SDK fails, show the address text plus an external navigation link.
- Health endpoints: `/health/live` and `/health/ready` (DB + Redis checks).

## 3. Security

### 3.1 Authentication & sessions
- OTP: 6 digits, 5-minute expiry, stored **hashed**, max 5 verify attempts per OTP, max 3 OTP sends per phone per 10 min and 10 per day, per-IP throttle. Since 2026-12-07 (fix/throttle), all settings: one send per phone per `OTP_SEND_COOLDOWN_SECONDS` (30 s, the app's resend timer), 5 per phone per hour, 200 sends per IP per day (plus 30 per hour), and a lockout after `OTP_VERIFY_WRONG_LIMIT_PER_HOUR` (10) wrong codes per phone per hour across codes (429 `OTP_RATE_LIMITED` until the hour ends; only wrong codes count). Email OTP sign-in (2026-11-28, admin switch per app) follows exactly the same rules, counted per email address; the code is never logged and the address only masked; only a **verified** email signs in, an unverified email on a profile never does; staff accounts cannot use email codes; fixed-OTP test emails (`OTP_TEST_EMAILS`) exist only outside production, like the test numbers. Test numbers with a fixed OTP are allowed **only** in non-production settings, plus an allow-list for app-store reviewers in production (D-15).
- Store-reviewer login (D-15, owner-approved 2026-11-28): `STORE_REVIEW_LOGINS="+91XXXXXXXXXX:NNNNNN,..."` lists the phones Google Play / Apple reviewers use, each with a fixed 6-digit code. For a listed phone the normal phone-OTP flow runs (customer and rider apps, every purpose incl. `delete_account`) but no SMS is sent and the configured code is the OTP; send, IP and attempt limits still apply. Allowed in production (unlike `OTP_TEST_NUMBERS`, which production still refuses). System check `accounts.E011` rejects bad entries, trivial codes (123456, 000000, straight runs) and numbers that are also test numbers. Every reviewer request/verify writes an INFO audit line (`apps.accounts.review_login`, masked phone, purpose, app; never the code). **Email entries** (2026-11-28) such as `reviewer@jivo.in:482913` work the same on the email OTP path (no email sent, any purpose, both apps; key case-insensitive, ASCII only; audit line shows the masked email), because production may offer email sign-in only. Share the code only in the store-console review notes. **To turn it off,** empty `STORE_REVIEW_LOGINS` and restart the backend; change the code after each review if it may have leaked.
- JWT: access 15 min, refresh 30 days with rotation + blacklist. Logout and account deletion revoke all refresh tokens.
- Staff: strong passwords or SSO (Jivo Auth), session expiry, login throttling (django-axes or equivalent), optional 2FA for admin roles. Phase 1: django-axes locks a username + IP pair after 5 failures for 15 minutes (case-insensitive usernames; settings `AXES_FAILURE_LIMIT`, `AXES_COOLOFF_MINUTES`). P8 (T-814, DL-59): the lockout is also per username whatever the IP, so rotating IPs cannot brute-force one account (trade-off: anyone who knows a staff email can lock it for the cool-off; staff TOTP is the admin track's part of DL-59). Deployed settings also require `NUM_PROXIES >= 1` and a `JWT_SIGNING_KEY` distinct from `DJANGO_SECRET_KEY` (check `accounts.E005`); OTP codes are hashed with `OTP_HASH_KEY` or a key derived from `DJANGO_SECRET_KEY` under its own label (`accounts.E006`); OTP per-IP limits count unparseable client IPs in one shared bucket; outbound Razorpay, Twilio and MSG91 calls never follow redirects.
- Staff two-step sign-in (OWASP H2, DL-59, DL-70; interim until Jivo SSO, D-04): TOTP with django-otp 1.7.5 for superusers, Super Admin, Finance, Support, Catalog Manager and Store Manager, plus Ops / Dispatch when `STAFF_MFA_INCLUDE_OPS` is on (`STAFF_MFA_ENFORCED`; on in staging and production, off on the local dev and QA servers by `.env`). Store Staff stays password-only (packing only). Enforced on every `/admin/` and `/ops/` page except the exact login, logout, enrolment and CSP-report URLs (the ops live WebSocket applies the same rule, backend); wrong codes are throttled (`OTP_TOTP_THROTTLE_FACTOR` / `OTP_STATIC_THROTTLE_FACTOR` = 5 s, doubling). **First setup needs a Super Admin** (DL-70, ⚠ PM default pending Jivo): knowing the password is not enough to enrol. A Super Admin runs "Allow two-step sign-in setup" in Staff users (or, for the very first Super Admin, `manage.py allow_mfa_setup <email>` on the server), which creates an unconfirmed device; the person scans its QR code at their next sign-in. An allowed setup lapses after `STAFF_MFA_SETUP_ALLOW_HOURS` (default 72, ⚠ PM default pending Jivo); the page then says "Ask a Super Admin" again. Confirming re-checks the device under a lock (a concurrent reset gives the 403 page). Without one, the setup page says "Ask a Super Admin" and creates nothing. A Super Admin resets a lost device (this also ends that person's existing sessions; done for the database session engine, which is the default here, and an accepted risk if `SESSION_ENGINE` is changed to one that cannot be searched by user), then allows a new setup (both audited: `staff.mfa_reset`, `staff.mfa_setup_allowed`). The TOTP key is shown only to the person setting up, never to the Super Admin. **Known limitation:** django-otp stores the 10 recovery codes (`otp_static` tokens) in plain text in the database, unlike passwords. Treat the `otp_static_statictoken` table as a secret (DB access, backups), and reset a user's device if a backup leaks.
- Staff panel Content-Security-Policy (OWASP L7): report-only on `/admin/` and `/ops/`, reports to `/ops/csp-report/` (size-limited, rate-limited per IP, sanitised, logged at INFO); enforced (`CSP_REPORT_ONLY=False`) after a week of clean reports. `'unsafe-eval'` remains until Alpine's CSP build replaces the standard one.

### 3.2 Authorisation
- Object-level permission checks on every endpoint: customers see only their own orders/addresses/tickets, riders only their own tasks/offers, store staff only their stores.
- Querysets are always filtered by the requester (never "fetch by id then check"). Tests include **IDOR tests**: user A requesting user B's resources must get 404.
- The customer's phone/address is revealed to a rider only after acceptance and hidden again 1 hour after task completion.

### 3.3 Data protection
- HTTPS everywhere (HSTS). Secure cookies. CSRF on the staff panel.
- Secrets in environment variables / a secrets manager. `.env` files are never committed. Separate keys per environment.
- **Firebase service-account key (FCM push, D-19).** The JSON key is a secret: it is read only from the file at `FCM_CREDENTIALS_FILE`, never put in an env var, the repo (`.gitignore` covers Firebase keys), images, logs or CI output. One Firebase project and key per environment (dev `jivo-quick`; staging and production their own). On the dev PC it lives in `%USERPROFILE%\.config\jivo-quick-commerce\firebase\<env>\`; on servers it is a read-only mounted secret file (mode 0400/0440, readable by the app user only) for the `web`, `worker` and `beat` containers. The key's IAM role should be limited to sending messages (Firebase Cloud Messaging API Admin), not project owner. Check `notifications.E002` validates the file without printing it; push logs carry only masked device tokens and never message bodies (they can hold a delivery OTP). Rotate by uploading a new key, swapping the file and restarting the processes (the cached token is per process), then deleting the old key in the Google Cloud console.
- **Push texts on the lock screen.** Android pushes whose text carries order numbers, amounts or the delivery OTP (customer order events, rider task and cash pushes) use `visibility: PRIVATE`. iOS has no per-notification equivalent, so the APNs alert of `order.out_for_delivery` is generic ("Your order is out for delivery. Your delivery OTP is in the app.") and never carries the OTP; the app shows the OTP on the order screen. `check --deploy` warns (`notifications.W001`) when a deployed environment runs with push disabled.
- Bank account numbers and KYC document numbers encrypted at field level. KYC files in a **private** bucket with short-lived signed URLs, viewable only by authorised staff.
- PII is minimised in logs (phone numbers masked). Sentry scrubbing configured.
- **App usage events (2026-12-24).** We keep first-party usage events (screens and funnel steps, `POST /api/v1/events/`, `analytics.AppEvent`) for **180 days**, then delete them daily. No third-party analytics SDK. No PII: only whitelisted props keys with short scalar values are stored, strings that look like a phone number or an email are dropped, the device id is a random per-install id (not a hardware or advertising id), and an anonymised account's events lose their user link. Flood bound (defaults, fail open): 12 batches/min per device or user (≤ 600 rows/min) and 120 batches/min per IP (worst case ≤ 6,000 rows/min per IP, 50 events per batch); a sustained flood from one IP is therefore at most ~8.6 M rows/day before the 180-day purge, so nginx's per-IP API limit and alerting on table growth stay the outer guard. The privacy policy and the Play data-safety form should mention "app activity (app interactions), not shared, deleted after 180 days".
- Django security settings checked with `manage.py check --deploy` in CI for production settings.

### 3.4 Payments
- Razorpay signature verification on checkout callbacks and webhooks (webhook secret).
- The amount is always taken from the server-side order, never from the client.
- Idempotency on order placement and webhook processing.

### 3.5 Mobile app security
- Tokens in `flutter_secure_storage` (Keystore/Keychain).
- Release builds use `--obfuscate --split-debug-info`. Debug logging is off in prod.
- No secrets in the app binary, except public keys (Razorpay key_id, Maps API key restricted by package name + SHA-1 / bundle ID).
- Optional: certificate pinning (decide in Phase 8). Root/jailbreak detection for the rider app (optional).

### 3.6 Uploads
- Validate type (magic bytes) and size (images ≤ 5 MB). Strip EXIF on product images. Store under random keys.

### 3.7 Security testing
- Dependency scanning in CI (`pip-audit`, `dart pub outdated`/OSV).
- OWASP API Top 10 review in Phase 8, plus basic penetration testing of auth, IDOR, payment and webhook endpoints.

## 4. Compliance (India)

| Item | Requirement | What the system does | Owner / lead time |
|------|-------------|----------------------|-------------------|
| **GST invoicing** | Tax invoice per order with seller GSTIN, invoice number series per FY, HSN, taxable value, CGST+SGST (intra-state) or IGST (inter-state), place of supply | Invoice model + PDF per [07 §2.6](07-data-model.md#26-orders-orders). Credit notes for refunds after invoicing. GST report for GSTR-1. | Jivo Finance confirms GSTINs, HSN codes, GST rates per product, **GST treatment of delivery/handling fees and tips**, and whether e-invoicing applies (D-12). Needed by **Phase 4**. |
| **FSSAI** | Food business licence displayed; product labelling info available to the buyer | Store FSSAI licence on invoices and in the app footer/about. Product detail shows mandatory label info (ingredients, nutrition, veg mark, manufacturer, best before guidance). | Jivo regulatory. Data needed by **Phase 2**. |
| **Legal Metrology (Packaged Commodities)** | E-commerce listings must show MRP, net quantity, manufacturer/packer, country of origin, consumer care details | Product attributes fields + product detail screen | Jivo catalog team, **Phase 2** |
| **Consumer Protection (E-Commerce) Rules** | Grievance officer details, return/refund/cancellation policy, seller details, total price breakdown | CMS pages + checkout bill breakdown + grievance officer on the support screen | Jivo legal, **Phase 7** |
| **TRAI DLT** | Transactional SMS (OTP, order updates) must use a registered entity, sender ID (header) and templates | SMS templates store the DLT template id. OTP sends fail if the template is not registered. With Twilio (`TwilioSmsBackend`, D-02) the DLT entity, sender header and template are registered on the Twilio account (Messaging Service), and the message text must match the registered template exactly; a Twilio **trial** account only delivers to verified numbers. With MSG91 (`Msg91SmsBackend`, T-815) each DLT template is bound to a MSG91 flow on the MSG91 panel (`MSG91_FLOW_IDS` maps DLT id to flow id); the backend sends the template variables (never the rendered text), and each variable value must fit the DLT `{#var#}` limit (30 characters). | **Jivo must register in Phase 0.** Approval can take days to weeks. |
| **DPDP Act 2023** | Consent, purpose limitation, data principal rights (access, correction, erasure), breach handling | Consent at login (the accepted Terms & Privacy version and time are stored on the user from Phase 1), privacy policy, account deletion flow, retention policy ([07 §4](07-data-model.md#4-data-retention)), location tracking only while online | Jivo legal reviews the privacy policy, **Phase 7** |
| **Google Play policies** | In-app account deletion + web deletion link; **background location declaration** with video for the rider app; data safety form | Deletion flow (Phase 1); foreground service + prominent disclosure screen for rider location (Phase 5) | Play Console access by **Phase 5** |
| **Apple App Store** | Account deletion in-app; privacy nutrition labels; demo account for review | Reviewer test login (D-15) | Apple Developer account by **Phase 6** |
| **RBI / payments** | Card data never touches our servers | Razorpay hosted checkout / SDK only | Razorpay KYC and live keys by **Phase 7** |
| **Rider KYC** | Identity verification, safe storage of Aadhaar (masked) | Masked numbers, private storage, restricted access | Jivo HR/Ops policy (D-14) |

## 5. Observability
- **Errors**: Sentry for backend + both apps (release + environment tagged).
- **Logs**: structured JSON with request id, user id (hashed), order id. Centralised log store (cloud-native).
- **Metrics**: request rate/latency/error per endpoint, Celery queue depth and task failures, orders per state, dispatch time, online riders, WebSocket connections.
- **Alerts**: API 5xx rate, queue backlog, payment webhook failures, no orders placed in X minutes during open hours, DB CPU/storage.
- **Business monitoring**: the ops dashboard alerts panel (SLA breaches).

## 6. Accessibility & localisation
- Apps follow platform accessibility basics: semantic labels, scalable text, contrast AA.
- All user-facing strings are in Flutter ARB files from day one (English in v1), so Hindi can be added later without code changes.
- Currency and date formats use the `en_IN` locale.

## 7. Maintainability
- Code style enforced in CI: `ruff` (Python), `flutter analyze` with lints (Dart).
- Backend service layer + tests per [10-testing-strategy.md](10-testing-strategy.md). Minimum coverage gates.
- Conventional Commits. PRs need review and green CI. `main` is always deployable to staging.
- ADRs (architecture decision records) in `docs/adr/` for any decision that changes these docs.
