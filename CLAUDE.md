# CLAUDE.md — Alomda potato cold-store app (v1.1.9)

Guide for Claude Code working in this repository. Read this first, then `REWRITE_PLAN.md` for the planned rewrite.

## What the app is

A small internal web app for a potato cold store ("ثلاجة الحاج محمد حميدة"). Farmers/owners (**sellers**, البائع) store potatoes in numbered **chambers** (العنبر). Later the stock is sold to **buyers** (المشتري). The app records goods in (**entries**, دخول), goods out/sales (**exits**, خروج), shows stock and sales reports, and manages users.

- The whole UI is **Arabic, right-to-left**. Numbers are shown in **Arabic-Indic digits** (٠١٢٣…).
- Typical use: one PC (Windows) in the store office, a few users, low data volume (hundreds to low thousands of rows per season).

## Current stack

- Python, Flask 3, Flask-Login, Flask-WTF/WTForms (CSRF), Flask-SQLAlchemy, Flask-Migrate (Alembic).
- SQLite at `legacy/instance/potato_storage.db` (git-ignored, never committed).
- Server-rendered Jinja templates + Bootstrap 5.3 RTL, Bootstrap Icons and the Cairo font, all loaded from CDNs (no offline styling).
- `legacy/run_app.bat`: creates `legacy/venv`, installs `requirements.txt`, runs `python app.py`, opens http://localhost:5000.

## Files

The legacy app lives in `legacy/` (moved there in phase 0). It stays runnable and is the reference for the parity tests; don't change its behaviour.

| Path | What it holds |
|---|---|
| `legacy/app.py` | Everything: config, all routes, report calculations, the `arabic_numerals` Jinja filter, the first-run admin seed |
| `legacy/models.py` | SQLAlchemy models |
| `legacy/forms.py` | WTForms forms with Arabic labels and error messages |
| `legacy/templates/` | `base.html` (navbar), `index.html`, `login.html`, `entries.html`, `exits.html`, `reports.html`, `admin.html`, `users.html` |
| `legacy/templates/reports/` | `seller_report`, `buyer_report`, `date_report`, `chamber_report`, `potato_type_report`, plus `base_report.html` and `print_styles.html` for printing |
| `legacy/static/css/` | `style.css`, `print.css` |
| `legacy/migrations/` | One Alembic revision (`users` table). **It was never applied:** `alembic_version` is empty and the tables were made by `db.create_all()` |
| `parity/` | Parity harness: `schema.sql` (exact legacy schema), `fixtures/*.sql` (anonymised real data, edge cases, empty), `capture_legacy.py` (runs the legacy app on each fixture), `golden/*.json` (what legacy computes), `test_legacy_golden.py` |
| `backend/` | The rewrite's FastAPI backend: `app/` (config, db, routers), `alembic/` (revisions), `tests/` (API tests on fixture DBs) |
| `backups/` | Local DB backups (git-ignored) |

## Data model (SQLite table names)

- **users**: id, full_name, username (unique), password_hash (Werkzeug), role (`admin` or `viewer`), created_at, last_login
- **potato_type**: id, name (e.g. سبونتا, كارا)
- **seller**: id, name, phone
- **buyer**: id, name, phone
- **entry**: id, seller_id → seller, potato_type_id → potato_type, weight (float, kg), sacks_count (int), truck_number, chamber_number (int, no chamber table), date, notes
- **exit**: id, buyer_id → buyer, seller_id → seller, potato_type_id → potato_type, weight (kg), price_per_unit (per kg), total_price, sacks_count, chamber_number, date, notes

The foreign keys are NOT NULL and have no cascade rules. Dates are stored as datetimes with time 00:00. Times use UTC (`datetime.utcnow`).

## Business rules (as implemented)

- `exit.total_price = weight × price_per_unit`. It is calculated on the server when an exit is created or edited.
- **Stock** is never stored. It is always computed as the sum of entry amounts minus the sum of exit amounts, for weight and sacks. Reports compute it per seller, per potato type, per chamber, or overall.
- An exit names the **seller** whose stock is being sold, as well as the buyer. So stock is effectively tracked per seller × type × chamber.
- The average price is total sales ÷ total exit weight. Reports also show the highest and lowest price per kg.
- Report filters: seller report (seller and date range), buyer report (buyer, seller, date range), date report (entries or exits and date range; the end date covers the whole day), chamber report (chamber and seller), potato-type report (type).
- Roles: `admin` can manage sellers, buyers and types (`/admin`) and users (`/users`). `viewer` is meant to only record entries and exits and view reports (see bugs: this is not enforced).
- On first run, `app.py` creates user `admin` with password `admin`.

