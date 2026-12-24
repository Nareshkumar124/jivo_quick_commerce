# Production on the same server: plan

**Status (2026-11-28): live at `https://quick.jivo.in` (nginx site file + Let's Encrypt certificate), code `1c7724d`. Cash on delivery only (DL-85). Catalog and policy pages (`/legal/`) loaded; no stores or staff yet. See §6 and §7.** Each further step needs the owner's go-ahead.
**No secret values ever go in this folder.** The repository is public.

Production runs on the same shared server as staging (`138.252.101.117`), **next to** the staging
stack (`jqc.jivo.in`), fully separate from it. All rules R1–R10 in `plan.md` §0 still apply: other
websites and the staging stack must not be disturbed.

## 1. What stays separate from staging

| Item | Staging (today) | Production (new) |
|---|---|---|
| Domain | `jqc.jivo.in` | `quick.jivo.in` (DNS + TLS since 2026-11-27) |
| Settings | `config.settings.staging` | `config.settings.production` |
| Compose project / network | `jqc` / `jqc_net` | `jqcprod` / `jqcprod_net` |
| Volumes | `jqc_*` | `jqcprod_pgdata`, `jqcprod_redisdata`, `jqcprod_miniodata` |
| Folder on server | `/srv/jqc/` | `/srv/jqc-prod/` (same layout: compose, env, src, static, cache, acme, logs, backups) |
| Host ports (127.0.0.1 only) | 18001 web, 19000 MinIO | 18002 web, 19002 MinIO (check free with `ss -tlnp`) |
| nginx file | `jqc.jivo.in.conf` | one new file `quick.jivo.in.conf` (`nginx/` here), zones/maps prefixed `jqcprod_` |
| Database | own Postgres container | own Postgres container, **fresh DB, no demo data** |
| Secrets | `/srv/jqc/env/` | `/srv/jqc-prod/env/`, all **newly generated** (never copied from staging) |
| Razorpay | test keys | **live keys + live webhook secret** |
| OTP test numbers / `seed_demo` | allowed | **refused by settings** |

## 2. What we need from you / Jivo (blockers)

| # | Item | Tracker |
|---|---|---|
| P1 | Production domain name, and its DNS A record pointing to `138.252.101.117` | new |
| P2 | Server capacity OK for a second stack (about 2 vCPU, 4 GB RAM, 40 GB disk more) | D6 |
| P3 | Razorpay **live** account (KYC done), live Key ID + Secret, live webhook + secret | H-23 |
| P4 | SMS: DLT templates approved for order SMS too (login OTP already works) | H-06, T-820 |
| P5 | Firebase **production** project, `google-services.json` for prod app ids, FCM server credentials | D-19 |
| P6 | Google Maps keys: Android key for prod packages + release SHA-1; server key | H-16 |
| P7 | Real catalog: GST/HSN, FSSAI, SAP codes, prices, photos | H-18 |
| P8 | Real store(s): address, delivery area, opening hours, staff accounts | new |
| P9 | Real config: support phone/email, policy and terms URLs, grievance officer | H-05, H-22 |
| P10 | Offsite backup target (where nightly copies go) | D7 |
| P11 | Alert email / Sentry project for production | D8 |
| P12 | Play Store: developer account, app signing upload keys (two people hold them) | release-checklist |
| P13 | Make the GitHub repo private (recommended before launch) | H-03 |

## 3. Steps (in order)

1. **Read-only check of the server:** free ports, disk, RAM, current containers, nginx layout. No changes.
2. **Repo files (DevOps agent, code review):**
   - `deployment/production/compose.prod.yml`: project `jqcprod`, memory limits sized so staging + other sites still fit, log caps.
   - `deployment/production/nginx/<prod-domain>.conf`: single site file, `jqcprod_` names, rate limits, HSTS.
   - `deployment/production/env.example`: list of env names only (no values).
3. **Secrets on the server:** generate fresh `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, `OTP_HASH_KEY`,
   `FIELD_ENCRYPTION_KEYS`, Postgres and MinIO passwords into `/srv/jqc-prod/env/` (mode 600).
   Back up `FIELD_ENCRYPTION_KEYS` separately (offline too) — without it KYC/bank data is lost.
4. **First deploy:** build image from a tagged `main` commit → start postgres/redis/minio → buckets →
   `release` (`check --deploy` must pass) → `migrate` → web, worker, worker-slow, beat.
5. **nginx + TLS:** add the one file (HTTP only), `nginx -t`, reload, `certbot certonly --webroot -d <prod-domain>`,
   enable HTTPS, `nginx -t`, reload. Check every other site (and staging) before and after.
6. **Real data:** load the catalog, create stores and delivery areas, create staff users with MFA.
7. **Backups and monitoring (must be done before launch, not later):** nightly `pg_dump` + MinIO mirror,
   offsite copy, one full restore test; Sentry, uptime check on `/health/ready`, disk/memory alerts.
8. **Apps:** prod flavor builds pointing to the production domain, signed AAB for Play Store.
9. **Smoke test on production:** login with a real OTP, browse, COD order to delivery, online payment, refund.
10. **Go live** only after `docs/release-checklist.md` is fully ticked.

## 4. Updates and rollback

- Update: pre-deploy DB dump → new image → `release` (migrate) → restart web/workers; only one beat at a time.
- Rollback app: run the previous image tag (migrations are additive).
- Staging updates and production updates are separate commands on separate compose projects; never run one for the other.
- Remove production: remove its nginx symlink, `nginx -t`, reload, `docker compose -p jqcprod down`. Staging and other sites untouched.

## 5. Risks

- **Shared server:** production, staging and other sites share CPU, RAM and disk (swap was already half used in Nov).
  Memory limits and alerts are required. Later, production should move to its own server or a managed DB.
- **Mixing up staging and production:** different folder, project name, ports and domain; every command names the project explicitly.
- **Backups on the same disk are not enough:** the offsite copy (P10) is required before launch.

## 6. What was done on the server (2026-11-26)

**Status: the app is running in cash-on-delivery-only mode** (`ONLINE_PAYMENTS_ENABLED=false`,
DL-85, approved by the owner). It is reachable only on `127.0.0.1:18002`: no nginx, no certbot,
no domain yet (P1). Empty database, no demo data. Staging and the other sites were checked before
and after both rounds: identical status codes, `nginx -T` md5 unchanged.

Files in this folder: `compose.prod.yml` (project `jqcprod`, from the staging compose with smaller
memory caps; the server copy is identical) and `env.example` (names only).

| Step | Result |
|---|---|
| Discovery | 14 CPUs, 26 GB RAM (about 10 GB available), **swap 10 of 12 GB used**, 94 GB free disk. 127.0.0.1:18002 and :19002 were free. Staging (`jqc`, 7 containers) healthy. |
| Folder | `/srv/jqc-prod/` with `compose/ env/ (700) env/keys-backup/ (700) src/ static/ cache/ acme/ logs/ backups/` |
| Secrets | Freshly generated on the server (not copied from staging, never printed): `env/backend.env`, `env/postgres.env`, `env/minio.env` (600). `FIELD_ENCRYPTION_KEYS` backup: `env/keys-backup/FIELD_ENCRYPTION_KEYS.20261126-113522` (600). **Copy it offline.** No `SEED_DEMO_ALLOWED`, `OTP_TEST_NUMBERS`, `LOADTEST_DATA_ALLOWED`, `JQC_SKIP_STARTUP_CHECK`, no Razorpay keys. |
| Cash only | `ONLINE_PAYMENTS_ENABLED=false` appended to `env/backend.env` (copy before the change: `env/backend.env.bak-20261126-cod`, 600). Checked in the web container: `online_payments_enabled()` is `False`, settings `config.settings.production`. |
| Domain | **Placeholder** `prod-domain-pending.jivo.in` in `DJANGO_ALLOWED_HOSTS`, CSRF origin, S3 media/presign URLs, `DEFAULT_FROM_EMAIL` (backend.env) and `JQCPROD_HOST` (`compose/.env`). Replace all of them when P1 is known, then restart web, worker, worker-slow, beat. |
| SMS / FCM / Maps / Sentry / email | Not set. SMS falls back to `UnconfiguredSmsBackend` (passes checks, sends fail loudly). Push disabled (`notifications.W001`, warning only). Email: dummy backend. |
| Image | `jqcprod-backend:56b778d` built from `main` `56b778d` (`git -c core.autocrlf=false archive`), source in `src/56b778d/`, build log `logs/build-56b778d.log`. Old image `jqcprod-backend:3bdb522` kept (never ran the app). `compose/DEPLOYED_SHA` = `56b778d`. |
| Infra | `jqcprod-postgres-1`, `jqcprod-redis-1`, `jqcprod-minio-1` running and healthy (network `jqcprod_net`, volumes `jqcprod_*`, MinIO on 127.0.0.1:19002). Buckets `jivo-media` (private) and `jivo-public` (anonymous GetObject only). |
| Release | First try on `3bdb522` stopped on `payments.E003` (no live keys), as intended. On `56b778d` with the switch off: `check --deploy` passed (only `notifications.W001`), `migrate` applied 132 migrations on the fresh DB. Log: `logs/release-56b778d.log`. **No `seed_demo`**: 0 users, 0 products. |
| Static | Copied from the image to `/srv/jqc-prod/static/` (13 MB, manifest present). |
| App | `jqcprod-web-1` (healthy), `jqcprod-worker-1`, `jqcprod-worker-slow-1`, `jqcprod-beat-1` up. `curl -H 'Host: prod-domain-pending.jivo.in' http://127.0.0.1:18002/health/ready` = 200 `{"database":"ok","redis":"ok"}`. Celery ping: `celery@` and `slow@` both OK. Beat: DatabaseScheduler started and sends due tasks. |
| Memory after start | Host: 9.5 GB available, swap 9.6 of 12 GB. jqcprod total about 1.3 GB (web 392 MB, worker 406 MB, worker-slow 236 MB, beat 139 MB, postgres 45 MB, minio 64 MB, redis 3 MB). |

### 2026-11-27 update (owner approved)

Staging and the other sites were checked before and after: identical status codes, `nginx -T`
md5 unchanged, live nginx never reloaded. (`jivo-erp_frontend_1` was already restart-looping
before we started; not ours, not touched.)

| Step | Result |
|---|---|
| Code | `jqcprod-backend:f1cb51e` built from pushed `main` `f1cb51e` (`git -c core.autocrlf=false archive`; source `src/f1cb51e/`, log `logs/build-f1cb51e.log`). Pre-deploy dump `backups/pre-f1cb51e.dump` (600). `release`: `check --deploy` no issues, no new migrations (`logs/release-f1cb51e.log`). Static copied additively (root-owned folder, copy with `sudo cp -a`). web, worker, worker-slow, beat restarted (beat stopped first). `compose/DEPLOYED_SHA` = `f1cb51e`. Old images `56b778d` and `3bdb522` kept. |
| Domain | `prod-domain-pending.jivo.in` replaced by `quick.jivo.in` in `env/backend.env` (allowed hosts, CSRF origin, S3 public media domain, presign URL, `DEFAULT_FROM_EMAIL`) and `compose/.env` (`JQCPROD_HOST`). Backups: `env/backend.env.bak-20261127-domain`, `compose/.env.bak-20261127-domain` (600). The old host now gets 400. |
| Push / Maps (same as test) | `GOOGLE_MAPS_SERVER_KEY` copied from staging's env; `FCM_CREDENTIALS_FILE=/run/secrets/fcm-service-account.json`; staging's FCM key file copied to `env/fcm-service-account.json` (0440, root, same group as staging's copy so the container user can read it) and mounted via `JQCPROD_FCM_KEY_FILE` in `compose/.env`. `notifications.W001` is gone. **Note:** this is the test Firebase project; replace it with the production one (P5) before launch. |
| SMS | **Not configured, also not on staging**: staging's env has no SMS settings (it runs `UnconfiguredSmsBackend` and uses OTP test numbers). So nothing was copied; production still has `UnconfiguredSmsBackend` and **real OTP SMS will not send** until the SMS provider settings exist (P4, H-06/H-24). |
| Cash only | `ONLINE_PAYMENTS_ENABLED=false`; `online_payments_enabled()` is `False` after the restart. No Razorpay keys. |
| Catalog | Files in `/srv/jqc-prod/import/` (catalog CSVs and manifests from `f1cb51e`, `shop_jivo_in` photos from the PM's PC, drive photos copied read-only from staging's `/srv/jqc/data/drive-import/images`). Dump before: `backups/pre-catalog-20261127.dump` (600). `import_catalog --commit`: 15 categories, 49 products, 111 variants (99 active). `import_catalog_images --commit`: 228 + 207 = 435 images (3 duplicate rows ignored). Prices: all 83 SKUs that also exist on staging have the same MRP and selling price. GST 5% placeholder, HSN/FSSAI blank, as in the files. Not done: banners, category images, collections (later, in Admin), stock (none), no `seed_demo`, 0 users, 0 stores. Note: staging has deactivated some of these SKUs by hand (74 active there); production has every variant the files mark active. |
| nginx + TLS | Done the same day once DNS pointed here (owner approved): §7 run as written. See "§7 result" below. |
| Verify | `curl -H 'Host: quick.jivo.in' http://127.0.0.1:18002/health/ready` = 200 `{"database":"ok","redis":"ok"}`; Celery ping `celery@` and `slow@` OK. |

**Rollback of this update:**
```bash
cd /srv/jqc-prod/compose
cp -p ../env/backend.env.bak-20261127-domain ../env/backend.env; cp -p .env.bak-20261127-domain .env
docker compose -p jqcprod -f compose.prod.yml stop beat
JQCPROD_IMAGE=jqcprod-backend:56b778d docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat
echo 56b778d > DEPLOYED_SHA
# catalog only (empties the catalog again): restore backups/pre-catalog-20261127.dump with pg_restore --clean
```

### 2026-11-27 update 2: code `ff30e9c` (owner approved)

| Step | Result |
|---|---|
| Code | `jqcprod-backend:ff30e9c` built from pushed `main` `ff30e9c` (store management, prices, offers, delivery pincodes; source `src/ff30e9c/`, log `logs/build-ff30e9c.log`). Pre-deploy dump `backups/pre-ff30e9c.dump` (600). `release`: `check --deploy` no issues; migrated `catalog.0007_productvariant_manage_prices`, `promotions.0006_coupon_manage_offers`, `stores.0008_delivery_pincodes` (`logs/release-ff30e9c.log`). Static copied additively. beat stopped, then web, worker, worker-slow, beat up on the new image. `compose/DEPLOYED_SHA` = `ff30e9c`. Old images `f1cb51e` and `56b778d` kept (`3bdb522` was no longer present on the host). |
| Verify | `https://quick.jivo.in/health/ready` 200; `/admin/` → login page; Celery ping `celery@` and `slow@` OK; `online_payments_enabled()` False. Staging and other sites identical before/after; `nginx -T` md5 unchanged (nginx not touched). |

**Rollback:** `cd /srv/jqc-prod/compose && docker compose -p jqcprod -f compose.prod.yml stop beat && JQCPROD_IMAGE=jqcprod-backend:f1cb51e docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo f1cb51e > DEPLOYED_SHA` (migrations are additive; the old code runs on the new schema).

### 2026-11-27 update 3: code `a231672` (owner approved)

Store map editor CSS only (`static/ops/css/map-edit.css`, one line in `ops_console/maps.py`), no migrations. Pre-deploy dump `backups/pre-a231672.dump` (600); `jqcprod-backend:a231672` built from pushed `main`; `release`: no issues, no migrations; static copied additively (`ops/css/map-edit.018eb56dabdd.css` in the manifest); beat stopped, web/worker/worker-slow/beat restarted; `compose/DEPLOYED_SHA` = `a231672`. Verified: `https://quick.jivo.in/health/ready` 200, `/static/ops/css/map-edit.css` and the hashed name 200 (`text/css`, hashed one immutable), Celery `celery@`/`slow@` OK. Staging and other sites identical before/after, nginx untouched. Old images `ff30e9c`, `f1cb51e`, `56b778d` kept. **Rollback:** as update 2, with `jqcprod-backend:ff30e9c` and `echo ff30e9c > DEPLOYED_SHA`.

### 2026-11-27 update 4: code `1178306` (owner approved)

`SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"` (OpenStreetMap tiles no longer 403), no migrations. Pre-deploy dump `backups/pre-1178306.dump` (600); `jqcprod-backend:1178306` built from pushed `main`; `release`: no issues, no migrations; static copied; beat stopped, web/worker/worker-slow/beat restarted; `compose/DEPLOYED_SHA` = `1178306`. Verified: `/health/ready` 200; `/admin/login/` sends `referrer-policy: strict-origin-when-cross-origin` (was `same-origin`); the nginx file sets `Referrer-Policy` only in the private `/jivo-media/` location, nothing for `/admin/`; Celery OK. Staging and other sites identical before/after, nginx untouched. Old images `a231672`, `ff30e9c`, `f1cb51e`, `56b778d` kept. **Rollback:** as update 2, with `jqcprod-backend:a231672` and `echo a231672 > DEPLOYED_SHA`.

**Note:** before update 5, production was already running `jqcprod-backend:2ff583f` (store map "Use my current location" button; `backups/pre-2ff583f.dump`, `logs/build-2ff583f.log`, `logs/release-2ff583f.log`, `DEPLOYED_SHA` = `2ff583f` on 2026-11-27 17:27). That update was not written up here.

### 2026-11-28 update 5: code `1c7724d` (owner approved: launch work)

Public policy pages at `/legal/` and the `load_legal_pages` command, no migrations. Staging and other sites checked before/after (`logs/sites-before-1c7724d.txt`, `logs/sites-after-1c7724d.txt`): identical status codes, `nginx -T` md5 unchanged, nginx untouched. Pre-deploy dump `backups/pre-1c7724d.dump` (600); `jqcprod-backend:1c7724d` built from pushed `main` (`git -c core.autocrlf=false archive`; source `src/1c7724d/`, log `logs/build-1c7724d.log`); `release`: `check --deploy` no issues, no migrations (`logs/release-1c7724d.log`); static copied additively; web/worker/worker-slow/beat restarted (one beat only); `compose/DEPLOYED_SHA` = `1c7724d`. Then `load_legal_pages --base-url https://quick.jivo.in` (dry run first; log `logs/load-legal-pages-20261128.log`): 6 pages created (terms, privacy, refund-policy, delivery-policy, contact, delete-account); config support phone `+918595349565`, support email `info@jivo.in`, terms/privacy/refund URLs on `https://quick.jivo.in/legal/...`, `terms_version` `2026-11-28`. Verified: `/health/ready` 200; `/legal/` lists the 6 pages, each page 200; `/api/v1/config/app/` returns the new support and policy URLs; `online_payments_enabled()` False; Celery `celery@`/`slow@` OK. Old images `2ff583f`, `1178306`, `a231672`, `ff30e9c`, `f1cb51e`, `56b778d` kept.

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:2ff583f && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo 2ff583f > DEPLOYED_SHA` (`2ff583f` was running before; use `1178306` the same way to go one further back). The policy pages and config values stay in the DB (harmless for the old code); to undo them too, restore `backups/pre-1c7724d.dump` with `pg_restore --clean`. Every compose command needs `JQCPROD_IMAGE` set, even `stop` (without it compose refuses to run).

### 2026-11-28 catalog text (owner approved: launch work)

Product text without health claims, from pushed `main` `eb7e93c` `data/catalog/text_only/products.csv` (columns slug, short_description, description, highlights; 33 rows; fetched from GitHub raw at that commit, sha256 matches git). Dump before: `backups/pre-catalog-text-20261128.dump` (600). File in `/srv/jqc-prod/import/catalog_text/`, copied into the web container with `docker cp` (`/tmp/catalog_text`, gone when the container is recreated). Dry run (`logs/import-catalog-text-dryrun-20261128.log`): products.csv 0 created, 33 updated, categories/variants not found. Field-level preview inside a rolled-back transaction (`logs/import-catalog-text-preview-20261128.log`): only `short_description`, `description`, `highlights` (+ `updated_at`) changed on 33 products; nothing else in categories, products, variants, price tiers, images, collections, banners or stock. Then `import_catalog --commit --yes` (`logs/import-catalog-text-commit-20261128.log`): 33 updated. A hash of every other catalog/stock field is identical before and after (`import/snapshot-before.txt`, `import/snapshot-after.txt`). Checked `sano-sunflower-oil` in the DB: new text, variant `SNO-SUN-5L` MRP/price 1475.00 unchanged, 5 images. (The public API could not show it: production has no stores yet, so every catalog call needs a store and returns `STORE_NOT_FOUND`.) **Undo:** restore `backups/pre-catalog-text-20261128.dump` with `pg_restore --clean` (also undoes anything saved after it).

### 2026-11-28 all products hidden (owner instruction)

Nothing deleted. Dump before: `backups/pre-hide-products-20261128.dump` (600). List of what was active before: `backups/active-products-20261128.txt` (600; 48 `product <id> <slug>` lines, 99 `variant <id> <sku>` lines). In one transaction `Product.objects.filter(is_active=True).update(is_active=False)` (48 rows; 1 product was already inactive), then the catalog cache version bumped (`apps.catalog.cache.bump_global_version`, as the app's signals do). Variants were **not** changed: the catalog API (`_visible_products()`) and the cart both check `Product.is_active`, so hiding products is enough. Result: 0 of 49 products active, `_visible_products()` 0, 99 active variants untouched (`logs/hide-products-20261128.log`). `/health/ready` 200.

**Restore exactly (shows the same 48 products again):**
```bash
cd /srv/jqc-prod
docker cp backups/active-products-20261128.txt jqcprod-web-1:/tmp/active-products.txt
docker exec jqcprod-web-1 python manage.py shell -c "
from django.db import transaction
from apps.catalog.models import Product
from apps.catalog.cache import bump_global_version
ids = [int(l.split()[1]) for l in open('/tmp/active-products.txt') if l.startswith('product ')]
with transaction.atomic():
    n = Product.objects.filter(id__in=ids).update(is_active=True)
    transaction.on_commit(bump_global_version)
print('restored', n, 'of', len(ids))"
docker exec jqcprod-web-1 rm /tmp/active-products.txt
```
(Variants were never changed, so nothing to restore for them.)

### 2026-11-28 update 6: code `01e0016` (owner approved: launch work)

Email OTP login (backend, admin login switch, store-reviewer email logins, rider `contact_phone`). **Migrations (all additive):** `accounts.0010_email_otp_login`, `cms.0006_login_methods`, `delivery.0004_rider_contact_phone`. Staging and other sites checked before/after (`logs/sites-before-01e0016.txt`, `logs/sites-after-01e0016.txt`): identical status codes, `nginx -T` md5 unchanged, nginx untouched.

| Step | Result |
|---|---|
| Env | Backup `env/backend.env.bak-20261128-email` (600). In `env/backend.env` (600): `EMAIL_BACKEND` changed from the dummy backend to `django.core.mail.backends.smtp.EmailBackend`; added `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS=true` (Gmail SMTP, values from the PM's `~/.config/jivo-quick-commerce/email/credentials.txt`, streamed over SSH, never printed); `DEFAULT_FROM_EMAIL=Jivo Quick <sender address>` (replaces `Jivo Quick Commerce <noreply@quick.jivo.in>`); `STORE_REVIEW_LOGINS` = customer reviewer email, rider reviewer email and review phone, each with its code (from `~/.config/jivo-quick-commerce/store-review/logins.txt`). |
| Code | Pre-deploy dump `backups/pre-01e0016.dump` (600). `jqcprod-backend:01e0016` built from pushed `main` (`git -c core.autocrlf=false archive`; source `src/01e0016/`, log `logs/build-01e0016.log`). `release` (`logs/release-01e0016.log`): `check --deploy` no issues (so `accounts.E008`-`E011` pass), then the 3 migrations OK. Static copied additively. beat stopped, then web/worker/worker-slow/beat up on the new image (one beat). `compose/DEPLOYED_SHA` = `01e0016`. |
| Login switch | `apps.cms.services.set_login_methods("customer"/"rider", "email", actor=None)` (audited as `config.login_methods`; log `logs/login-methods-20261128.log`): phone/phone → email/email. `GET /api/v1/auth/methods/?app=customer` and `?app=rider` → `{"methods":["email"]}`. |
| Smoke | Customer reviewer: email-otp request 200, verify with its code 200 + tokens (user id 2 created, no email sent). Sender's own Gmail address: request 200, worker `accounts.send_otp_email` succeeded (`'sent'`). No other real email sent. Rider reviewer: verify with `app=rider` 200 (user id 3 created, `has_phone: false`, `rider_status: NONE`); **not registered yet**: `GET /rider/stores/` is empty (production has no stores), and `preferred_store_id` is required. Register it (contact_phone `+919999900002`) once a store exists. |
| Verify | `/health/ready` 200; `/admin/login/` 200; Celery `celery@`/`slow@` OK; `online_payments_enabled()` False. Old images `1c7724d`, `2ff583f`, `1178306`, `a231672`, `ff30e9c`, `f1cb51e`, `56b778d` kept. |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:1c7724d && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo 1c7724d > DEPLOYED_SHA`. The migrations are additive, so the old code runs on the new schema; no DB restore needed (to undo the schema and the two reviewer users too, restore `backups/pre-01e0016.dump` with `pg_restore --clean`, which also drops anything saved after it). The new env lines are harmless for the old code; to undo them: `cp -p /srv/jqc-prod/env/backend.env.bak-20261128-email /srv/jqc-prod/env/backend.env`, then the `up -d` above. To switch logins back to phone without a rollback: Django admin login switch, or `set_login_methods(app, "phone")` in the web shell.

### 2026-11-30 update 7: code `48a9520` (owner approved: "make it live")

Phone OTP login by SMS through MSG91 (the OTP goes out as both `otp` and `OTP` template variables, plus `app_hash`). **No migrations** (`migrate --plan`: none). Staging and other sites checked before/after (`logs/sites-before-48a9520.txt`, `logs/sites-after-48a9520.txt`): identical status codes, `nginx -T` md5 unchanged, nginx untouched.

| Step | Result |
|---|---|
| Env | Backup `env/backend.env.bak-20261130-sms` (600). Added to `env/backend.env` (600): `SMS_BACKEND=apps.notifications.sms.Msg91SmsBackend`, `MSG91_AUTH_KEY` (from the PM's `~/.config/jivo-quick-commerce/msg91/auth-key.txt`, streamed over SSH stdin, never printed), `SMS_OTP_DLT_TEMPLATE_ID=6b0d42ced112bed11c02e2a3`, `MSG91_FLOW_IDS=6b0d42ced112bed11c02e2a3:6b0d42ced112bed11c02e2a3`, `SMS_SENDER_ID=` (empty: the template's own sender JIVOJI applies). Server IP is whitelisted in MSG91. |
| Code | Pre-deploy dump `backups/pre-48a9520.dump` (600). `jqcprod-backend:48a9520` built from pushed `main` (`git -c core.autocrlf=false archive`; source `src/48a9520/`, log `logs/build-48a9520.log`). `release` (`logs/release-48a9520.log`): `check --deploy` no issues (the MSG91 check passes), no migrations. No static changes since `01e0016`, so no static copy. beat stopped, then web/worker/worker-slow/beat up on the new image (one beat). `compose/DEPLOYED_SHA` = `48a9520`. |
| Login switch | `set_login_methods("customer"/"rider", "both", actor=None)` (log `logs/login-methods-20261130.log`): email/email → both/both. `GET /api/v1/auth/methods/?app=customer` and `?app=rider` → `{"methods":["phone","email"]}`. |
| Smoke | One real `POST /api/v1/auth/otp/request/` (customer, owner's phone) → 200; worker `accounts.send_otp_sms` → `MSG91 SMS accepted ... HTTP 200, type success` and `'sent'`. |
| Verify | `/health/ready` 200; `/admin/login/` 200; Celery `celery@`/`slow@` ready. Old images `01e0016`, `1c7724d`, `2ff583f`, `1178306`, `a231672`, `ff30e9c`, `f1cb51e`, `56b778d` kept. |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:01e0016 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo 01e0016 > DEPLOYED_SHA` (no DB restore needed). To stop SMS: `cp -p /srv/jqc-prod/env/backend.env.bak-20261130-sms /srv/jqc-prod/env/backend.env`, then the `up -d` above. To go back to email-only login without a rollback: Django admin login switch, or `set_login_methods(app, "email")` in the web shell.

### 2026-11-30 update 8: code `2d01b81` (owner approved: make phone OTP work)

MSG91 accepted Flow API sends of the SendOTP template but never delivered them. `2d01b81` adds `MSG91_OTP_TEMPLATE_ID`: when set, the OTP SMS goes through MSG91's SendOTP API (`/api/v5/otp`) with our own code. **No migrations** (`migrate --plan`: none). Staging and other sites checked before/after (`logs/sites-before-2d01b81.txt`, `logs/sites-after-2d01b81.txt`): identical status codes, `nginx -T` md5 unchanged, nginx untouched.

| Step | Result |
|---|---|
| Env | Backup `env/backend.env.bak-20261130-sendotp` (600). Added `MSG91_OTP_TEMPLATE_ID=6b0d42ced112bed11c02e2a3` to `env/backend.env` (600); the other MSG91/SMS lines are unchanged. |
| Code | Pre-deploy dump `backups/pre-2d01b81.dump` (600). `jqcprod-backend:2d01b81` built from pushed `main` (`git -c core.autocrlf=false archive`; source `src/2d01b81/`, log `logs/build-2d01b81.log`). `release` (`logs/release-2d01b81.log`): `check --deploy` no issues, no migrations. No static changes, so no static copy. beat stopped, then web/worker/worker-slow/beat up on the new image (one beat). `compose/DEPLOYED_SHA` = `2d01b81`. |
| Smoke | One real `POST /api/v1/auth/otp/request/` (customer, `+91******3160`) → 200; worker `accounts.send_otp_sms` → `MSG91 SMS accepted ... HTTP 200, type success` and `'sent'`. |
| Verify | `/health/ready` 200; `/admin/login/` 200; Celery `celery@`/`slow@` ready. Server outbound IP as MSG91 sees it: `138.252.101.117` (IPv4 only; host and worker have no IPv6 route). Old images `48a9520`, `01e0016`, `1c7724d`, `2ff583f`, `1178306`, `a231672`, `ff30e9c`, `f1cb51e`, `56b778d` kept. |

**Rollback:** `cp -p /srv/jqc-prod/env/backend.env.bak-20261130-sendotp /srv/jqc-prod/env/backend.env && cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:48a9520 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo 48a9520 > DEPLOYED_SHA` (no DB restore needed). The new env line is ignored by the old code, so restoring the env is optional.

### 2026-12-02 update 9: code `c6e24fb` (owner approved: "yes, push and update live server")

Admin-editable home screen texts: `GET /api/v1/config/app/` gains an optional `home` object (11 texts, all `null` until set in the admin); every earlier key is unchanged, so installed apps keep working. **Migration (additive):** `cms.0007_home_texts` (11 `AddField` on `appconfig`, blank default). No env change, no static changes. Staging and other sites checked before/after (`logs/sites-before-c6e24fb.txt`, `logs/sites-after-c6e24fb.txt`): identical status codes, `nginx -T` md5 unchanged, nginx untouched; staging (`jqc`) not touched.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:c6e24fb` built from pushed `main` (`git -c core.autocrlf=false archive`; source `src/c6e24fb/`, log `logs/build-c6e24fb.log`; static manifest present). Pre-deploy dump `backups/pre-c6e24fb.dump` (600, checked with `pg_restore -l`: 105 table-data entries). `migrate --plan`: only `cms.0007_home_texts`. `release` (`logs/release-c6e24fb.log`): `check --deploy` no issues, `cms.0007_home_texts` OK. beat stopped, then web/worker/worker-slow/beat up on the new image (one beat). `compose/DEPLOYED_SHA` = `c6e24fb`. |
| Verify | All 7 `jqcprod` containers up, web healthy; `https://quick.jivo.in/health/ready` 200 (`database`/`redis` ok); `/admin/login/` 200; `GET /api/v1/config/app/` 200 with `home` plus all 11 previous keys; `GET /api/v1/auth/methods/?app=customer` 200 (`phone`, `email`); `POST /api/v1/auth/otp/request/` with an invalid number → 400 `VALIDATION_ERROR` (endpoint responds; no SMS sent); Celery ping 2 nodes OK; no errors in the web log. Old images `2d01b81`, `48a9520`, `01e0016`, `1c7724d`, `2ff583f`, `1178306`, `a231672`, `ff30e9c`, `f1cb51e`, `56b778d` kept. |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:2d01b81 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo 2d01b81 > DEPLOYED_SHA` (the migration only adds columns with defaults, so the old code runs on the new schema; no DB restore needed. To undo the schema too, restore `backups/pre-c6e24fb.dump` with `pg_restore --clean`, which also drops anything saved after it).

### 2026-12-04 update 10: code `02501f3` (owner approved: "push this code also in live")

Restyled staff two-step sign-in pages (`templates/ops/mfa/*`, `static/ops/css/ops.css`, `apps/ops_console/mfa.py`). No migrations, no env change. Staging and other sites checked before/after (`logs/sites-before-02501f3.txt`, `logs/sites-after-02501f3.txt`): identical status codes, `nginx -T` md5 unchanged, nginx untouched; staging (`jqc`) not touched.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:02501f3` built from pushed `main` (`git -c core.autocrlf=false archive`; source `src/02501f3/`, log `logs/build-02501f3.log`). Pre-deploy dump `backups/pre-02501f3.dump` (600, checked with `pg_restore -l`: 105 table-data entries). `release` (`logs/release-02501f3.log`): `check --deploy` no issues, no migrations to apply. Static copied additively (`ops/css/ops.8e86561b32ac.css` new). beat stopped, then web/worker/worker-slow/beat up on the new image (one beat). `compose/DEPLOYED_SHA` = `02501f3`. |
| Verify | All 7 `jqcprod` containers up, web healthy; `https://quick.jivo.in/health/ready` 200 (`database`/`redis` ok); `/admin/login/` 200; `/ops/` 302 (to login); `/static/ops/css/ops.css` contains `.ops-mfa__card`; hashed `ops.8e86561b32ac.css` 200 `text/css`; `GET /api/v1/config/app/` 200; Celery ping 2 nodes OK; no errors in the web log. Old images `c6e24fb`, `2d01b81`, `48a9520`, `01e0016`, `1c7724d`, `2ff583f`, `1178306`, `a231672`, `ff30e9c`, `f1cb51e`, `56b778d` kept. |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:c6e24fb && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo c6e24fb > DEPLOYED_SHA` (no schema change; no DB restore needed; the old static files are still in place).

### 2026-12-04 staff account `sunnyji@gmail.com` (owner request)

Dump before: `backups/pre-staff-sunnyji.dump` (600, checked with `pg_restore -l`: 105 table-data entries). In the web shell (`02501f3`, one transaction, existing manager and `grant_store_access`): user id 16, email `sunnyji@gmail.com`, phone `+919487600996` (random, checked unused), name `Sunnyji`, active, staff, not superuser, password set with `set_password` (given to the owner directly; not stored here). Group `Store Staff`; store access `JIVOMP01` (Jivo Wellness Pvt. Ltd., the only store). Extra user-level permissions (kept by role sync): `inventory.adjust_stock`, `inventory.toggle_availability`; `catalog.add/change/view` for `product`, `productvariant`, `productimage`; `catalog.view_category`. No `catalog.manage_prices`, no delete permission. Two-step sign-in: not needed (Store Staff is not in `BASE_MFA_ROLES`), so no setup was allowed. Checked in a rolled-back transaction: `/admin/`, `/admin/catalog/product/add/` (new variant rows take MRP and selling price), `/admin/inventory/storeinventory/` and `.../inward/` all 200. Saved prices and store price overrides stay locked without `manage_prices` (ADR 0004). `https://quick.jivo.in/admin/login/` 200. Staging, other sites, nginx, code and images not touched.

**Undo:** in the web shell, `User.objects.filter(email="sunnyji@gmail.com").update(is_active=False)` (or delete user 16); or restore `backups/pre-staff-sunnyji.dump` with `pg_restore --clean` (also drops anything saved after it).

### 2026-12-05 update 11: code `046e523` (owner approved: "going live now")

Staff-created orders and store sales (manual orders), owner profit and loss with cost prices. **Migrations (all additive):** `catalog.0008_variantcost`, `inventory.0004_stockmovement_unit_cost`, `orders.0007_manual_orders`, `orders.0008_orderitem_unit_cost`, `payments.0005_payment_gateway_fee`, `reports.0003_view_profit_permission` (new columns have defaults or are nullable, so the two new check constraints hold for every existing row). No env change, no nginx or compose change. Staging (`jqc`) was updated and checked first (docs/deployment.md §14). Other sites checked before/after (names rebuilt from the current `nginx -T`, 27 names: `/srv/jqc/logs/server_names-046e523.txt`; `logs/sites-before-046e523.txt`, `logs/sites-after-046e523.txt`): identical status codes, `nginx -T` md5 unchanged (`3619c5c4…`), nginx untouched.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:046e523` built from pushed `main` (`git -c core.autocrlf=false archive`; source `src/046e523/`, log `logs/build-046e523.log`; static manifest present). The first two build tries failed on a short DNS/IPv6 outage reaching Docker Hub (`docker/dockerfile:1.7` lookup); the third built cleanly. Pre-deploy dump `backups/pre-046e523.dump` (+ `.sha256`, 600, checked with `pg_restore -l`: 105 table-data entries). `migrate --plan`: only the six migrations above. `release` (`logs/release-046e523.log`): `check --deploy` no issues, all six OK. Static copied additively. beat stopped, then web/worker/worker-slow/beat up on the new image (one beat). `compose/DEPLOYED_SHA` = `046e523`. |
| Roles | post_migrate role sync ran: `orders.create_staff_order` → Super Admin, Ops / Dispatch, Store Manager; `reports.view_profit` and `catalog.view/change_variantcost` → Super Admin only; no direct user grants. |
| Verify | All 7 `jqcprod` containers up, web healthy; `https://quick.jivo.in/health/ready` 200 (`database`/`redis` ok); `/admin/login/` 200; `/ops/` 302 to the login page (200); `GET /api/v1/config/app/` 200; Celery ping 2 nodes OK; no errors in the web log. Old images `02501f3`, `c6e24fb`, `2d01b81`, `48a9520`, `01e0016`, `1c7724d`, `2ff583f`, `1178306`, `a231672`, `ff30e9c`, `f1cb51e`, `56b778d` kept. |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:02501f3 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo 02501f3 > DEPLOYED_SHA` (the migrations only add a table, nullable/defaulted columns and permissions, so the old code runs on the new schema; no DB restore needed. To undo the schema too, restore `backups/pre-046e523.dump` with `pg_restore --clean`, which also drops anything saved after it).

### 2026-12-07 update 12: code `66127c9` (owner approved: "make it live")

24-hour promised delivery time, editable by staff (`AppConfig.delivery_promise_minutes`); purchase price and supplier bill no. at stock inward. **Migrations (all backward-compatible):** `catalog.0009_inward_cost_source` (choices only), `cms.0008_delivery_promise` (new column, default 1440), `inventory.0005_stockmovement_bill_no` (new column with `db_default ''`, plus a help-text-only alter of `unit_cost`). No env change, no nginx or compose change. Staging (`jqc`) was updated and checked first (docs/deployment.md §14). Other sites checked before/after (27 names from the current `nginx -T`: `/srv/jqc/logs/server_names-66127c9.txt`; `/srv/jqc/logs/sites-{before,after}-66127c9.txt`): identical status codes, `nginx -T` md5 unchanged (`3619c5c4…`), nginx untouched.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:66127c9` built from pushed `main` (`git -c core.autocrlf=false archive`; source `src/66127c9/`, log `logs/build-66127c9.log`; static manifest present). Pre-deploy dump `backups/pre-66127c9.dump` (+ `.sha256`, 600, checked with `pg_restore -l`: 106 table-data entries). `migrate --plan`: only the three migrations above. `release` (`logs/release-66127c9.log`): `check --deploy` no issues, all three OK. Static copied additively. beat stopped, then web/worker/worker-slow/beat up on the new image (one beat). `compose/DEPLOYED_SHA` = `66127c9`. |
| Verify | All 7 `jqcprod` containers up, web healthy; `https://quick.jivo.in/health/ready` 200 (`database`/`redis` ok); `/admin/login/` 200; `/ops/` 302 to the login page (200); `GET /api/v1/config/app/` 200; `GET /api/v1/serviceability/` at store JIVOMP01 returns `delivery_promise_text` "Delivery in 24 hours" (1440 min); Celery ping 2 nodes OK; no errors in the app logs. Old images kept. |
| Staff | User 16 `sunnyji@gmail.com` (owner request: may create orders from the panel). Before: group `Store Staff`, store access `JIVOMP01`, user-level perms as in the 2026-12-04 entry, no `orders.create_staff_order`. In the web shell: added the single user-level permission `orders.create_staff_order` (groups unchanged, no new store access). After: `can_create_staff_orders` True, stores `JIVOMP01` only; checked in a rolled-back transaction: `/ops/orders/new/` and `/ops/` 200. |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:046e523 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo 046e523 > DEPLOYED_SHA` (the new columns have DB defaults, so the old code runs on the new schema; no DB restore needed. To undo the schema too, restore `backups/pre-66127c9.dump` with `pg_restore --clean`, which also drops anything saved after it). **Undo the staff grant:** in the web shell, `User.objects.get(pk=16).user_permissions.remove(Permission.objects.get(content_type__app_label="orders", codename="create_staff_order"))`.

### 2026-12-07 update 13: code `318f6f9` (owner approved: "yes, make it live")

COD max order value has no upper limit any more (`backend/apps/stores/models.py`: `cod_max_order_value` removed from `PRICING_UPPER_BOUNDS`, a form/`clean()` bound only). **No migrations** (`migrate --plan`: no planned operations; `makemigrations --check`: no changes). No env, nginx or compose change. Production first, then staging (docs/deployment.md §14). Other sites checked before/after (27 names from the current `nginx -T`, same list as last time: `/srv/jqc/logs/server_names-318f6f9.txt`; `/srv/jqc/logs/sites-{before,after}-318f6f9.txt`): identical status codes, `nginx -T` md5 unchanged (`3619c5c4…`), nginx untouched.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:318f6f9` built from pushed `main` (`git -c core.autocrlf=false archive`; source `src/318f6f9/`, log `logs/build-318f6f9.log`; static manifest present). Pre-deploy dump `backups/pre-318f6f9.dump` (+ `.sha256`, 600, checked with `pg_restore -l`: 106 table-data entries). `release` (`logs/release-318f6f9.log`): `check --deploy` no issues, no migrations to apply. Static copied additively. beat stopped, then web/worker/worker-slow/beat up on the new image (one beat). `compose/DEPLOYED_SHA` = `318f6f9`. |
| Verify | All 7 `jqcprod` containers up, web healthy; `https://quick.jivo.in/health/ready` 200 (`database`/`redis` ok, also from outside); `/admin/login/` 200; `/ops/` 302 to login; `GET /api/v1/config/app/` 200; Celery ping 2 nodes OK; no errors in the web/worker/worker-slow/beat logs. In the web shell (nothing saved): `PricingConfig` pk 1 with `cod_max_order_value` 250000.00 passes `full_clean()`. Old images kept (`66127c9` and earlier). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:66127c9 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo 66127c9 > DEPLOYED_SHA` (no schema change; no DB restore needed. A COD max above 50,000 saved meanwhile stays in the DB; the old code only blocks editing it above 50,000 again).

### 2026-12-08 update 14: code `f720260` (owner approved: "update both servers")

Speed, error logging and login-limit fixes (OTP cooldown + hourly/IP limits, verify lockout, write throttles, rider location 30/min; `amount_captured` so refunds count every capture) plus the legal text fix for the Play rejection of the rider app (policies now name **Jivo Quick** and **Jivo Rider**, developer **Jivo Wellness Pvt. Ltd.**, Jivo Beverages as its brand). **Migrations:** `inventory.0006_stockmovement_store_time_idx`, `orders.0009_amount_captured`, `orders.0010_refund_within_captured` (pre-check: 0 orders breaking the new refund rule). Staging first, then production. No env, nginx or compose change.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:f720260` from pushed `main` (`git -c core.autocrlf=false archive`). Pre-deploy dump `backups/pre-f720260.dump` (+ `.sha256`, 600, 106 table-data entries). `release` (`logs/release-f720260.log`): no issues, the 3 migrations applied. Static copied additively. beat stopped, then web/worker/worker-slow/beat up (one beat). `DEPLOYED_SHA` = `f720260`. |
| Legal | The six pages had no admin edits (`updated_at == created_at`); old bodies saved in `logs/legal-f720260/`. `load_legal_pages --base-url https://quick.jivo.in` (dry run, then real): 6 page bodies changed, config already the same. |
| Verify | `/health/ready` 200 (database/redis ok, from outside); `/admin/login/` 200; `/ops/` 302; `/api/v1/config/app/` 200; `/legal/privacy/` shows the new names; Celery ping 2 nodes; no log errors. |
| Other sites | 27 names identical before/after (`/srv/jqc/logs/sites-{before,after}-f720260.txt`). `nginx -T` md5 is now `b2f03d56…` (someone else edited `frontend_exim` on 2026-12-08 06:12 IST, before this run); unchanged by us. exim.jivo.in 503, eximbe.jivo.in 502, www.ecom.jivo.in 502 were already so before the run (not ours). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:318f6f9 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo 318f6f9 > DEPLOYED_SHA` (old code does not maintain `amount_captured`; schema rollback only by restoring `pre-f720260.dump`; legal text from `logs/legal-f720260/*-before.html`).

### 2026-12-08 update 15: code `6cb86ff` (owner approved: "update both servers")

Legal text only: the contact page labels the GSTIN as "GSTIN (Jivo Beverages Pvt. Ltd.): 06AAGCJ4460J1ZG" (owner: the GSTIN belongs to Jivo Beverages). **No migrations.** Staging first, then production. Dump `backups/pre-6cb86ff.dump` (+ `.sha256`, 600, 106 entries); `release` OK; `load_legal_pages` changed only the contact page (old body in `logs/legal-f720260/contact-before-6cb86ff.html`). Verified `/health/ready`, `/admin/login/`, `/ops/`, `/api/v1/config/app/`, `/legal/contact/` from outside; Celery 2 nodes; other sites identical, `nginx -T` md5 `b2f03d56…` unchanged.

**Rollback:** as update 14 with `jqcprod-backend:f720260` (the contact text stays in the DB; rerun `load_legal_pages` from the old image to undo it).

### 2026-12-08 Play reviewer rider (owner request)

For the Play review of Jivo Rider: user 22 (`review.rider@jivo.in`, fixed code from `STORE_REVIEW_LOGINS`) registered and approved through the rider and KYC services as Rider id 1 "Play Reviewer": BICYCLE, home store `JIVOMP01`, `cash_limit` 0.00, dummy documents ("REVIEW - DUMMY DOCUMENT") and dummy bank details, left OFFLINE. There is no flag to exclude it from dispatch: it can only go online within 2 km of the store, and staff must not assign orders to it by hand. Undo: `kyc.suspend_rider(1, by=<superuser>, reason="Play review finished")`.

### 2026-12-10 update 16: code `1f86d32` (owner approved: "make it live now", including the migration)

Staff orders: custom unit price (`orders.set_custom_price`), vehicle/driver details, pay later, All orders page. **Migration:** `orders.0011_staff_order_extras` only (`migrate --plan` showed nothing else): new columns with `db_default` or nullable, a new permission, `order_store_payment_mode_self_only` dropped and re-added (now also allows pay later), three new check constraints that hold on existing rows. Production first, then staging. No env, nginx or compose change.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:1f86d32` from pushed `main` (`git -c core.autocrlf=false archive`; log `logs/build-1f86d32.log`; static manifest present). Pre-deploy dump `backups/pre-1f86d32.dump` (+ `.sha256`, 600, 106 table-data entries). `release` (`logs/release-1f86d32.log`): no issues, `orders.0011_staff_order_extras` OK. Static copied additively. beat stopped, then web/worker/worker-slow/beat up (one beat). `DEPLOYED_SHA` = `1f86d32`; `DEPLOYED_IMAGE` (new file) = `jqcprod-backend:1f86d32`. |
| Roles | post_migrate role sync: `orders.set_custom_price` → Super Admin and Store Manager (checked in the shell). |
| Verify | `/health/ready` 200 (database/redis ok, from outside); `/ops/orders/` 302 to `/admin/login/`; `/admin/login/` 200; `/api/v1/config/app/` 200; `Order._meta.get_field("pay_later")` exists; orders 2 / items 4 before and after (read-only shell); Celery ping 2 nodes; no web log errors. Nothing seeded, nothing deleted. |
| Other sites | `nginx -T` changed by someone else before this run (`sites-enabled/global-multi-app.conf`, 2026-12-10 13:20 IST): new md5 baseline `c270e792…`, 22 server names (bi, www.bi, hr, sapportal, offer.jivomart.in no longer served, 404). Checked the 27-name union before/after (`/srv/jqc/logs/server_names-check-1f86d32.txt`, `sites-{before,after}-1f86d32.txt`): identical; md5 unchanged by us. |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:6cb86ff && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo 6cb86ff > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (new columns have DB defaults or are nullable, so the old code still inserts orders; a pay-later order made meanwhile keeps `PAYMENT_PENDING`, which the old code does not know. Schema rollback only by restoring `backups/pre-1f86d32.dump` with `pg_restore --clean`, which drops anything saved after it).

### 2026-12-10 update 17: code `e80ea4a` (owner approved: "make it live now", including the migration)

Staff orders: staff can remove the offer (no free cartons) on a staff order. **Migration:** `orders.0012_order_offer_removed` only (`migrate --plan` showed nothing else): one BooleanField `offer_removed` with `db_default` False. Production first, then staging. No env, nginx or compose change.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:e80ea4a` from pushed `main` (`git -c core.autocrlf=false archive`; log `logs/build-e80ea4a.log`; static manifest present). Pre-deploy dump `backups/pre-e80ea4a.dump` (+ `.sha256`, 600, 106 table-data entries). `release` (`logs/release-e80ea4a.log`): no issues, `orders.0012_order_offer_removed` OK. Static copied additively. beat stopped, then web/worker/worker-slow/beat up (one beat). `DEPLOYED_SHA` = `e80ea4a`; `DEPLOYED_IMAGE` = `jqcprod-backend:e80ea4a`. |
| Verify | `/health/ready` 200 (database/redis ok, from outside); `/ops/orders/new/` 302 to `/admin/login/`; `/admin/login/` 200; `/api/v1/config/app/` 200; `Order._meta.get_field("offer_removed")` exists; orders 2 / items 4 before and after; Celery ping 2 nodes; no web log errors. Nothing seeded, nothing deleted. |
| Other sites | `nginx -T` md5 `c270e792…` before and after (unchanged); the 27-name union identical before/after (`/srv/jqc/logs/sites-{before,after}-e80ea4a.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:1f86d32 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo 1f86d32 > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (the new column has a DB default, so the old code still inserts orders). Schema rollback only by restoring `backups/pre-e80ea4a.dump` with `pg_restore --clean`, which drops anything saved after it.

### 2026-12-10 manual data fix: order JV-261210-000006 quantity (owner request, ~18:34 IST, done by the PM)

Staff order JV-261210-000006 was saved with 999 cases because the Ops Console capped the quantity at 999 (fixed in update 18). Corrected by hand: quantity 999 → 1200 cases, total ₹69,930 → ₹84,000; one extra SALE stock movement of -201 (on hand 201 → 0); invoice `JIVOMP01/26-27/000001` values updated in place and its PDF re-rendered; audit log entry `order.quantity_corrected`. Backup taken first: `backups/pre-qtyfix-20261210.dump` (+ `.sha256`). Undo only by restoring that dump (drops anything saved after it).

### 2026-12-10 update 18: code `d6bc499` (owner approved, urgent)

Ops Console staff orders: the quantity limit is now 99,999 instead of silently capping at 999. Code only, **no migrations** (`migrate --plan`: no planned operations). Production first, then staging. No env, nginx or compose change. No data touched (the manual fix above was left as is).

| Step | Result |
|---|---|
| Code | `jqcprod-backend:d6bc499` from pushed `main` (`git -c core.autocrlf=false archive`; source `src/d6bc499/`, log `logs/build-d6bc499.log`; static manifest present). Pre-deploy dump `backups/pre-d6bc499.dump` (+ `.sha256`, 600, 106 table-data entries). `release` (`logs/release-d6bc499.log`): no issues, no migrations to apply. Static copied additively. beat stopped, then web/worker/worker-slow/beat up (one beat). `DEPLOYED_SHA` = `d6bc499`; `DEPLOYED_IMAGE` = `jqcprod-backend:d6bc499`. |
| Verify | `/health/ready` 200 (database/redis ok, from outside); `/admin/login/` 200; `/ops/orders/new/` 302 to `/admin/login/`; orders 5 / items 7 before and after (`logs/counts-{before,after}-d6bc499.txt`), JV-261210-000006 still DELIVERED; Celery ping 2 nodes; no errors in the logs. |
| Other sites | `nginx -T` md5 `c270e792…` before and after (unchanged); the 27-name union identical before/after (`/srv/jqc/logs/sites-{before,after}-d6bc499.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:e80ea4a && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo e80ea4a > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (no schema change, no restore needed).

### 2026-12-11 update 19: code `a7dba40` (owner approved, urgent, including the migrations)

Code-audit fixes, saved customers, customer ledger and part payments on staff pay-later orders (DL-88), per-task Celery time limits (settings only, no env). **Migrations:** `orders.0013_customer_ledger` and `orders.0014_backfill_customer_ledger` only (`migrate --plan` showed nothing else): new `OrderPayment` and `StaffCustomer` tables, `Order.amount_received` with `db_default` 0, new `orders.reverse_payment` permission, new check constraints that hold on existing rows; 0014 backfills (idempotent). Production first, then staging. No env, nginx or compose change.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:a7dba40` from pushed `main` (`git -c core.autocrlf=false archive`; source `src/a7dba40/`, log `logs/build-a7dba40.log`; static manifest present). Pre-deploy dump `backups/pre-a7dba40.dump` (+ `.sha256`, 600, 106 table-data entries). `release` (`logs/release-a7dba40.log`): both migrations OK. New deploy **warnings** (expected, `--fail-level ERROR`, env not changed): `core.W002` POSTGRES_SSLMODE is `disable`; `core.W003` no DB connection reuse (POSTGRES_POOL off, CONN_MAX_AGE 0). Static copied additively. beat stopped, then web/worker/worker-slow/beat up (one beat). `DEPLOYED_SHA` = `a7dba40`; `DEPLOYED_IMAGE` = `jqcprod-backend:a7dba40`. |
| Data | Backfill: `OrderPayment` 0 (no pay-later order was COD_COLLECTED), `StaffCustomer` 2 (= distinct store/customer pairs of the 4 staff orders). Orders 5 / items 7 before and after (`logs/counts-{before,after}-a7dba40.txt`). JV-261210-000006 still DELIVERED, PAYMENT_PENDING, grand_total 84000.00, amount_received 0.00. Role sync: `orders.reverse_payment` → Store Manager, Super Admin. Nothing else changed, nothing deleted. |
| Verify | `/health/ready` 200 (database/redis ok, from outside); `/admin/login/` 200; `/ops/customers/` and `/ops/orders/` 302 to `/admin/login/`; Celery ping 2 nodes; no errors in the logs. |
| Other sites | `nginx -T` md5 `c270e792…` before and after (unchanged); the 27-name union identical before/after (`/srv/jqc/logs/sites-{before,after}-a7dba40.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:d6bc499 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo d6bc499 > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (new tables and the `amount_received` column with a DB default are harmless to the old code; payments recorded meanwhile stay in `OrderPayment`, which the old code ignores). Schema rollback only by restoring `backups/pre-a7dba40.dump` with `pg_restore --clean`, which drops anything saved after it.

### 2026-12-11 update 20: code `a20c095` (owner approved)

Finance gets read-only access to the customer ledger pages (customers, ledger, payment history) in the Ops Console; role sync adds `orders.view_staffcustomer` and `orders.view_orderpayment` to Finance. Code only, **no migrations** (`migrate --plan`: no planned operations). Production first, then staging. No env, nginx or compose change. No data touched.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:a20c095` from pushed `main` (`git -c core.autocrlf=false archive`; source `src/a20c095/`, log `logs/build-a20c095.log`; static manifest present). Pre-deploy dump `backups/pre-a20c095.dump` (+ `.sha256`, 600, 108 table-data entries). `release` (`logs/release-a20c095.log`): no migrations to apply; only the known warnings `core.W002`/`core.W003`. Static copied additively. beat stopped, then web/worker/worker-slow/beat up (one beat). `DEPLOYED_SHA` = `a20c095`; `DEPLOYED_IMAGE` = `jqcprod-backend:a20c095`. |
| Data | Orders 5 / items 7 before and after (`logs/counts-{before,after}-a20c095.txt`). Role sync (read-only shell check): Finance had neither permission before, has `orders.view_staffcustomer` and `orders.view_orderpayment` after. |
| Verify | `/health/ready` 200 (database/redis ok, from outside); `/admin/login/` 200; `/ops/customers/` 302 to `/admin/login/`; Celery ping 2 nodes; no errors in the logs. |
| Other sites | `nginx -T` md5 `c270e792…` before and after (unchanged); the 27-name union identical before/after (`/srv/jqc/logs/sites-{before,after}-a20c095.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:a7dba40 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo a7dba40 > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (no DB restore needed; the two extra Finance permissions stay but the old code does not use them).

### 2026-12-12 update 21: code `32d766e` + env `STAFF_MFA_EXEMPT_EMAILS` (owner approved)

Per-email two-step sign-in exemption (DL-89). Code only, **no migrations** (`migrate --plan`: no planned operations). Env: `STAFF_MFA_EXEMPT_EMAILS=gurnam@jivo.in` appended to `env/backend.env` (600); copy before the change `env/backend.env.bak-20261212-mfaexempt` (600). No nginx or compose change; staging (`jqc`) not touched.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:32d766e` from pushed `main` (`git -c core.autocrlf=false archive`; source `src/32d766e/`, log `logs/build-32d766e.log`; static manifest present). Pre-change dump `backups/pre-staff-gurnam.dump` (+ `.sha256`, 600, 108 table-data entries). `release` (`logs/release-32d766e.log`): no migrations to apply; only the known warnings `core.W002`/`core.W003`. Static copied additively. beat stopped, then web/worker/worker-slow/beat up (one beat). `DEPLOYED_SHA` = `32d766e`; `DEPLOYED_IMAGE` = `jqcprod-backend:32d766e`. Old image `a20c095` kept. |
| Verify | `/health/ready` 200 and `/admin/login/` 200 (from outside); Celery ping 2 nodes; no errors in the web log. Web shell: `exempt_emails()` = `gurnam@jivo.in`; `requires_mfa` still True for the existing Super Admin (user 1). |
| Staff user | `gurnam@jivo.in` / `+919999509603` already belonged to one existing customer account (user 33, "Gurnam Singh", created 2026-12-10, 0 orders). Owner decided to promote it, matching user 1: in the web shell (`32d766e`, one transaction) `is_staff` and `is_superuser` True, group `Super Admin`, store access `JIVOMP01` (`grant_store_access`), password set with `set_password` (sent over stdin; given to the owner directly, not stored here). Customer fields untouched. Checks: `check_password` True; `requires_mfa` False for user 33, still True for user 1; test client in a rolled-back transaction: `/admin/` 200 for user 33, user 1 redirected to `/ops/mfa/verify/`. |
| Other sites | `nginx -T` md5 `4d12e0dd…` before and after (new baseline; someone else changed nginx since `c270e792…`); the 27-name union identical before/after (`/srv/jqc/logs/sites-{before,after}-32d766e.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:a20c095 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo a20c095 > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (no schema change). Env: `cp -p /srv/jqc-prod/env/backend.env.bak-20261212-mfaexempt /srv/jqc-prod/env/backend.env`, then the same `up -d` (the old code ignores the new variable anyway). Staff user: in the web shell, `User.objects.filter(id=33).update(is_staff=False, is_superuser=False)` plus remove the group and store access (or restore `backups/pre-staff-gurnam.dump` with `pg_restore --clean`, which drops anything saved after it).

### 2026-12-17 update 22: code `b2315c3` (owner approved)

Remarks box on the staff New order page, shown on the order page and the All orders list. Code and template only, **no migrations** (`migrate --plan`: no planned operations). No env, nginx or compose change; staging (`jqc`) not touched.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:b2315c3` from pushed `main` (`git -c core.autocrlf=false archive`; source `src/b2315c3/`, no CR in Dockerfile/.dockerignore; log `logs/build-b2315c3.log`; static manifest present). Pre-deploy dump `backups/pre-b2315c3.dump` (+ `.sha256`, 600, 108 table-data entries). `release` (`logs/release-b2315c3.log`): no migrations to apply; only the known warnings `core.W002`/`core.W003`. Static copied additively. beat stopped, then web/worker/worker-slow/beat up (one beat). `DEPLOYED_SHA` = `b2315c3`; `DEPLOYED_IMAGE` = `jqcprod-backend:b2315c3`. Old image `32d766e` kept. |
| Side effect | The first `docker compose run` of this update (Docker Compose now v5.8.1) also **recreated the `redis` and `minio` containers** (06:56 UTC; same images, same volumes; postgres untouched). Redis has no persistence by design, so the cache, any queued Celery tasks and pending OTP codes were dropped once; sessions are in the DB. MinIO data is on its volume. Both healthy right after. |
| Data | Orders 11 / items 16 before and after (`logs/counts-{before,after}-b2315c3.txt`). Nothing changed, nothing deleted. |
| Verify | `/health/ready` 200 (database/redis ok, from outside); `/admin/login/` 200; `/ops/`, `/ops/orders/` and `/ops/orders/new/` 302 to `/admin/login/`; web healthy; Celery ping 2 nodes; no errors in the web/worker/worker-slow/beat logs; the new template has the remarks field. |
| Other sites | `nginx -T` md5 `4d12e0dd…` before and after (unchanged); the 27-name list identical before/after (`/srv/jqc/logs/sites-{before,after}-b2315c3.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:32d766e && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo 32d766e > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (no schema change; remarks typed meanwhile stay in the DB but the old pages do not show them).

### 2026-12-17 update 23: code `1e5ed91` (user approved, including the migration)

Max quantity per order up to 1,00,000 (default 30,000). One migration, `catalog.0010_variant_max_qty_100000` (`migrate --plan` showed nothing else): AlterField smallint → integer on `productvariant.max_qty_per_order` and its history table, no data change. Staging first, then production. No env, nginx or compose change.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:1e5ed91` from pushed `main` (`git -c core.autocrlf=false archive`; source `src/1e5ed91/`, no CR in Dockerfile/.dockerignore; log `logs/build-1e5ed91.log`; static manifest present). Pre-deploy dump `backups/pre-1e5ed91.dump` (+ `.sha256`, 600, 108 table-data entries). `release` (`logs/release-1e5ed91.log`): 0010 applied; only the known warnings `core.W002`/`core.W003`. Static copied additively. beat stopped, then web/worker/worker-slow/beat up with `--no-deps` (one beat; redis/minio/postgres not recreated). `DEPLOYED_SHA` = `1e5ed91`; `DEPLOYED_IMAGE` = `jqcprod-backend:1e5ed91`. Old image `b2315c3` kept. |
| Data | Orders 11 / items 16 before and after. Column type `integer` on both tables after; `max_qty_per_order` unchanged (3 variants, all 32767, same md5 before/after; history 9 rows same md5; `logs/maxqty-{before,after}-1e5ed91.txt`). |
| Verify | `showmigrations catalog`: 0010 applied. `/health/ready` 200 (database/redis ok); `/admin/login/` 200; `/ops/` 302 to `/admin/login/?next=/ops/` (200); web healthy; Celery ping 2 nodes; no errors in the web/worker/worker-slow/beat logs. |
| Other sites | `nginx -T` md5 `4d12e0dd…` before and after (unchanged); the 27-name list identical before/after (`/srv/jqc/logs/sites-{before,after}-prod-1e5ed91.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:b2315c3 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d web worker worker-slow beat && echo b2315c3 > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (the wider integer column is harmless to the old code; no DB restore needed).

### 2026-12-17 update 24: code `8692ec7` (user approved, including the env change)

Referral share link: public page `/r/<CODE>` (Android → Play Store with the install referrer, other devices → an invite page) and `/.well-known/assetlinks.json` + `/.well-known/apple-app-site-association`. **No migrations** (`migrate --plan`: no planned operations). Staging first, then production. No nginx or compose change (`/.well-known/` other than `acme-challenge/` already goes to Django through `location /`).

| Step | Result |
|---|---|
| Env | `backend.env` backed up to `env/backend.env.bak-20261217-referral` (600), then `REFERRAL_LINK_BASE_URL=https://quick.jivo.in` appended (file still 600). `PLAY_STORE_PACKAGE`, `APP_STORE_URL`, `ANDROID_APP_LINK_SHA256`, `APPLE_TEAM_ID`, `IOS_BUNDLE_ID` left unset (defaults; no SHA-256 / Team ID yet). |
| Code | `jqcprod-backend:8692ec7` from pushed `main` (`git -c core.autocrlf=false archive`; source `src/8692ec7/`, no CR in Dockerfile; log `logs/build-8692ec7.log`; static manifest present). Pre-deploy dump `backups/pre-8692ec7.dump` (+ `.sha256`, 600, 108 table-data entries). `release` (`logs/release-8692ec7.log`): no migrations to apply; only the known warnings `core.W002`/`core.W003`. Static copied additively. beat stopped, then web/worker/worker-slow/beat up with `--no-deps` (one beat; redis/minio/postgres not recreated). `DEPLOYED_SHA` = `8692ec7`; `DEPLOYED_IMAGE` = `jqcprod-backend:8692ec7`. Old image `1e5ed91` kept. |
| Data | Orders 11 / items 16 before and after (`logs/counts-{before,after}-8692ec7.txt`). |
| Verify | From outside: `/health/ready` 200; `/admin/login/` 200; `/ops/` 302 to `/admin/login/?next=/ops/` (200). `/r/ABC123` with an Android UA → 302 to `https://play.google.com/store/apps/details?id=in.jivo.quick&referrer=jivo_ref%3DABC123`; with an iPhone UA → 200 `text/html`. `/.well-known/assetlinks.json` → 200 `application/json` `[]`; `/.well-known/apple-app-site-association` → 200 `application/json` `{"applinks": {"apps": [], "details": []}}` (served by Django, not shadowed by nginx). web healthy; Celery ping 2 nodes; no errors in the web/worker/worker-slow/beat logs. |
| Other sites | `nginx -T` md5 `4d12e0dd…` before and after (unchanged); the name list identical before/after (`/srv/jqc/logs/sites-{before,after}-prod-8692ec7.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:1e5ed91 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d --no-deps web worker worker-slow beat && echo 1e5ed91 > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (no schema change). Env: `cp -p /srv/jqc-prod/env/backend.env.bak-20261217-referral /srv/jqc-prod/env/backend.env` (the old code ignores the new variable anyway).

### 2026-12-17 update 25: code `fc25ff0` (user approved)

Packing console cards show the delivery address, a map link and the order remarks. **No migrations** (`migrate --plan`: no planned operations). Staging first, then production. No env, nginx or compose change.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:fc25ff0` from pushed `main` (`git -c core.autocrlf=false archive`; source `src/fc25ff0/`, no CR in Dockerfile; log `logs/build-fc25ff0.log`; static manifest present). Pre-deploy dump `backups/pre-fc25ff0.dump` (+ `.sha256`, 600, 108 table-data entries). `release` (`logs/release-fc25ff0.log`): no migrations to apply; only the known warnings `core.W002`/`core.W003`. Static copied additively. beat stopped, then web/worker/worker-slow/beat up with `--no-deps` (one beat; redis/minio/postgres not recreated). `DEPLOYED_SHA` = `fc25ff0`; `DEPLOYED_IMAGE` = `jqcprod-backend:fc25ff0`. Old image `8692ec7` kept. |
| Data | Orders 12 / items 17 before and after (`logs/counts-{before,after}-fc25ff0.txt`). |
| Verify | From outside: `/health/ready` 200; `/admin/login/` 200; `/ops/` and `/ops/store/` 302 to `/admin/login/?next=...` (200). web healthy; Celery ping 2 nodes; no errors in the web/worker/worker-slow/beat logs. |
| Other sites | `nginx -T` md5 `4d12e0dd…` before and after (unchanged); the name list identical before/after (`/srv/jqc/logs/sites-{before,after}-prod-fc25ff0.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:8692ec7 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d --no-deps web worker worker-slow beat && echo 8692ec7 > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (no schema change).

### 2026-12-17 update 26: code `c9ccaf8` (user approved)

Print slip as a bill (store header, customer address/phone, items and totals; new `static/ops/css/slip.css`). **No migrations** (`migrate --plan`: no planned operations). Staging first, then production. No env, nginx or compose change.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:c9ccaf8` from pushed `main` (`git -c core.autocrlf=false archive`; source `src/c9ccaf8/`, no CR in Dockerfile; log `logs/build-c9ccaf8.log`; static manifest present). Pre-deploy dump `backups/pre-c9ccaf8.dump` (+ `.sha256`, 600, 108 table-data entries). `release` (`logs/release-c9ccaf8.log`): no migrations to apply; only the known warnings `core.W002`/`core.W003`. Static copied additively; `ops/css/slip.css` → `ops/css/slip.a5869c238aed.css` in `static/staticfiles.json`. beat stopped, then web/worker/worker-slow/beat up with `--no-deps` (one beat; redis/minio/postgres not recreated). `DEPLOYED_SHA` = `c9ccaf8`; `DEPLOYED_IMAGE` = `jqcprod-backend:c9ccaf8`. Old image `fc25ff0` kept. |
| Data | Orders 12 / items 17 before and after (`logs/counts-{before,after}-c9ccaf8.txt`). |
| Verify | From outside: `/health/ready` 200; `/admin/login/` 200; `/ops/` 302 to `/admin/login/?next=/ops/` (200); `/static/ops/css/slip.a5869c238aed.css` 200 `text/css`. web healthy; Celery ping 2 nodes; no errors in the web/worker/worker-slow/beat logs. |
| Other sites | `nginx -T` md5 `4d12e0dd…` before and after (unchanged); the name list identical before/after (`/srv/jqc/logs/sites-{before,after}-prod-c9ccaf8.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:fc25ff0 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d --no-deps web worker worker-slow beat && echo fc25ff0 > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (no schema change).

### 2026-12-18 update 27: code `1c5e023` (user approved)

Ops Console "New customers" page with a date filter and Excel download (ops_console Python + 2 templates). **No migrations** (`migrate --plan`: no planned operations). Staging first, then production. No env, nginx or compose change; no new static files.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:1c5e023` from pushed `main` (`git -c core.autocrlf=false archive`; source `src/1c5e023/`, no CR in Dockerfile; log `logs/build-1c5e023.log`; static manifest present). Pre-deploy dump `backups/pre-1c5e023.dump` (+ `.sha256`, 600, 108 table-data entries). `release` (`logs/release-1c5e023.log`): no migrations to apply; only the known warnings `core.W002`/`core.W003`. Static copied additively. beat stopped, then web/worker/worker-slow/beat up with `--no-deps` (one beat; redis/minio/postgres not recreated). `DEPLOYED_SHA` = `1c5e023`; `DEPLOYED_IMAGE` = `jqcprod-backend:1c5e023`. Old image `c9ccaf8` kept. |
| Data | Orders 13 / items 19 before and after (`logs/counts-{before,after}-1c5e023.txt`). |
| Verify | From outside: `/health/ready` 200; `/admin/login/` 200; `/ops/customers/new-customers/` 302 to `/admin/login/?next=/ops/customers/new-customers/` (200). web healthy; Celery ping 2 nodes; no errors in the web/worker/worker-slow/beat logs. |
| Other sites | `nginx -T` md5 `4d12e0dd…` before and after (unchanged); the name list identical before staging and after production (`/srv/jqc/logs/sites-{before,after}-1c5e023.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:c9ccaf8 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d --no-deps web worker worker-slow beat && echo c9ccaf8 > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (no schema change).

### 2026-12-18 update 28: code `10c9140` (user approved)

Staff can accept an app order with no rider (the store delivers): orders `store_ops` + dispatch services, Ops Console/admin UI, templates and `static/ops/js/orders.js`. **No migrations** (`migrate --plan`: no planned operations). Staging first, then production. No env, nginx or compose change.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:10c9140` from pushed `main` (`git -c core.autocrlf=false archive`; source `src/10c9140/`, no CR in Dockerfile; log `logs/build-10c9140.log`; static manifest present). Pre-deploy dump `backups/pre-10c9140.dump` (+ `.sha256`, 600, 108 table-data entries). `release` (`logs/release-10c9140.log`): no migrations to apply; only the known warnings `core.W002`/`core.W003`. Static copied additively; `ops/js/orders.js` → `ops/js/orders.717e338ef8cf.js`. beat stopped, then web/worker/worker-slow/beat up with `--no-deps` (one beat; redis/minio/postgres not recreated; restart count 0). `DEPLOYED_SHA` = `10c9140`; `DEPLOYED_IMAGE` = `jqcprod-backend:10c9140`. Old image `1c5e023` kept. |
| Data | Orders 13 / items 19 before and after (`logs/counts-{before,after}-10c9140.txt`). |
| Verify | From outside: `/health/ready` 200; `/admin/login/` 200; `/ops/` 302 to `/admin/login/?next=/ops/`; `/static/ops/js/orders.717e338ef8cf.js` 200. web healthy; Celery ping 2 nodes; no errors in the web/worker/worker-slow/beat logs. |
| Other sites | `nginx -T` md5 `4d12e0dd…` before and after (unchanged); the name list identical before staging and after production (`/srv/jqc/logs/sites-{before,after}-10c9140.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:1c5e023 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d --no-deps web worker worker-slow beat && echo 1c5e023 > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (no schema change).

### 2026-12-24 update 29: code `9ab6096` (user approved, including the migration)

App activity tracking (customer funnel): new app `apps.analytics`, public `POST /api/v1/events/`, `manage.py funnel_report`, beat task `analytics.purge_old_events` (slow queue, daily 04:05 IST). One migration, `analytics.0001_initial` (`migrate --plan` showed nothing else): one new table, no change to existing tables. Staging first, then production. No env, nginx or compose change (`APP_EVENTS_RATE`, `APP_EVENTS_IP_RATE`, `APP_EVENT_RETENTION_DAYS` left at their defaults).

| Step | Result |
|---|---|
| Code | `jqcprod-backend:9ab6096` from pushed `main` (`git -c core.autocrlf=false archive`; source `src/9ab6096/`, no CR in Dockerfile; log `logs/build-9ab6096.log`; static manifest present). Pre-deploy dump `backups/pre-9ab6096.dump` (+ `.sha256`, 600, 108 table-data entries). `release` (`logs/release-9ab6096.log`): 0001 applied; only the known warnings `core.W002`/`core.W003`. Static copied additively. beat stopped, then web/worker/worker-slow/beat up with `--no-deps` (one beat; redis/minio/postgres not recreated; restart count 0). `DEPLOYED_SHA` = `9ab6096`; `DEPLOYED_IMAGE` = `jqcprod-backend:9ab6096`. Old image `10c9140` kept. |
| Data | Orders 13 / items 19 before and after (`logs/counts-{before,after}-9ab6096.txt`). |
| Verify | From outside: `/health/ready` 200; `/admin/login/` 200; `/ops/` 302 to login. Anonymous `POST https://quick.jivo.in/api/v1/events/` (one `app_open`) → 202 `{"accepted":1,"skipped":0}`; that one test row (device `deploycheck-9ab6096-prod`) was then deleted. `showmigrations analytics`: 0001 applied; `funnel_report --days 1` runs; periodic task `purge-old-app-events` present and enabled. web healthy; Celery ping 2 nodes; no errors in the web/worker/worker-slow/beat logs. |
| Other sites | `nginx -T` md5 `4d12e0dd…` before and after (unchanged); the name list identical before staging and after production (`/srv/jqc/logs/sites-{before,after}-9ab6096.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:10c9140 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d --no-deps web worker worker-slow beat && echo 10c9140 > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE` (the old code ignores the new table; no DB restore needed).


### 2026-12-24 update 30: code `7f2ffa0` (user asked: "update privacy page")

Privacy page only: the "Device and app" bullet now lists app usage events (screens opened, cart and checkout steps, random install id, kept 180 days), matching `docs/legal/policies.md`. Only `backend/apps/cms/legal_pages.py` changed since `9ab6096`; no migrations. Staging first, then production. No env, nginx or compose change.

| Step | Result |
|---|---|
| Code | `jqcprod-backend:7f2ffa0` from pushed `main` (`git -c core.autocrlf=false archive`; source `src/7f2ffa0/`, no CR in Dockerfile; log `logs/build-7f2ffa0.log`; static manifest present). Pre-deploy dump `backups/pre-7f2ffa0.dump` (+ `.sha256`, 600, 109 table-data entries). `release` (`logs/release-7f2ffa0.log`): no migrations to apply; only the known warnings `core.W002`/`core.W003`. Static copied additively. beat stopped, then web/worker/worker-slow/beat up with `--no-deps` (one beat; restart count 0). `DEPLOYED_SHA` = `7f2ffa0`; `DEPLOYED_IMAGE` = `jqcprod-backend:7f2ffa0`. Old image `9ab6096` kept. |
| Legal | Live page saved first: `logs/legal-7f2ffa0/privacy-live-before.html`. `load_legal_pages --base-url https://quick.jivo.in --dry-run` (`logs/legal-dryrun-7f2ffa0.log`): 1 change, privacy body only. Then loaded (`logs/legal-7f2ffa0.log`): `Done: 1 change(s) written`. `terms_version` unchanged (2026-11-28), so users are not asked to re-accept. After copy `logs/legal-7f2ffa0/privacy-live-after.html`. |
| Data | Orders 13 / items 19 before and after (`logs/counts-{before,after}-7f2ffa0.txt`). |
| Verify | From outside: `/health/ready` 200; `/admin/login/` 200; `/ops/` 302 to login; `https://quick.jivo.in/legal/privacy/` shows the "app usage events" line. Celery ping 2 nodes; no errors in the web/worker/worker-slow/beat logs. |
| Other sites | `nginx -T` md5 `4d12e0dd…` before and after (unchanged); the name list identical before staging and after production (`/srv/jqc/logs/sites-{before,after}-7f2ffa0.txt`). |

**Rollback:** `cd /srv/jqc-prod/compose && export JQCPROD_IMAGE=jqcprod-backend:9ab6096 && docker compose -p jqcprod -f compose.prod.yml stop beat && docker compose -p jqcprod -f compose.prod.yml up -d --no-deps web worker worker-slow beat && echo 9ab6096 > DEPLOYED_SHA && echo $JQCPROD_IMAGE > DEPLOYED_IMAGE`. The privacy text lives in the DB, so it stays new after an image rollback; to put the old text back, restore the body from `logs/legal-7f2ffa0/privacy-live-before.html` in the admin.

**Next (2026-11-27):** stores/staff (step 6), backups and monitoring (step 7), SMS (P4), production Firebase (P5).

**Earlier next steps (2026-11-26):** P1 domain + DNS, then the one nginx file and TLS (step 5), real data (step 6), backups
and monitoring (step 7). Online payment: put the Razorpay **live** keys and webhook secret in
`backend.env`, set `ONLINE_PAYMENTS_ENABLED=true`, run `release`, restart web and workers.

**Stop the app only (keeps DB and infra):**
```bash
cd /srv/jqc-prod/compose && JQCPROD_IMAGE=jqcprod-backend:e80ea4a docker compose -p jqcprod -f compose.prod.yml stop web worker worker-slow beat
```

**Undo (touches only production):**
```bash
cd /srv/jqc-prod/compose && JQCPROD_IMAGE=x docker compose -p jqcprod -f compose.prod.yml down   # keeps volumes
# full removal, only if nothing is needed:
docker volume rm jqcprod_pgdata jqcprod_redisdata jqcprod_miniodata; docker image rm jqcprod-backend:3bdb522 jqcprod-backend:56b778d jqcprod-backend:f1cb51e jqcprod-backend:ff30e9c jqcprod-backend:a231672 jqcprod-backend:1178306 jqcprod-backend:2ff583f jqcprod-backend:1c7724d jqcprod-backend:01e0016 jqcprod-backend:48a9520 jqcprod-backend:2d01b81 jqcprod-backend:c6e24fb jqcprod-backend:02501f3 jqcprod-backend:046e523 jqcprod-backend:66127c9 jqcprod-backend:318f6f9 jqcprod-backend:f720260 jqcprod-backend:6cb86ff jqcprod-backend:1f86d32 jqcprod-backend:e80ea4a jqcprod-backend:d6bc499
sudo rm -rf /srv/jqc-prod
```

## 7. nginx + TLS for `quick.jivo.in` (DONE 2026-11-27, kept as the runbook)

The site file is `nginx/quick.jivo.in.conf` in this folder (generated from the staging file: every
name `jqcprod_`, upstream `127.0.0.1:18002`, MinIO `127.0.0.1:19002`, files under `/srv/jqc-prod/`).
A staged copy waits on the server at `/srv/jqc-prod/compose/nginx/quick.jivo.in.conf`; it is **not**
in `/etc/nginx` and nginx has not been reloaded for it.

Before and after: record the HTTP status of staging (`https://jqc.jivo.in/health/ready`) and of every
other `server_name` in `sudo nginx -T`, and the md5 of `sudo nginx -T`. Any change in another site:
remove our symlink, `nginx -t`, reload, stop.

```bash
# 0. DNS must answer with the server's IP, or certbot fails (and nothing else may be changed)
dig +short quick.jivo.in            # must print 138.252.101.117
cd /srv/jqc-prod/compose/nginx
# 1. media cache directory (owner = the `user` in the host's nginx.conf)
NGINX_USER=$(sudo nginx -T 2>/dev/null | awk '$1=="user"{gsub(";","",$2); print $2; exit}')
sudo install -d -m 755 /srv/jqc-prod/cache
sudo install -d -m 700 -o "${NGINX_USER:-www-data}" -g "${NGINX_USER:-www-data}" /srv/jqc-prod/cache/nginx-media
sudo install -d -m 755 /srv/jqc-prod/acme
# 2. HTTP-only bootstrap: our file without the HTTPS server block
sed '/^# BEGIN JQCPROD HTTPS/,/^# END JQCPROD HTTPS/d' quick.jivo.in.conf | sudo tee /etc/nginx/sites-available/quick.jivo.in.conf >/dev/null
sudo ln -s /etc/nginx/sites-available/quick.jivo.in.conf /etc/nginx/sites-enabled/quick.jivo.in.conf
sudo nginx -t && sudo systemctl reload nginx      # on failure: sudo rm the symlink, stop
# 3. certificate for quick.jivo.in ONLY (webroot; other sites' certificates untouched)
sudo certbot certonly --webroot -w /srv/jqc-prod/acme -d quick.jivo.in --non-interactive --agree-tos \
  --deploy-hook 'systemctl reload nginx'
# 4. full file (HTTPS + HSTS)
sudo install -m 644 quick.jivo.in.conf /etc/nginx/sites-available/quick.jivo.in.conf
sudo nginx -t && sudo systemctl reload nginx
# 5. check
curl -sS -o /dev/null -w '%{http_code}\n' https://quick.jivo.in/health/ready    # 200
sudo certbot renew --dry-run --cert-name quick.jivo.in
```

**Undo (only production's file):**
```bash
sudo rm /etc/nginx/sites-enabled/quick.jivo.in.conf && sudo nginx -t && sudo systemctl reload nginx
# later, if not needed: sudo certbot delete --cert-name quick.jivo.in; sudo rm /etc/nginx/sites-available/quick.jivo.in.conf
```

### §7 result (2026-11-27, owner approved)

- DNS: `quick.jivo.in` → `138.252.101.117` (checked against 8.8.8.8 and the server's resolver).
- Steps 1-4 run as written. `nginx -t` passed both times (only the host's existing warnings from
  other sites' files); `systemctl reload nginx` only, never restart. The HTTP-only copy is kept at
  `/srv/jqc-prod/compose/nginx/quick.jivo.in.http-only.conf`.
- Installed: `/etc/nginx/sites-available/quick.jivo.in.conf` + `sites-enabled` symlink;
  `/srv/jqc-prod/cache/nginx-media` (www-data, 700); certificate `/etc/letsencrypt/live/quick.jivo.in/`
  (expires 2027-02-25, renewal file `renewal/quick.jivo.in.conf`, deploy hook = reload,
  `certbot renew --dry-run --cert-name quick.jivo.in` succeeded). No other certificate touched.
- Before/after: all other `server_name`s gave identical status codes after the HTTP reload and after the
  HTTPS reload; staging `https://jqc.jivo.in/health/ready` 200 throughout.
- Checks from outside: `https://quick.jivo.in/health/ready` 200 `{"database":"ok","redis":"ok"}`;
  `/admin/` → 302 to the login page (form loads); HSTS header present; `http://` → 301 to `https://`;
  `/static/` 200; a product image under `/media/` 200 (`image/webp`).

