# 07: Data Model

Database: **PostgreSQL + PostGIS**. All tables have `id` (bigint auto, or UUID where noted), `created_at` and `updated_at` unless stated otherwise.
Money fields: `DecimalField(max_digits=12, decimal_places=2)`. Geo fields: SRID 4326.

## 1. Entity-relationship overview

Updated in Phase 2 (T-204), refreshed in the P2 follow-ups (2026-11-10) to match the models of every app built so far (P0-P8): key relations only. Not shown: the simple-history `Historical*` tables, the `Customer` proxy of `User`, and the many staff `User` foreign keys (`created_by`, `reviewed_by`, `approved_by`, `recorded_by` and so on). `OTPRequest` has no foreign key: it is linked to a user by phone (dotted line). Entities without lines stand alone (configuration, logs, templates).

```mermaid
erDiagram
    %% accounts, cms (P1)
    USER ||--o{ ADDRESS : has
    USER ||--o{ DEVICE : registers
    USER |o..o{ OTP_REQUEST : "same phone (no FK)"
    APP_CONFIG ||--o{ APP_VERSION_POLICY : "per app + platform"
    USER ||--o| RIDER : "may be"
    USER ||--o{ STAFF_STORE_ACCESS : "staff scoped to"
    DARK_STORE ||--o{ STAFF_STORE_ACCESS : ""
    %% stores, catalog, inventory (P2)
    USER |o--o{ SERVICEABILITY_REQUEST : "notify me"
    DARK_STORE ||--|| PRICING_CONFIG : has
    DARK_STORE ||--o{ STORE_TIMING : opens
    DARK_STORE ||--o{ STORE_INVENTORY : stocks
    CATEGORY |o--o{ CATEGORY : parent
    CATEGORY ||--o{ PRODUCT : contains
    PRODUCT ||--o{ PRODUCT_VARIANT : "sold as"
    PRODUCT ||--o{ PRODUCT_IMAGE : shows
    PRODUCT_VARIANT |o--o{ PRODUCT_IMAGE : "own images"
    PRODUCT_VARIANT ||--o{ STORE_INVENTORY : ""
    DARK_STORE ||--o{ STOCK_MOVEMENT : "ledger (store + variant)"
    PRODUCT_VARIANT ||--o{ STOCK_MOVEMENT : ""
    COLLECTION ||--o{ COLLECTION_ITEM : lists
    PRODUCT_VARIANT ||--o{ COLLECTION_ITEM : ""
    DARK_STORE }o--o{ COLLECTION : "shown at (empty = all)"
    DARK_STORE }o--o{ BANNER : "shown at (empty = all)"
    TRENDING_SEARCH
    %% cart, promotions, orders, payments (P3-P4)
    USER ||--o| CART : owns
    DARK_STORE ||--o{ CART : "scoped to"
    CART ||--o{ CART_ITEM : contains
    PRODUCT_VARIANT ||--o{ CART_ITEM : ""
    COUPON |o--o{ CART : "applied to"
    DARK_STORE }o--o{ COUPON : "valid at (empty = all)"
    COUPON ||--o{ COUPON_REDEMPTION : used
    USER ||--o{ ORDER : places
    DARK_STORE ||--o{ ORDER : fulfils
    ORDER ||--o{ ORDER_ITEM : contains
    PRODUCT_VARIANT ||--o{ ORDER_ITEM : ""
    ORDER ||--o{ ORDER_STATUS_HISTORY : logs
    ORDER ||--o{ STOCK_RESERVATION : holds
    ORDER |o--o{ STOCK_MOVEMENT : "sale / return"
    ORDER ||--o| COUPON_REDEMPTION : applies
    ORDER ||--o{ PAYMENT : "paid by"
    PAYMENT ||--o{ REFUND : "refunded by"
    ORDER ||--o| INVOICE : billed
    DARK_STORE ||--o{ INVOICE_SEQUENCE : "numbers invoices"
    PAYMENT_WEBHOOK_EVENT
    %% delivery (P5)
    DARK_STORE ||--o{ RIDER : "preferred / home store"
    ORDER ||--o| DELIVERY_TASK : "delivered via"
    DARK_STORE ||--o{ DELIVERY_TASK : dispatches
    RIDER |o--o{ DELIVERY_TASK : performs
    DELIVERY_TASK ||--o{ DELIVERY_OFFER : offered
    RIDER ||--o{ DELIVERY_OFFER : receives
    DELIVERY_TASK ||--o{ COD_QR : "COD UPI QR"
    PAYMENT |o--o| COD_QR : "paid through"
    RIDER ||--o{ RIDER_DOCUMENT : uploads
    RIDER ||--o{ RIDER_SHIFT : works
    RIDER ||--o{ RIDER_LOCATION : pings
    RIDER ||--o{ RIDER_CASH_LEDGER : holds
    RIDER ||--o{ RIDER_EARNING : earns
    DELIVERY_TASK |o--o{ RIDER_EARNING : "pays for"
    RIDER ||--o{ PAYOUT : "paid via"
    PAYOUT |o--o{ RIDER_EARNING : settles
    EARNING_RULE
    %% ratings, support, notifications, CMS, reports, audit (P6-P8)
    ORDER ||--o{ RATING : rated
    RIDER |o--o{ RATING : "rider stars"
    USER ||--o{ SUPPORT_TICKET : raises
    ORDER |o--o{ SUPPORT_TICKET : about
    DELIVERY_TASK |o--o{ SUPPORT_TICKET : "rider ticket"
    PAYOUT |o--o{ SUPPORT_TICKET : "rider ticket"
    SUPPORT_TICKET ||--o{ TICKET_MESSAGE : thread
    SUPPORT_TICKET ||--o{ TICKET_ATTACHMENT : photos
    CANNED_REPLY
    USER ||--o{ NOTIFICATION : receives
    NOTIFICATION_TEMPLATE
    PAGE
    FAQ
    USER ||--o{ REPORT_EXPORT : requests
    USER |o--o{ AUDIT_LOG : actor
```

## 2. Entities

### 2.1 Accounts (`accounts`)