## Known bugs and weak spots (found in a Dec 2026 review)

1. **Admin checks are broken.** `add_/edit_/delete_seller|buyer|potato_type` check `current_user.is_admin` without `()`. A method object is always truthy, so any logged-in user passes. The templates (`base.html`, `index.html`) make the same mistake, so admin links show for everyone. `/admin` and `/users` themselves check correctly.
2. Deleting a seller, buyer or type that has entries or exits raises an IntegrityError (a 500 error). There is no guard and no message.
3. Deletes are plain GET links (`/entries/delete/<id>` etc.) with no CSRF protection and no role check. Any user can delete entries and exits.
4. Default `admin/admin` credentials. `SECRET_KEY = os.urandom(24)` changes on every start, so everyone is logged out on restart and "remember me" never works. `app.run(debug=True)` is on.
5. There is no stock check on exits: you can sell more than is in stock for that seller, type or chamber.
6. `/login?next=` redirects to any URL (open redirect).
7. Edit buttons pass row values into inline `onclick` JavaScript, so a note containing quotes breaks the button (and is an XSS risk). The client-side CSV export has no UTF-8 BOM, so Arabic text shows garbled in Excel.
8. The chamber list query (`union` + `filter` in `chamber_report`) is fragile. The percentages in `reports.html` only work when total stock is greater than 0.
9. `update_route_decorators()` wraps every view in `login_required` again. It is redundant but harmless.

## Conventions to keep

- All user-facing text stays in Arabic. Keep the existing wording of labels and messages unless asked to change it.
- RTL layout. Show numbers in Arabic-Indic digits, but store and transmit plain numbers.
- Weights are in kg, prices are per kg, and money has 2 decimals.
- Keep SQLite. Keep the app light enough for a small VM (see `REWRITE_PLAN.md`).
- Never commit a `.db` file (`legacy/instance/potato_storage.db` included) or real credentials. Back up the DB before any migration.

## Decisions for the rewrite

Agreed on Dec 10, 2026. The full list is in the "Decided" section of `REWRITE_PLAN.md`. Domain terms are in `GLOSSARY.md` and the reasons in `docs/adr/`. Key points:
- Three fixed roles: **Admin** (everything), **Accountant** (sees and corrects everything, prices exits, cannot delete Entries or Exits or manage users, can delete unused Sellers, Buyers and Potato types), **Data entry clerk** (quantities and notes only, never sees money, stock or reports). See ADR 0001.
- A clerk's exit has no price and waits in the Accountant's **review queue**. If the clerk edits it again, it goes back into the queue. See ADR 0002.
- Exits are blocked when their weight exceeds stock; the Admin can override, and the override is logged.
- The rewrite must match the legacy reports' numbers (parity tests), apart from three documented fixes.
- Caddy (not nginx) runs on the VM with a domain name.

## Requirements for new code

**Responsive design** (details in `REWRITE_PLAN.md`)
- Mobile-first, RTL. Every page must work on phone (< 768 px), tablet (768–1199 px) and laptop (≥ 1200 px).
- Tables become cards on phones and scroll sideways on tablets. Use the shared responsive table component.
- Touch targets are at least 44 px. Forms are one column on phones, with a numeric keypad for numbers.
- Printing is a desktop feature. Phones get PDF/Excel download instead.
- Check every UI change at 375, 768, 1024 and 1366 px before calling it done.

**Offline laptop version** (details in `REWRITE_PLAN.md`)
- The same code must also run as a double-click Windows app (PyInstaller) with a local SQLite file and no internet. Never add a CDN, an external API call or a server-only dependency without an offline fallback.
- Keep the differences between server and offline in config (`MODE=offline`), not in separate code.
- Sync method (decided): offline only adds new entries and exits, each with a UUID and `source=offline`. One button pushes them to the server, which skips UUIDs it already has. Sellers, buyers, types and users are edited on the server only. The laptop gets its data from the latest Google Drive backup (it may be up to 2–3 hours old) and keeps the last downloaded copy locally. Loading a new backup must never delete unsent offline operations.

**Performance**
- Target: 10+ concurrent users on a 1 vCPU / 1 GB RAM VM, with API responses under 1 second (aim for under 200 ms for lists and reports at the current data size).
- One backend process, idle memory under about 150 MB. No Node on the server; the frontend is pre-built static files.
- SQLite in WAL mode, with indexes on dates and foreign keys. Aggregate in SQL, not Python loops. Paginate lists. No N+1 queries.
- Frontend: code-split routes, gzip/brotli, initial JS bundle under about 300 KB gzipped, self-hosted fonts.

**Security**
- Every write and every admin action is checked on the server, with the role check in one shared dependency. Hiding a button in the UI is not enough.
- No state-changing GET requests. Use httpOnly, Secure, SameSite cookies, with CSRF protection.
- Hash passwords (Argon2 or Werkzeug). No default credentials: the first admin is created with a CLI command. Rate-limit login.
- The secret key comes from an env var. Debug is off in production. HTTPS goes through Caddy.
- Validate all input (Pydantic/zod): weights and prices must be greater than 0, and dates must be valid. Use parameterized SQL only. Never render user text as HTML.
- Refuse deleting records that other records depend on. Log who changed what.
- Backups: a safe SQLite snapshot (backup API, never a raw file copy) every 2–3 hours, compressed, encrypted (rclone crypt) and uploaded to Google Drive, with retention. Drive credentials and the encryption password never go into git. See `REWRITE_PLAN.md`.

## Running the current app

```bash
cd legacy
python -m venv venv && source venv/bin/activate   # Windows: legacy\run_app.bat
pip install -r requirements.txt
python app.py                                      # http://localhost:5000
```

## Backend (rewrite, phase 1)

FastAPI app in `backend/` (factory `app.main:create_app`). Settings come from `TALAGA_*` env vars or `backend/.env` (see `backend/.env.example`); `TALAGA_SECRET_KEY` is always required. Alembic revisions are in `backend/alembic/versions/`; `0001_legacy_baseline` matches `parity/schema.sql`, so the real DB is stamped at it, not upgraded through it. Write code that runs on Python 3.12 (the VM) as well as 3.15 (this PC).

```bash
cd backend
python -m venv venv && venv/Scripts/python -m pip install -r requirements-dev.txt -c constraints.txt
venv/Scripts/python -m pytest                     # API tests on DBs built from parity/fixtures
venv/Scripts/python -m mypy app --ignore-missing-imports
TALAGA_SECRET_KEY=dev TALAGA_COOKIE_SECURE=false venv/Scripts/python -m uvicorn app.main:create_app --factory --reload   # http://localhost:8000/docs
TALAGA_DATABASE_URL=sqlite:///../legacy/instance/potato_storage.db venv/Scripts/python -m app.cli migrate   # upgrade the real DB
```

`python -m app.cli migrate` upgrades a legacy or older database to the latest revision (`0004_potato_type_unique_names`): it writes a snapshot with the SQLite backup API first (to `backups/` next to the DB, or `TALAGA_BACKUP_DIR`), stamps the baseline if `alembic_version` is empty, then upgrades. Already at head: it does nothing and makes no backup. It ends by telling the operator to run `create-admin` when no Admin with an Argon2 password exists (always the case on a migrated legacy copy). Nothing from legacy goes into production: production starts empty and the legacy DB is only an acceptance-test dataset. On a migrated test copy, revision 2 also turns `viewer` into `clerk`, makes dates date-only, and sets `created_by` to the user `admin` (NULL if there is none). It REFUSES, before any backup or revision and without touching the file, when two Potato types have names that normalize alike (edge_cases has types 1 and 3, both سبونتا): it prints the groups (id: original name) and the operator fixes them by hand; nothing is merged or renamed. Tests that need such a copy use `rename_duplicate_types` / `restore_duplicate_types` in `tests/conftest.py` around the migration. New commands go in `COMMANDS` in `app/cli.py`.