**User** (custom `AUTH_USER_MODEL`, created in Phase 0 before the first migration)
| Field | Type | Notes |
|-------|------|-------|
| phone | char(15), unique, nullable | E.164 (`+91XXXXXXXXXX`). Login identifier for customers and riders. Validated as `+` and 7–14 digits (fits char(15)); blank is stored as NULL. Phase 1 adds the +91 rule for OTP login. |
| email | email, nullable, unique when set | Staff login. Stored lowercase (case-insensitive login and uniqueness); blank is stored as NULL. It is the Django `USERNAME_FIELD`, because only staff log in with a password (sessions); phone OTP login (P1) does not go through the password backend. Since 2026-11-28 customers and riders can also sign in with an email OTP once the email is verified. |
| email_verified_at | datetime, nullable | Added 2026-11-28: when the user proved they own `email` with an email OTP (email sign-in, `me/email/verify/`) or staff marked it (`contact.mark_email_verified`). Only a verified email signs in with email OTP. Cleared by the model whenever `email` changes (any writer: profile, admin, shell) unless the same save stamps a new time. An email sign-up has a verified email and `phone` NULL until a phone is added. |
| name | char(120) | |
| business_category | FK BusinessCategory, nullable, SET_NULL | Added 2026-11-26 (03 §2.2): the customer's kind of business, from the complete-profile screen. Optional. Cleared on anonymisation. |
| business_name | char(120), blank | Added 2026-11-26: optional shop / business name. Cleared on anonymisation. |
| profile_completed_at | datetime, nullable | Added 2026-11-26: set the first time the user submits the complete-profile screen (a `PATCH /me/` with `name`, `business_category` or `business_name`). Migration `accounts.0009` set it for every user that existed before, so only new sign-ups are asked. |
| profile_prompt_skipped_at | datetime, nullable | Added 2026-11-26: set when the user taps Skip on that screen (first time kept). The API's `is_profile_complete` is true when either this or `profile_completed_at` is set. |
| is_active, is_staff, is_superuser | bool | Django standard |
| auth_id | char(64), nullable, unique | Link to the Jivo Auth identity if adopted for staff (D-04). Reserved in Phase 0: read-only in the admin, set only by the Jivo Auth integration. |
| marketing_opt_in | bool | Promotional push consent |
| deleted_at | datetime, nullable | Set on account deletion. PII is anonymised by a job. A login within the grace period clears it (account restored). |
| deletion_reason | char(500) | Optional feedback given on deletion. Cleared on restore and on anonymisation. |
| anonymised_at | datetime, nullable | Set when `anonymise_deleted_accounts` erased the personal data (makes the job idempotent). |
| terms_version, terms_accepted_at | char(32), datetime | DPDP consent: the Terms & Privacy version accepted at OTP login and when; updated whenever the version changes. |
| cod_blocked | bool, default false | Added in Phase 3 (PM default): cash on delivery is not offered (08 T2; the cart shows COD `NOT_ALLOWED`). Set by ops for now; repeated refused deliveries set it from Phase 5. |

**BusinessCategory** (added 2026-11-26, 03 §2.2): `name` (char(80), unique), `slug` (unique), `sort_order`, `is_active`. Admin-editable; the app lists only active ones. Defaults seeded by migration `accounts.0009` and `seed_demo`: Retail shop, Restaurant / Café, Hotel, Office, Hospital / Clinic, School / College, Home use, Other. Deleting one sets its users' `business_category` to null; deactivate instead.

**OTPRequest**: `phone`, `email` (added 2026-11-28: exactly one of the two is set, the other is ""; email lowercase), `app` (customer/rider), `purpose` (login/delete_account; added in Phase 1 for the OTP-confirmed account deletion; 2026-11-28 adds the internal `add_phone` and `verify_email`), `code_hash` (never plain: HMAC-SHA256 keyed with the secret key; an email OTP hashes `email:<address>` in place of the phone), `expires_at` (5 min), `attempts`, `verified_at`, `sms_sent_at` (keeps `send_otp_sms` idempotent), `email_sent_at` (keeps `send_otp_email` idempotent, 2026-11-28), `ip`, `user_agent`. Indexes `(phone, app, purpose, -created_at)` and `(email, app, purpose, -created_at)`.

**Device**: `user`, `app` (customer/rider), `platform`, `fcm_token` (unique), `app_version`, `is_active`, `last_seen_at`.

**Address**: `user`, `label` (home/work/other), `custom_label`, `receiver_name`, `receiver_phone`, `house`, `building_street`, `landmark`, `area`, `city`, `state`, `pincode`, `location` (Point), `is_default`, `is_deleted`. **Until PostGIS is available (Phase 2), `location` is stored as `lat`/`lng` `Decimal(9,6)` columns**; Phase 2 migrates them to the Point field. The API shape (`lat`, `lng` numbers) does not change. The API's `is_serviceable` flag (Phase 2) is computed on read from the active stores' service areas, not stored.

**StaffStoreAccess**: see 2.2 (built in Phase 2, in the `stores` app).

**Customer** (proxy of User, non-staff users): exists only to give the Customers admin its own permissions (support/ops can block customers without editing staff accounts). Custom permission `anonymise_customer` (P2 R3, DL-35: Super Admin only). Phone, OTP and PIN code validators accept ASCII digits only (`[0-9]`, BUG-0002; migrations `accounts.0005`, `cms.0002`, `stores.0002` change validators only, no SQL).

### 2.2 Stores (`stores`)

**DarkStore**: `code` (unique, e.g., `DEL-01`), `name`, `address`, `city`, `state`, `pincode`, `location` (Point), `service_area` (MultiPolygon, GiST index), `is_active`, `is_accepting_orders` (temporary close), `avg_prep_minutes`, `phone`, `gstin`, `fssai_license_no`, `invoice_prefix` (unique), `auto_accept_orders` (bool), `dispatch_radius_km`, `priority` (overlap tie-break: the lower number wins; added in Phase 2).

**StoreTiming**: `store`, `weekday` (0 = Monday … 6), `opens_at`, `closes_at` (IST wall-clock, `closes_at > opens_at`). Several rows per day are allowed (split shifts). A window past midnight is two rows (`…–23:59`, which runs to midnight, and `00:00–…`). A store with no rows is never open.