Name rules (#26, `app/names.py`): `normalize_name` (أإآ->ا, ة->ه, ى->ي, no tatweel or harakat, spaces collapsed) is only for comparing. Potato types: unique `name_normalized` column with a unique index (revision 0004); add or rename of a repeat gives 409 `duplicate_name`; the original name is shown unchanged. Sellers and Buyers: repeats are saved; POST/PUT answer with `duplicate_name` (bool) and `same_name_ids` (list), and `GET /api/sellers|buyers/name-check?name=&exclude_id=` returns `{duplicate, matches[{id,name,phone}]}` so the screen can ask before saving.

Sign-in (`/api/auth/*`): signed httpOnly cookie `session` (12 h, or 30 days with remember me) that carries only a Session id: each signed-in device has a `user_session` row (ADR 0003), and the current-user check refuses a missing, ended or expired one (or a deactivated user). Logout ends only that device's Session; a self-service password change ends the user's other Sessions; an Admin reset ends all of them; sign-in deletes the user's ended/expired Sessions and everyone's expired for over a day; `last_seen_at` is written at most every 5 minutes (GETs use a short write session). Audit actions `change_password`, `change_password_failed`, `logout`. Deactivated users: Admin-only `POST /api/users/{id}/deactivate|reactivate` (audit `deactivate`, `reactivate`; deactivating ends all that user's Sessions; 409 for yourself or the last active Admin; the flag `deactivated` is in the users list); sign-in with the right password by a deactivated user gives 403 `user_deactivated`, a wrong password the usual 401; their awaiting exits stay in the Review queue. Double-submit CSRF (`GET /api/auth/csrf`, then send the `csrf_token` cookie back in `X-CSRF-Token` on every non-GET, login included), login rate limit 5 failures / 15 min per username + IP. Shared pieces are in `app/common.py` (`Page`, `get_or_404`, the Weight/Sacks/Chamber/Price validators, `check_references`, `used_by`); role constants, `RULES` and `is_admin` are only in `app/permissions.py`; review statuses are `models.ReviewStatus`. Exits: `GET /api/review-queue` and `/api/review-queue/count` (Admin/Accountant), `POST /api/exits/{id}/price|confirm`; review audit actions are `price`, `confirm`, `returned_after_edit` (clerk edit puts a reviewed exit back) and `reviewed_by_edit` (staff PUT takes it out); `changes` compares with the state at the last review. Money is stored as sent and rounded half-up only on output. New routers use `app.auth.deps.protected_router()` (depends on `active_user`, which also enforces `must_change_password`; a test fails for any open route not on its allowlist). Create the first Admin (no default login): `venv/Scripts/python -m app.cli create-admin --username NAME --full-name "NAME"` (asks for the password twice; `--force` adds another Admin, e.g. on a migrated copy that still holds legacy users). Sign-in accepts only Argon2 hashes: Werkzeug and scrypt hashes never match (so legacy users cannot sign in) and there is no rehash on login. Deploy rule: uvicorn on `127.0.0.1` with `--forwarded-allow-ips 127.0.0.1`; Caddy keeps its default `X-Forwarded-For` handling.

## Frontend (rewrite, phase 3)

`frontend/`: Vite + React + TypeScript strict + Mantine (RTL). The backend serves `frontend/dist` itself (`TALAGA_FRONTEND_DIST`; unknown `/api/*` stays a JSON 404). `npm install`, `npm run check` (types, eslint with the RTL rules, stylelint, vitest, build, bundle size), `npm run gen:api` after any backend schema change (a test fails when `src/api/schema.d.ts` is stale), `npm run e2e` (Playwright on the real backend; `E2E_CHANNEL=chrome` to use an installed browser). Test seam: `renderAppAs(role, url)` in `src/test/render.tsx`.

## Reports (rewrite, phase 2, spec #27)

Read-only GETs for Admin and Accountant only (permission resource `report`, action `view`; Clerk 403). Rules: exit weight, sacks and remaining include exits awaiting review; sales and prices use priced exits only (average = priced sales / priced weight, prices null when nothing is priced); money and percentages are `Decimal` half-up to 2 places, weights raw; per-type rows are grouped by type id as `{potato_type: {id, name}, ...}`; remaining comes from `app/stock.py` (`stock_for_filters`, `stock_by_potato_type`). Rows behind a report come from `/api/entries` and `/api/exits` with the same filter names.

One slot per report. **Add a report by adding files only; do not edit a shared file** (the router, the harness and the filter-contract test discover or take one row):

| Report | Backend file (`backend/app/reports/`) | Parity file (`backend/tests/parity_endpoints/`) | Adjustment tests | Status |
|---|---|---|---|---|
| overall `/api/reports/overall` | `overall.py` | `overall.py` | `tests/test_parity_overall.py`, `tests/test_reports_overall.py` | done (#29) |
| seller `/api/reports/seller` (`seller_id`, `date_from`, `date_to`; body `entry_stats`, `exit_stats`, `remaining`, `awaiting_*`, `potato_types[]` with entry/exit weight, sacks, operations and remaining; remaining = Stock up to `date_to` (difference 2); a type with Stock but no operation in range keeps a row; adjustments `difference_2_remaining_in_range`, `difference_3_group_by_name`) | `seller.py` | `seller.py` | `tests/test_parity_seller.py`, `tests/test_reports_seller.py` | done (#30) |
| buyer `/api/reports/buyer` | `buyer.py` | `buyer.py` | `tests/test_parity_buyer.py`, `tests/test_reports_buyer.py` | done (#31): filters `buyer_id`, `seller_id`, dates; adjustments `difference_3_group_by_name`, `difference_4_null_prices` |
| date `/api/reports/date` | `date.py` | `date.py` | `tests/test_parity_date.py`, `tests/test_reports_date.py` | done (#32; `operation` missing = entries, empty or unknown = 422; named adjustment `difference_4_null_prices`) |
| chamber `/api/reports/chamber` (+ `/api/reports/chambers` list) | `chamber.py` | `chamber.py` | `tests/test_parity_chamber.py`, `tests/test_reports_chamber.py` | done (#33) |
| potato type `/api/reports/potato-type` (`potato_type_id`) | `potato_type.py` | `potato_type.py` (name -> ids via `Endpoint.fetch`, sums-only combine) | `tests/test_parity_potato_type.py`, `tests/test_reports_potato_type.py` | done (#34) |

- **Backend file:** `from app.reports.router import router` and add `@router.get("/<name>")`. The router already requires `view report` and is protected; `load_reports()` imports every file in the folder (called in `create_app`). Take params as FastAPI query params with the list names (`seller_id`, `buyer_id`, `potato_type_id`, `chamber_number`, `date_from`, `date_to`), build a `ReportFilter`, and use `entry_figures` / `exit_figures` / `where_for` / `percent` / `TypeRef` from `app/reports/common.py`. Explicit Pydantic output model; no row lists; aggregate in SQL. Behaviour tests: `tests/test_reports_<name>.py`, seeding with `tests/reports_helpers.py`.
- **Parity file:** export `ENDPOINT = Endpoint(legacy_path=..., api_path=..., params=PARAMS, compare=compare, ...)`. `PARAMS` is the per-endpoint mapping dict, legacy param name -> API param name (use `translate` when values change too). Write each deliberate difference as a named function in that file that takes the API body and touches only its own fields; `compare` applies them and then checks money/percentages within 0.005, weights within 1e-9, sacks and counts exact, fields legacy omits only where legacy has them. `tests/test_parity_reports.py` then runs every golden of the endpoint and pages through every page of `/api/entries` and `/api/exits` to check the row ids. Goldens are never edited. Difference 3 combine rule: sums only (no golden filters by type on a priced report).
- **Filter contract:** add one `DateCase` to `DATE_FILTERED` and one `IdCase` per id filter to `ID_FILTERED` in `tests/test_report_filter_contract.py` (examples in its docstring). It checks date_from/date_to inclusive boundaries and unknown id -> 200 with zeros and null prices.
- Chamber report: requires `chamber_number` (422), optional `seller_id`; returns entry/exit weight and sacks plus `awaiting_count`/`awaiting_weight` (no prices, no adjustments). `/chambers` is a sorted distinct int list. `Endpoint.skip_reason` skips goldens the API cannot take (legacy chamber goldens with no chamber).
- Named adjustments in the overall report: `difference_1_types_without_entries`, `difference_3_group_by_name`, `difference_4_null_prices`, `percentage_null`.

## Parity tests (legacy behaviour the rewrite must match)

```bash
legacy/venv/Scripts/python -m pip install -r parity/requirements.txt
legacy/venv/Scripts/python -m pytest parity          # goldens reproduce, pages render, quirks pinned
legacy/venv/Scripts/python parity/capture_legacy.py  # regenerate goldens after changing a fixture; review the diff
```

## Design system

- `design-system/alomda/MASTER.md` is the source of truth for colors, type, spacing and states.
- Overrides: Cairo font (local, no CDN), RTL logical properties, Tabler icons via Mantine.
- Every UI slice must pass the ui-ux-pro-max pre-delivery checklist at 375/768/1024/1366 px.
- Building UI: use the tdd skill one vertical slice at a time, following MASTER.md.

## Agent skills

### Issue tracker

Issues and specs live in GitHub Issues on `MohamedGamal10/talaga_haj_mohamed`, managed with the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