**PricingConfig** (1:1 store): `min_order_value`, `delivery_fee`, `free_delivery_threshold`, `small_cart_fee`, `small_cart_threshold`, `handling_fee`, `cod_enabled`, `cod_max_order_value`, `min_order_units` (default 0 = off; fewest units per order, any mix of items, e.g. 5 cartons; added 2026-11-13) and `order_unit_label` (plural, default "items"; both also database defaults for deploy and rollback safety), `free_unit_every` (ADR 0002, 2026-11-25, migration `stores.0006`: the volume offer, 1 free carton for every N paid; default 0 = off, also a database default; GGN-01 uses 10), `free_unit_variant` (ADR 0003, 2026-11-26, migration `stores.0007`: FK ProductVariant, nullable, PROTECT; the size every free carton uses, volume offer and rewards; empty = the ADR 0002 rules, cheapest size in the order and the customer's pick for a reward; `clean()` refuses a size with no stock row at the store; GGN-01 points it at the 1 L × 12 carton, `seed_demo` fills it when empty). Defaults are the D-09 values since Phase 3 (99 / 25 / 299 / 15 / 149 / 0 / COD on / 2000; PM default ⚠); migration `stores.0004` gives them to rows still at the old all-zero defaults and leaves edited rows alone. A store without a row is billed with the defaults.

**ServiceabilityRequest**: `location` (Point), `user` (nullable), `phone` (nullable), `address_text`.

**DeliveryPincode** (added 2026-11-26, ADR 0004 §1): `store`, `pincode` (6 digits, `pincode_validator` + check constraint), `area_name` (optional label shown to customers), `is_active`, timestamps; unique (`store`, `pincode`); permission `stores.manage_delivery_pincodes` (Super Admin only). A store with **any** rows is in **pincode mode**: an address is served only when its pincode is an active row of that store, and the location check uses the active pincodes' outlines (below, widened 250 m) instead of `service_area`. A store with no rows keeps the service-area rule. Changed only through `apps.stores.services.add_delivery_pincode` / `update_delivery_pincode` / `set_delivery_pincode_active` (audited).

**PincodeBoundary** (added 2026-11-26, ADR 0004 §1): `pincode` (unique), `geom` (MultiPolygon, 4326), `source`, timestamps. Approximate pincode outlines loaded with `manage.py import_pincode_boundaries` (dry run unless `--commit`; the bundled `apps/stores/data/pincodes_delhi.geojson` holds 95 Delhi pincodes from data.gov.in only, GODL-India, because the repo is public; a merged data.gov.in + GSDL file is kept outside the repo and loaded with `--file ... --source datagov+gsdl`; see the README next to it).

**StaffStoreAccess**: `user`, `store`, unique together. Lives in the `stores` app (not `accounts`), so accounts does not depend on stores (migration `stores.0001_initial`). Scope staff querysets with `apps.stores.services.stores_for(user)`: superusers and the global roles see every store; anyone in a store role (Store Manager / Store Staff) only theirs, even with an extra group; unknown groups or no role: none (05 §3). Grant and revoke with `grant_store_access()` / `revoke_store_access()`.

> Overlapping service areas: if a point falls inside several active stores' polygons, choose the **nearest open** store (tie-break by `priority` field on DarkStore).

### 2.3 Catalog (`catalog`)

**Category**: `name`, `slug` (unique), `parent` (self FK, null = top level), `image`, `sort_order`, `is_active`. **Two levels in v1** (top-level and sub-categories; the API publishes no deeper tree, Phase 2 R1). Slugs are never all digits, because `?category=` takes an id or a slug.

**Product**: `name`, `slug` (unique, never all digits), `category`, `brand` (default "Jivo"), `short_description`, `description` (**plain text**, paragraphs separated by a blank line; changed from "rich text" in Phase 2 R1 so the app needs no HTML renderer), `highlights` (JSON list), `attributes` (JSON, the label information of 09 §4; keys published in the API: `ingredients`, `nutrition` = `{columns: [str], rows: [{name, values: [str], is_sub_row}]}`, `shelf_life`, `storage_instructions`, `country_of_origin`, `manufacturer`, `marketer`, `importer`, `consumer_care`, `fssai_license_no`), `is_veg`, `hsn_code`, `gst_rate` (e.g., 5.00), `search_keywords`, `is_active`, `sort_order`.

**ProductVariant (SKU)**: `product`, `sku` (unique), `name` (e.g., "1 L"), `net_quantity` (as on the pack, e.g. "2 x 1 L"; Legal Metrology, added in Phase 2 R1), `unit_value` + `unit` (for "₹/100 ml" display: the API's `unit_price {amount, per}`), `mrp`, `selling_price` (≤ mrp), `max_qty_per_order` (default 30,000, at most 1,00,000; raised 2026-12-17 from a default of 5 so staff bulk orders fit), `min_qty_per_order` (default 1, also as a database default so the previous release can still insert rows during a deploy or rollback; ≥ 1 and ≤ `max_qty_per_order`, both DB check constraints; added 2026-11-13 for items sold only in bulk, e.g. at least 5 water cartons; see 08 §6.1), `barcode`, `sap_item_code` (nullable), `weight_grams`, `is_active`, `sort_order`.

**VariantCost** (added 2026-12-05, ADR 0005, migration `catalog.0008`): `variant` (FK, PROTECT, related name `costs`), `unit_cost` (₹, **excluding GST**, 12.2, > 0: check `variantcost_unit_cost_positive`), `effective_from` (datetime, UTC), `source` (MANUAL / CSV / INWARD; INWARD = a purchase price at stock inward, ADR 0005 §8, migration `catalog.0009`), `note` (≤ 200), `created_by` (SET_NULL), `created_at`. No store column: one cost per size for every store (user, 2026-12-05). A history, **append-only** (the model and its querysets refuse updates and deletes; a mistake is corrected by a new row). The cost at time *t* is the row with the latest `effective_from ≤ t`, newest row first on a tie (`catalog.costs.cost_at`). Index (`variant`, −`effective_from`, −`id`). Its model permissions (`add/view_variantcost`) belong to Super Admin only (ADR 0005 §6).

**VariantPriceTier** (added 2026-11-13, ADR 0001): `variant` (FK, `price_tiers`), `min_order_units` (≥ 1), `price` (> 0, ≤ the variant's `mrp`: checked in `clean()` and when the MRP changes), with history. Unique (`variant`, `min_order_units`). A volume (slab) price: see 08 §6.2. No tiers = the normal price. Set by `manage.py set_price_tiers` or the admin inline.

**ProductImage**: `product`, `variant` (nullable), `image`, `alt_text`, `sort_order`, `source_sha256` (SHA-256 of the source file, set only by `import_catalog_images`; empty for admin uploads). Unique (`product`, `variant`, `source_sha256`) where `source_sha256` is not empty, with NULL variants counted as equal (`productimage_source_unique`, PostgreSQL 15+ `NULLS NOT DISTINCT`).

**Collection**: `name`, `slug`, `show_on_home`, `sort_order`, `is_active`, `stores` (M2M, empty = all). At most 100 items (the collection page is not paginated).
**CollectionItem**: `collection`, `variant`, `sort_order`.

**Banner**: `title`, `image`, `link_type` (category/collection/product/url/referral/none), `link_value`, `audience` (ALL default / NEW_CUSTOMERS / RETURNING_CUSTOMERS), `stores` (M2M, empty = all), `starts_at`, `ends_at`, `sort_order`, `is_active`.

**TrendingSearch** (added in Phase 2): `term` (unique), `sort_order`, `is_active`. Admin-defined trending searches (03 §2.7), returned by `search/suggest` for a blank query.

Images (`Category.image`, `ProductImage.image`, `Banner.image`) are public media (`STORAGES["public"]`), validated by content (JPEG/PNG/WebP, ≤ 5 MB, ≥ 200 px), EXIF-stripped, normalised to WebP under random keys, with 256/512/1024 px renditions made on save (09 §1, §3.6). Product and category images are padded to a white square.

### 2.4 Inventory (`inventory`)

**StoreInventory**: unique (`store`, `variant`). Fields: `on_hand` (int ≥ 0), `reserved` (int ≥ 0), `low_stock_threshold`, `is_available` (manual kill switch), `price_override` (nullable), `rack_location` (nullable).
`available = on_hand − reserved`. DB check constraints enforce `on_hand ≥ 0`, `reserved ≥ 0` and `reserved ≤ on_hand`. `on_hand`/`reserved` can be written only inside `apps.inventory.models.stock_write()`, which only the inventory (and, from Phase 3, reservation) services open: `save()` and `QuerySet.update()` refuse them elsewhere (P2 R3). Quantities per adjustment, CSV line or count are at most 1,000,000. `price_override` applies only when it is above 0 and at most the variant's MRP: an MRP edit below an existing override is refused, and an override left above the MRP is ignored (the variant's `selling_price` is used) in both `effective_price()` and the catalog's SQL.

**StockReservation** (built in Phase 3 R2a): `order`, `store`, `variant`, `quantity` (≥ 1), `status` (ACTIVE/COMMITTED/RELEASED), `expires_at` (online orders: the payment window end; null for COD). Unique (`order`, `variant`); indexes (`status`, `expires_at`) and (`store`, `variant`, `status`). ACTIVE reservations of a (store, variant) sum to `StoreInventory.reserved`.

**StockMovement** (append-only ledger; the model and its querysets refuse updates and deletes): `store`, `variant`, `delta` (+/−, never 0), `type` (INWARD, SALE, RETURN, DAMAGE, AUDIT_ADJUSTMENT, TRANSFER_IN, TRANSFER_OUT), `order` (nullable FK, added in Phase 3: the order behind a SALE or RETURN), `reason`, `created_by`, `on_hand_after`, `unit_cost` (₹ excl. GST, nullable, ADR 0005, migration `inventory.0004`: on DAMAGE and AUDIT_ADJUSTMENT rows the variant's cost when the row was written; on INWARD rows the purchase price per unit typed at inward, when given (ADR 0005 §8, which also makes it the size's cost); null when no cost existed or for other types; owners only, except that the person doing the inward types it), `bill_no` (≤ 64, blank, database default "", migration `inventory.0005`: the supplier bill number of an INWARD row). `StoreInventory` rows are created at zero and opening stock is an INWARD movement, so a row's movements always sum to its `on_hand` (`apps.inventory.services`). Custom permissions: `inventory.adjust_stock`, `inventory.toggle_availability`.

> Concurrency rule: reservations use `SELECT … FOR UPDATE` on `StoreInventory` rows (locked in a consistent order by variant id to avoid deadlocks) inside one transaction. Two customers can never reserve the same last unit.

### 2.5 Cart & promotions (`cart`, `promotions`)

**Cart**: `user` (1:1: one cart per user), `store` (the store of the last cart call, `X-Store-Id`), `coupon` (nullable, SET_NULL), `free_variant` (ADR 0002, migration `cart.0004`: FK ProductVariant, nullable, SET_NULL; the size picked for a free-carton reward applied as `coupon`; cleared with the coupon), `address` (nullable, SET_NULL; a soft-deleted address counts as none), `tip` (≥ 0), `instructions` (JSON `{chips, note}`). Holds no money: the bill is computed on read.
**CartItem**: `cart`, `variant`, `quantity`, `seen_selling_price` (nullable Decimal(12,2), added 2026-11-17 for API request #56: the store's selling price, override applied and before volume tiers, when the customer last set the line's quantity; written by `cart.services.set_quantity()` and reorder; display only, never billed; null on older rows = no flag). Unique (`cart`, `variant`).

**Coupon**: `code` (unique, case-insensitive), `title`, `description`, `discount_type` (FLAT/PERCENT/FREE_UNIT), `value`, `max_discount`, `min_order_value`, `starts_at`, `ends_at`, `usage_limit_total`, `usage_limit_per_user`, `first_order_only`, `stores` (M2M), `categories` (M2M, applies to item subtotal in those categories), `is_active`, `is_visible` (listed in the app or hidden code).
Coupon (built in Phase 3 R2a): `code` stored in capitals, unique on `upper(code)`; `usage_limit_per_user` defaults to 1 (empty = unlimited); `starts_at`/`ends_at` nullable (no bound); check constraints: value > 0, PERCENT ≤ 100, `max_discount` > 0 when set, `ends_at` > `starts_at`. History kept (simple-history).
**CouponRedemption**: `coupon`, `user`, `order` (unique), `discount_amount`, `status` (HELD/APPLIED/RELEASED/REVERSED; Phase 3 adds HELD = the order awaits online payment and RELEASED = that hold ended without a sale). HELD and APPLIED count against the usage limits; using a coupon locks its row and re-checks them.
**Personal coupons** (added 2026-11-13, migration `promotions.0002`): `Coupon.owner` (FK User, nullable, PROTECT, related name `personal_coupons`). Empty = a public coupon (unchanged behaviour). Set = only that customer sees it in the coupon sheet and can apply or use it; for anyone else it is `COUPON_INVALID`. Referral rewards are personal coupons with a generated code (`REF` + 8 characters), FLAT, `usage_limit_total` = `usage_limit_per_user` = 1, `ends_at` = reward time + validity days.
**Free-carton rewards** (ADR 0002, 2026-11-25, migration `promotions.0003`): `discount_type` FREE_UNIT (free cartons, no money off; ADR 0003, migration `promotions.0005`: `value` = the number of free cartons, a whole number 1 to 10, check constraint `coupon_free_unit_quantity_1_to_10`, which replaced ADR 0002's `coupon_free_unit_is_one`; `Coupon.free_units` reads it as an int) and `Coupon.source` (WELCOME / REFERRAL_REFERRER / REFERRAL_REFERRED / NONE; default NONE, also a database default). A reward is a personal coupon (`owner` set; codes `WEL…` / `REF…`), one use, valid `ReferralSettings.reward_validity_days`, made by `apps.promotions.rewards.create_reward`. Check constraint `coupon_free_unit_is_a_reward` (migration `promotions.0004`, code review): a FREE_UNIT coupon always has an `owner` and a `source` other than NONE (staff cannot make a public free-carton coupon; `clean()` says so too). Partial unique constraint `coupon_one_welcome_reward_per_owner` (`owner` where `source` = WELCOME): one welcome reward per customer. Index (`owner`, `discount_type`) for the Rewards screen. The reward's status (AVAILABLE / CLAIMED / USED / EXPIRED) is not stored: it is derived from its counted redemption (HELD/APPLIED) and that order's status (see 08 §6.2 "Free cartons"). Referral rewards given before 2026-11-25 stay FLAT ₹ coupons.

### 2.5a Referrals (`referrals`, added 2026-11-13)

**ReferralSettings** (one row, id 1, like `AppConfig`; history kept): `is_enabled` (default true), `reward_amount` (Decimal, default 90.00, ₹1 to ₹1,000; unused since ADR 0002, kept for the ₹ rewards given before), `reward_validity_days` (default 30, 1 to 365; also the welcome reward's validity since ADR 0002), `reward_min_order_value` (Decimal, default 0.00, ≥ 0; unused by free-carton rewards), `welcome_reward_quantity` and `reward_quantity` (ADR 0003, migration `referrals.0003`: PositiveSmallInteger, default 1, also a database default, 1 to 10; the free cartons of a new welcome reward and of each referral reward, read when the reward is created; 2 on staging, `seed_demo` raises them from the default 1). Check constraints: singleton, amount > 0, minimum ≥ 0, validity ≥ 1, `referralsettings_welcome_quantity_1_to_10`, `referralsettings_reward_quantity_1_to_10`.
**ReferralCode**: `user` (1:1, CASCADE, related name `referral_code`), `code` (char 12, unique; 6 characters from `ABCDEFGHJKLMNPQRSTUVWXYZ23456789`, created on the customer's first `GET /account/referral/`, never changed). Its share link is `<REFERRAL_LINK_BASE_URL>/r/<code>` (2026-12-17; settings `REFERRAL_LINK_BASE_URL`, `PLAY_STORE_PACKAGE`, `APP_STORE_URL`, `ANDROID_APP_LINK_SHA256`, `APPLE_TEAM_ID`, `IOS_BUNDLE_ID`; nothing stored, see 06 §2.1 "Referral").
**Referral**: `referrer` (FK User, PROTECT, related name `referrals_made`), `referred` (1:1 User, PROTECT, related name `referral`: a customer enters a code at most once), `code` (the code entered), `status` (PENDING/REWARDED/VOID), `reward_order` (FK Order, nullable, PROTECT: the delivered order that triggered the reward or the VOID), `reward_amount` (nullable; empty for free-carton rewards since ADR 0002), `referrer_coupon` / `referred_coupon` (FK Coupon, nullable, PROTECT; FREE_UNIT rewards since ADR 0002), `rewarded_at`, `note`, timestamps. Check constraints: referrer ≠ referred; a REWARDED row has both coupons, the order and `rewarded_at`. Index (`referrer`, `status`) for the friend counts.

### 2.6 Orders (`orders`)

**Order**
| Field | Notes |
|-------|-------|
| `order_number` | Human-friendly, unique, e.g., `JV-261102-000123`: the IST date and the order's own id (Phase 3: the id is taken from the table's sequence before the insert) |
| `pickup_code` | 4-char alphanumeric for rider pickup (unique among active orders in the store) |
| `user`, `store` | |
| `address_snapshot` | JSON copy of the address at order time + `delivery_location` (Point) |
| `status` | See [08-order-lifecycle.md](08-order-lifecycle.md) |
| `payment_method` | ONLINE / COD |
| `payment_status` | PENDING / PAID / FAILED / REFUND_PENDING / REFUNDED / PARTIALLY_REFUNDED / COD_PENDING / COD_COLLECTED |
| `mrp_total`, `item_total`, `product_discount` | item_total = Σ selling_price × qty |
| `coupon`, `coupon_code`, `coupon_discount` | |
| `delivery_fee`, `small_cart_fee`, `handling_fee`, `tip` | |
| `grand_total` | Amount payable |
| `amount_refunded` | Processed refunds settled on the order; ≤ max(`amount_captured`, `amount_paid`) |
| `amount_captured` | All money captured against the order (every CAPTURED payment: sale, late, duplicate, wrong-amount, COD UPI QR). Added 2026-12-07 (OBS-P3-05); kept in step from the payments, backfilled by migration `orders.0009` |
| `delivery_otp_hash`, `delivery_otp_attempts` | OTP generated at OUT_FOR_DELIVERY |
| `instructions` | |
| `eta_at` | Promised delivery time |
| `placed_at`, `accepted_at`, `packing_started_at`, `packed_at`, `picked_up_at`, `delivered_at`, `cancelled_at` | Timestamps for SLA reports |
| `cancel_reason`, `cancelled_by_type` (customer/store/ops/system) | |
| `idempotency_key` | Unique per user |
| `client_app_version`, `client_platform` | |

Phase 3 R2a additions to Order: `payment_expires_at` (PAYMENT_PENDING only: the payment window end, from `AppConfig.payment_window_minutes`), `payment_failed_at` / `delivery_failed_at` / `returned_at` (one timestamp per reachable state), `cancel_note` (with `cancel_reason`, now the API's reason code), `request_fingerprint` (hash of the placement request: a reused `idempotency_key` with another body is refused), and `delivery_location` (Point) next to `address_snapshot`. Unique (`store`, `pickup_code`) among active orders with a code. Database check constraints keep the bill consistent: money ≥ 0, `grand_total = item_total − coupon_discount + delivery_fee + small_cart_fee + handling_fee + tip`, `product_discount = mrp_total − item_total`, `coupon_discount ≤ item_total`, `amount_refunded ≤ grand_total` (Phase 4: ≤ max(`amount_paid`, `grand_total`); since 2026-12-07, OBS-P3-05: ≤ max(`amount_captured`, `amount_paid`), constraint `order_refund_within_paid`). Index (`status`, `payment_expires_at`) for `expire_unpaid_orders`.

Manual orders (2026-12-05, 08 §2.2, migration `orders.0007`): `fulfilment` (RIDER / SELF, default RIDER: every existing and app order is RIDER; database default too), `created_by_staff` (FK User, nullable, SET_NULL, related name `staff_created_orders`: the staff member who placed the order from the Ops Console; null for app orders) and `store_payment_mode` (CASH / UPI / "" : how a SELF order was paid at the store, a record only; "" for every other order). Permission `create_staff_order` ("Can create orders for customers and complete no-rider orders"). Check constraint `order_store_payment_mode_self_only`: `store_payment_mode` is set only on SELF orders.

Staff order extras (2026-12-10, DL-87, migration `orders.0011`): Order `pay_later` (bool, default false), `paid_later_at`, `vehicle_number`, `driver_name`, `driver_phone` (blank defaults); `payment_status` gains `PAYMENT_PENDING` (staff pay later only; the apps see COD_PENDING). Constraints: `order_store_payment_mode_self_only` now also allows a pay-later order (paid later at the store); `order_pay_later_cod_only`; `order_payment_pending_pay_later_only`. OrderItem `price_overridden` (bool) and `default_price` (nullable): a custom unit price; constraint `orderitem_custom_price_consistent` (paid line, default set, `selling_price ≤ mrp`). Permission `orders.set_custom_price`.

Customer ledger (2026-12-11, DL-88, migrations `orders.0013` + data migration `orders.0014`): Order `amount_received` (money, default 0, database default too): the net money staff recorded on a pay-later order (payments − reversals − refunds); never `amount_paid` (the ONLINE capture that drives gateway refunds). `payment_status` gains `PARTIALLY_PAID` ("Partly paid", staff pay later only; the apps see COD_PENDING). Constraints `order_partially_paid_pay_later_only` and `order_amount_received_pay_later_only` (≥ 0, and > 0 only on a pay-later order). Permission `orders.reverse_payment` (Super Admin, Store Manager).

**OrderPayment** (append-only; rows are never changed or deleted): `order` (FK, PROTECT, related `staff_payments`), `kind` (PAYMENT / REVERSAL / REFUND), `amount` (> 0), `method` (CASH / UPI / BANK_TRANSFER / CHEQUE), `reference` (UTR, UPI ref or cheque no., optional), `note` (reversal/refund: the reason), `paid_at`, `recorded_by` (FK User, SET_NULL), `reversal_of` (one-to-one to the reversed PAYMENT; set only on a REVERSAL, constraint `orderpayment_reversal_points_at_payment`), `client_token` (the form's one-time token; unique per order when set), `created_at`. Index (`order`, `paid_at`).

**StaffCustomer** (a store's saved customer for staff orders): `store` (FK DarkStore), `user` (FK User: the identity, found or created by phone), `name`, `business_name`, `gstin` (15-character format, upper case), `email`, `default_address` (FK Address, SET_NULL), `notes`, `is_active`, `created_by`; unique (`store`, `user`), so a phone is saved once per store. `orders.0014` (idempotent) adds one synthetic PAYMENT (client token `backfill`) to every pay-later order already COD_COLLECTED, and a saved entry for every customer of an existing staff order.

**OrderItem**: `order`, `variant`, `product` (FK, Phase 3), snapshots (`product_name`, `variant_name`, `sku`, `hsn_code`, `gst_rate`, `image` = the ImageSet JSON), `mrp`, `selling_price`, `quantity`, `quantity_unavailable` (set by the store), `line_total`, `tax_amount` (derived from inclusive price), `is_free` + `free_source` (ADR 0002, migration `orders.0006`: a free carton, `free_source` VOLUME_OFFER or REWARD, `selling_price` = `line_total` = 0; paid lines have `is_free` false and `free_source` ""; both also database defaults; check constraint `orderitem_free_line_consistent`). Unique (`order`, `variant`, `free_source`): one paid line per variant plus at most one free line per variant and source (it replaced unique (`order`, `variant`)). `unit_cost` (₹ excl. GST, nullable, ADR 0005, migration `orders.0008`): the variant's cost when the order was placed (T1/T2/T2s), paid lines and free cartons alike; null = "cost missing". Never changed later; owners only (not in any API, serializer or non-owner report).

**OrderStatusHistory**: `order`, `from_status`, `to_status`, `actor` (user nullable), `actor_type` (customer/store/rider/ops/system), `note`, `created_at`. Append-only (the model and its queryset refuse updates and deletes, like `StockMovement`).

**Invoice**: `order` (1:1), `invoice_number` (per store GSTIN, per financial year sequence, e.g., `DEL01/26-27/000123`), `issued_at`, `pdf`, `taxable_value`, `cgst`, `sgst`, `igst`, `total`. Credit notes for refunds after invoicing: `CreditNote` with the same structure (Phase 4). Phase 4 built `Invoice` with `seller_gstin`, `is_placeholder` (placeholder GST data, D-12) and `pdf` (private bucket), numbered through `InvoiceSequence (store, financial_year, last_number)`; `CreditNote` is deferred (invoices exist only for DELIVERED orders, and post-delivery refunds arrive with returns in Phase 5). `Order` gains `amount_paid` (the sale capture; refunds are bounded by it, constraint `order_refund_within_paid`) and the permissions `process_order` / `cancel_order`.

**Rating**: `order`, `user`, `target` (ORDER/RIDER), `rider` (nullable), `stars` (1–5), `tags` (JSON), `comment`. Built in P7 (`orders.0005`): unique (`order`, `target`); checks stars 1–5 and `rider` set exactly for RIDER rows; indexes (`rider`, −created_at), (`target`, `stars`, −created_at); `comment` ≤ 500.

### 2.7 Payments (`payments`)

**Payment**: `order`, `gateway` (RAZORPAY / COD / RAZORPAY_QR), `gateway_order_id`, `gateway_payment_id`, `amount`, `currency`, `status` (CREATED/AUTHORIZED/CAPTURED/FAILED), `method` (upi/card/netbanking/wallet/cash), `error_code`, `error_description`, `raw` (JSON). Several attempts per order are allowed (retries). Phase 3 adds `captured_at` and `idempotency_key` (the retry-payment key, unique per order when set); amount > 0. `gateway_fee` and `gateway_fee_tax` (₹, nullable, ADR 0005, migration `payments.0005`): Razorpay's `fee` (it includes GST) and its `tax` part, from the captured payment entity; null for COD, the fake gateway and payments captured before this change. Check: both ≥ 0 and tax ≤ fee.

**Refund**: `payment`, `order`, `amount`, `reason`, `gateway_refund_id`, `status` (PENDING/PROCESSED/FAILED), `initiated_by` (null = automatic), `processed_at`, `idempotency_key` (unique; Phase 3, so the refund task is safe to retry, e.g. `t3a:<payment id>`). `gateway_refusals` (count of 4xx refusals of the refund call) and `next_attempt_at` (when the task tries again after a refusal), added 2026-11-21 for the refund auto-retry (doc 06, `REFUND_REFUSAL_RETRY_DELAYS_SECONDS`). Built in Phase 3 R2a for the T3a automatic refund. `reason` (Phase 3): `late_capture` (the order had failed or was cancelled: settles the order to REFUNDED and adds to `amount_refunded`) or `duplicate_capture` (a second capture on a paid order: the order is untouched).

**PaymentWebhookEvent**: `event_id` (unique, from `X-Razorpay-Event-Id`), `event_type`, `payload`, `signature_valid`, `processed_at`, `error`, `created_at`. Only events with a valid signature are stored, so nobody can claim an `event_id` before the gateway's real event arrives.

### 2.8 Delivery (`delivery`)

**Rider** (1:1 User): `home_store`, `status` (PENDING_KYC / ACTIVE / REJECTED / SUSPENDED), `rejection_reason`, `vehicle_type`, `vehicle_number`, `dob`, `emergency_contact`, `photo`, `is_online`, `current_location` (Point, mirrored in Redis), `last_location_at`, `cash_in_hand`, `cash_limit`, `rating_avg`, `bank_account_name`, `bank_account_number` (encrypted), `ifsc`, `upi_id`.

Phase 5 implementation (slices 5.1/5.2, migration `delivery.0001`):
- **Rider:**
  - `full_name` is the legal name.
  - The emergency contact is split into `emergency_contact_name` and `emergency_contact_phone`.
  - `contact_phone` (2026-11-28, blank default): the rider's own mobile typed at registration, not OTP-verified; required by `POST /rider/register/` when the user has no login phone (email sign-up). `Rider.phone_number` = `user.phone` or `contact_phone` is the number customers and the store see. Cleared on anonymisation. Never a login identifier.
  - `preferred_store` is the store chosen at registration; `home_store` is set by ops on approval.
  - Added: `suspension_reason`, `last_heartbeat_at`, `submitted_at`, `approved_at` and `approved_by`.
  - Bank fields are `bank_account_name`, `bank_account_number_encrypted` (Fernet, `FIELD_ENCRYPTION_KEYS`), `bank_account_last4`, `ifsc`, `upi_id` and `bank_updated_at`.
  - There is no `photo` field: the photo is the PHOTO document.
  - The rider has simple_history, without the location fields.
  - Check constraints: an ACTIVE rider has a home store; only an ACTIVE rider can be online; `cash_limit` >= 0.
- **RiderDocument:**
  - One row per (rider, `doc_type`). Adds `number_encrypted`, `reviewed_at` and `uploaded_at`.
  - Aadhaar is stored masked only (never the full number); PAN, DL and RC are encrypted plus masked.
- **Rider, review additions:**
  - `last_location_received_at`: server time, used for presence.
  - `kyc_purge_after` and `anonymised_at`.
  - `dob` is nullable (blanked on erasure).
- **RiderShift** adds `ended_by`, with at most one open shift per rider.
- **DeliveryTask** (slice 5.3, migration `delivery.0002`):
  - One per order (OneToOne).
  - Adds `search_started_at`, `unassigned_at`, `next_dispatch_at` (dispatch rounds), `cod_amount_previous`, `arrival_override_reason`, `fail_note`, `fail_call_attempts`, `fail_photo` (private bucket), `cancelled_at` and `ended_at`.
  - The delivery OTP is per task: `delivery_otp_encrypted` (shown to the order's owner), `otp_attempts` and `otp_locked_at`. `Order.delivery_otp_hash` / `delivery_otp_attempts` are unused.
  - Partial unique: one active task per rider.
- **DeliveryOffer:** partial unique PENDING per task and per rider.
- **RiderCashLedger:** append-only; one COD_COLLECTED per order.
- **RiderLocation.task** is now linked.
- **Slice 5.4** (migration `delivery.0003_cod_qr_earnings_payouts_cash_deposits`, additive):
  - **Rider:** check `cash_in_hand >= 0`.
  - **RiderCashLedger** adds `store` (nullable; COD: the order's store, DEPOSIT: where handed in) and `idempotency_key` (unique per rider when set), an index (`store`, `entry_type`, `recorded_at`) for the day-end report, and the permissions `record_cash_deposit` and `adjust_cash`.
  - **CodQr** (new): `task`, `order`, `gateway_qr_id` (unique), `image_url`, `amount` (> 0), `status` (PENDING/PAID/EXPIRED/CANCELLED), `expires_at`, `paid_at`, `closed_at`, `payment` (1:1 `payments.Payment`, gateway `RAZORPAY_QR`). At most one PENDING or PAID per task.
  - **EarningRule** as specified, without `peak_hour_bonus` (no peak windows are defined: ⚠ D-16), plus `note`, `created_by`; `effective_from` unique.
  - **RiderEarning** adds `earned_at` (the delivery time; ranges and payout periods use it), `recorded_by`; one line per (`task`, `type`); PENALTY < 0, every other type > 0.
  - **Payout** adds `created_by`, `paid_by`, `created_at`; `amount` > 0; a PAID payout has `paid_at` and a `reference`; permission `manage_payouts`.
- **RiderLocation** adds `is_mocked`, `received_at` and `shift`. It is unique on (`rider`, `recorded_at`) and has no spatial index. Its `task` FK arrives with slice 5.3.

**RiderDocument**: `rider`, `doc_type` (PHOTO/AADHAAR_FRONT/AADHAAR_BACK/PAN/DL/RC), `file` (private storage), `doc_number_masked`, `status` (PENDING/APPROVED/REJECTED), `reviewed_by`, `review_note`.

**RiderShift**: `rider`, `started_at`, `ended_at`, `start_location`, `end_reason` (manual/auto_offline/admin).

**DeliveryTask**: `order`, `rider` (nullable until assigned), `store`, `status` (see 08 §3), `assigned_at`, `arrived_store_at`, `picked_up_at`, `arrived_customer_at`, `delivered_at`, `failed_at`, `fail_reason`, `returned_at`, `distance_km` (store→drop), `payout_amount`, `assignment_mode` (AUTO/MANUAL), `attempt_count`.

**DeliveryOffer**: `task`, `rider`, `status` (PENDING/ACCEPTED/REJECTED/EXPIRED/WITHDRAWN), `offered_at`, `expires_at`, `responded_at`, `reject_reason`. Partial unique index: at most one PENDING offer per task.

**RiderLocation**: `rider`, `point`, `accuracy_m`, `speed`, `heading`, `recorded_at`, `task` (nullable). Indexed by (`rider`, `recorded_at`). 30-day retention.

**RiderCashLedger**: `rider`, `entry_type` (COD_COLLECTED/DEPOSIT/ADJUSTMENT), `amount` (+/−), `order` (nullable), `balance_after`, `recorded_by`, `note`.

**RiderEarning**: `rider`, `task` (nullable), `type` (BASE/DISTANCE/TIP/INCENTIVE/PENALTY), `amount`, `note`, `payout` (nullable FK once paid).

**Payout**: `rider`, `period_start`, `period_end`, `amount`, `status` (PENDING/PAID), `reference`, `paid_at`.

**EarningRule** (config): `base_per_order`, `per_km_after`, `per_km_rate`, `peak_hour_bonus`, `effective_from`.

### 2.9 Notifications, support, CMS

**NotificationTemplate**: `event` (e.g., `order.out_for_delivery`), `channel` (PUSH/SMS), `app`, `title`, `body` (with `{{placeholders}}`), `dlt_template_id` (SMS), `is_active`. Unique (`event`, `channel`, `app`). Optional: an active row overrides the built-in text in `apps.notifications.catalog` (Phase 6).
**Notification**: `user`, `app`, `event`, `title`, `body`, `data` (JSON: FCM data payload fields and the `link`), `category` (order/promo/system), `order_id` (nullable, no FK), `dedupe_key` (unique: event + user + order, so an event notifies once), `in_inbox`, `read_at`. Per channel: `push_status` / `sms_status` (NONE, PENDING, SENDING, SENT, SKIPPED, FAILED), `push_title`, `push_body`, `sms_body`, `sms_dlt_template_id`, `sms_variables` (JSON `{name: value}` of the SMS text's `{{placeholders}}`, sent instead of the text by gateways that render the DLT template themselves, MSG91 flows; T-815), `push_sent_at` / `sms_sent_at` (07's original `sent_at`). The push and SMS bodies and `sms_variables` are blanked once their channel is final, because they can hold a delivery OTP; the inbox `body` never does. Indexed by (`user`, `app`, `-created_at`) where `in_inbox`. Retention: `NOTIFICATION_RETENTION_DAYS` (90) (Phase 6).
**SupportTicket**: `user`, `app`, `order` (nullable), `category`, `subject`, `status` (OPEN/IN_PROGRESS/RESOLVED/CLOSED), `priority`, `assigned_to`.
**TicketMessage**: `ticket`, `sender` (user), `is_staff`, `body`, `attachments` (JSON of file keys).
**FAQ**: `app`, `category`, `question`, `answer`, `sort_order`, `is_active`.
**Page**: `slug`, `title`, `body_html`, `is_published`.

P7 implementation (T-711): `cms.Page` (`slug` unique, `title`, `body_html` sanitised on save, `is_published`, timestamps) and `cms.FAQ` (`app` customer/rider, `category` heading text, `question`, `answer` plain text up to 2000 characters, `sort_order`, `is_active`; index `(app, is_active, sort_order)`), migration `cms.0004`. New app `support`, migration `support.0001`: `SupportTicket` adds to the fields above `last_activity_at` (list order), `resolved_at`, `closed_at` and timestamps; `number` is derived (`TK-` + 6-digit id), not stored; `priority` LOW/NORMAL/HIGH/URGENT (default NORMAL); `order` PROTECT, `assigned_to` SET_NULL; check constraint `support_ticket_order_required` (the four order categories need an order); indexes `(user, -last_activity_at)` and `(status, -last_activity_at)`; custom permission `support.handle_ticket`. `TicketMessage`: `sender` SET_NULL, `body` up to 2000 (customers 1000 via the API, never empty: constraint `support_message_body_not_empty`), `attachments` JSON list (unused yet), `created_at`; index `(ticket, created_at)`. P7 (`support.0002`, `0003`): `SupportTicket.first_response_at`, `first_response_due_at`, `resolution_due_at` (backfilled), `task` / `payout` (rider tickets, PROTECT); `TicketAttachment` (`key` unique hex, `ticket`, `message` nullable, `uploaded_by`, `file` private, `size`, `created_at`; `TicketMessage.attachments` holds the claimed keys; since `support.0004` (P8 follow-up) `ticket` is nullable: a photo uploaded before its ticket exists stays unbound until a ticket create or reply claims it, or is purged); `CannedReply` (`title` unique, `body`, `category` optional, `sort_order`, `is_active`). `reports.ReportExport` (`report`, `params`, `requested_by`, `status` PENDING/RUNNING/DONE/FAILED, `file` private, `row_count`, `error`, `created_at`, `finished_at`) carries the report permissions. ADR 0005 (`reports.0003`) adds the permission `view_profit` (profit and loss, product margins and cost prices), Super Admin only. `notifications.0002`: category `support`.
**AppConfig** (singleton / key-value): app versions per app+platform, maintenance flag + message, support contacts, global settings (payment window, cancel window, offer timeout, max offer attempts, geofence radii, OTP length/expiry, location intervals).

Phase 1 implementation: `cms.AppConfig` is a single row (maintenance + message, support phone/email, terms/privacy/refund URLs, `terms_version`, rider location intervals, `feature_flags` JSON); `cms.AppVersionPolicy` holds one row per (app, platform): `min_supported_version`, `latest_version`, `store_url`. Later phases add their global settings as fields on `AppConfig`: Phase 3 adds `payment_window_minutes` (default 15, 5–60; applies to orders placed after a change). 2026-12-07 adds `delivery_promise_minutes` (default 1440 = 24 hours, 10–10080; `Order.eta_at` = placement + this, 08 §8; applies to orders placed after a change). 2026-11-28 adds `customer_login_methods` and `rider_login_methods` (`phone` default / `email` / `both`: the sign-in methods each app offers; changed with `cms.services.set_login_methods`, audited). OTP length (6) and expiry (5 min) stay fixed in code because the API contract validates them.

### 2.9a App usage events (`analytics`, added 2026-12-24)

**AppEvent**: `user` (nullable, SET_NULL; set only from a valid access token; cleared when the account is anonymised), `device_id` (random per-install id from the app, max 64), `session_id` (max 64, blank allowed), `name` (whitelist `apps.analytics.choices.EventName`, max 32), `props` (JSON, whitelisted scalar keys only, ≤ 1 KB, never names, phones, emails or address text), `store` (nullable FK `DarkStore`, SET_NULL, from `X-Store-Id`), `app_name`, `app_version` (incl. `+build`), `platform` (from the `X-App-*` headers, blank when missing), `client_ts` (nullable device clock), `created_at` (server, indexed). Indexes `(name, created_at)` and `(device_id, created_at)`. Migration `analytics.0001`. Retention 180 days (§4).

### 2.10 Audit

**AuditLog**: `actor`, `action`, `object_type`, `object_id`, `changes` (JSON before/after), `ip`, `created_at`. Plus `django-simple-history` on price, inventory, coupon, pricing-config and rider models.

## 3. Key indexes & constraints
- `StoreInventory(store, variant)` unique. Check constraints on stock (see 2.4).
- `Order(user, created_at desc)`, `Order(store, status)`, `Order(status, placed_at)`.
- `DarkStore.service_area` GiST index. `RiderLocation(rider, recorded_at)`. `Rider.current_location` GiST.
- `Payment(gateway_order_id)`, `Payment(gateway_payment_id)` unique when not null.
- `PaymentWebhookEvent.event_id` unique (idempotency).
- `Order(user, idempotency_key)` unique.
- `DeliveryOffer(task)` partial unique where `status='PENDING'`.
- `Coupon(upper(code))` unique. `Coupon(owner)` unique where `source` = WELCOME (ADR 0002).
- `OrderItem(order, variant, free_source)` unique (ADR 0002).
- `ReferralCode.code` unique; `Referral.referred` unique (one code per customer, ever).

## 4. Data retention
| Data | Retention |
|------|-----------|
| Orders, invoices, payments | 8 years (GST record-keeping) |
| Rider location history | 30 days |
| OTP requests | 30 days |
| KYC documents | While the rider is active + period mandated by policy (D-14). Then deleted. P5 default: 365 days after offboarding or account erasure (`KYC_RETENTION_DAYS`, `purge_offboarded_kyc`). |
| Deleted customer accounts | PII anonymised after a 30-day grace period. Order financial records are kept without PII. T-814 (DL-60): anonymisation also blanks the user's `Order.instructions` and the bodies of the support messages they sent (staff replies and ticket rows stay). **⚠ Jivo:** `Order.address_snapshot` is **kept** on invoiced orders (the invoice's place of supply, GST record-keeping) until Jivo confirms its tax-retention period; files attached to support messages are not yet purged. |
| Gateway payloads (`Payment.raw`, `PaymentWebhookEvent.payload`) | T-814 (DL-60, ⚠ Jivo): after `PAYMENT_PAYLOAD_RETENTION_DAYS` (default 90) the personal fields (`contact`, `email`, `vpa`, `upi`, `card`, `customer_details`, billing/shipping address, `phone`, `name`, at any depth) are removed by the beat job `scrub_payment_payloads`; ids, amounts, statuses, methods and error codes stay. Each row is stamped `pii_scrubbed_at` (payments migration 0003). |
| App usage events (`AppEvent`) | 180 days (`APP_EVENT_RETENTION_DAYS`), deleted daily by `analytics.purge_old_events`. No PII stored; the user link is removed when the account is anonymised. |
| Refresh tokens, staff sessions | T-814: expired ones are deleted daily (`flush_expired_tokens`, `clear_expired_sessions`). |
