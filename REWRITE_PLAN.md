# Rewrite plan: React (Vite) + SQLite, for a small VM

Status: **agreed (Dec 10, 2026)** for everything in "Decided" below. Sections further down that conflict with "Decided" are superseded by it. Items marked *(guess)* are assumptions to confirm. See `CLAUDE.md` for how the current app works, `GLOSSARY.md` for the terms, and `docs/adr/` for why.

## Decided (Dec 10, 2026)

**Stack and scope**
- FastAPI + SQLAlchemy 2 + Alembic + Pydantic on the backend. React + Vite + TypeScript + Mantine + TanStack Query + react-hook-form/zod on the frontend. One uvicorn process serves both.
- **Caddy** in front on the VM for automatic HTTPS. No nginx. Staff reach the app over the internet through a **domain name**. The offline laptop runs uvicorn alone on `127.0.0.1`.
- First milestone = **phases 0–4** (the old app's features plus the fixes, the responsive layout and printing). Then phases 5 and 5b, then phase 6 features one at a time.
- Phase 0 (done Dec 10, 2026): legacy app moved to `legacy/`, DB backed up to `backups/`, parity harness in `parity/` with goldens for three fixtures. The DB was never committed (it was already git-ignored).

**Roles (three, fixed: ADR 0001)**

| | Admin (مدير النظام) | Accountant (محاسب) | Data entry clerk (مدخل بيانات) |
|---|---|---|---|
| Add entries and exits | ✅ | ✅ with price | ✅ quantities and notes only |
| See prices, totals, stock, reports, dashboard figures | ✅ | ✅ | ❌ never |
| Edit entries and exits | any | any | own only (an edited exit goes back to the review queue) |
| Delete entries and exits | any | ❌ | own exit only before its first price; own entries |
| Sellers, buyers, types | ✅ | ✅ | add new ones only, from the entry/exit form |
| Users, audit log | ✅ | ❌ | ❌ |

- The clerk sees all entries and exits, quantities only. The server strips money and stock fields from the clerk's responses. Stock errors give the clerk no figures.
- Nothing is migrated from legacy: production starts with an empty database, and the first Admin is created with the CLI (`create-admin`). The legacy DB is only an acceptance-test dataset (a migrated copy; its users cannot sign in).

**Review queue (ADR 0002)**
- A clerk's exit has no price and waits in the Accountant's review queue (عمليات تحتاج مراجعة). The buyer is required. Entries are never reviewed.
- An exit leaves the queue when it's priced or confirmed. If the clerk edits it after that, it comes back marked as edited: the price per kg is kept, the total is recalculated, and the old and new values are shown.
- Exits recorded by the Accountant or Admin skip the queue. There's no send-back to the clerk; the Accountant fixes mistakes directly.
- In-app only: a bell with a count, a list page and a home-screen card, refreshed about every 30 s. Offline exits join the queue after sync.
- An exit awaiting review reduces stock but is left out of sales and the average, highest and lowest price. Reports show how many are waiting. No buyer invoice is printed for one.

**Rules**
- Stock check on exits per seller × type × chamber. The server **blocks** an exit by weight and only **warns** on sacks. The Admin can override after confirming, and the override is logged. Offline exits are flagged after sync instead.
- Dates are date-only, in Cairo time. Money is Decimal with 2 places in the API. The chamber stays a plain number (a chambers table is a phase 6 feature).
- An audit log of every add, edit and delete (who, when, old and new values), visible to the Admin only. Every entry and exit records who created it.
- Sign-in accepts only Argon2 hashes. Werkzeug and scrypt hashes never match, so no legacy password works anywhere, not even on a migrated test copy.
- Deploy rule (phase 5): uvicorn listens on `127.0.0.1` with `--forwarded-allow-ips 127.0.0.1`, and Caddy keeps its default `X-Forwarded-For` handling, so nobody can fake an IP address to get round the login limits.
- Users limited to certain sellers or chambers: not now, but the permission check stays in one place so it can be added.

**Deliberate differences from the legacy reports** (recorded in the parity tests)
1. The overall report counts every exit, including exits whose potato type has no entries (they show as a negative type row). Adjustment: `difference_1_types_without_entries`.
2. The seller report shows entries and sales inside the date range, but remaining is Stock up to the end date, in the headline and per type.
3. Every report groups and filters by Potato type id, not by name; per-type rows carry `{id, name}`. Two types named alike (سبونتا) are two rows. Adjustment: `difference_3_group_by_name` (sums only).
4. A price figure with no priced exit behind it is null, not 0 (average, highest, lowest). Adjustment: `difference_4_null_prices`.
5. Price figures use priced exits only: an exit awaiting review counts in weights, sacks and Stock but not in sales or prices; average = priced sales / priced weight. Same as legacy on the fixtures (legacy has no such exits), different on real data that has them.
Also not differences, only refused input: `operation` other than entries/exits gets 422, and the chamber report requires a chamber. The overall report sends `remaining_sacks` always and `percentage` null where legacy leaves them out (total remaining <= 0): adjustment `percentage_null`.

**Deliberate differences from the legacy write rules** (named tests in `backend/tests/test_write_parity.py`)
1. A negative weight is rejected (legacy stored it).
2. A negative price is rejected (legacy stored it).
3. An exit larger than stock is blocked with 409; only the Admin can override, and it is logged (legacy sold anything).
4. A chamber number of 0 or below is rejected (legacy accepted negative chambers). Test: `test_deliberate_difference_negative_chamber_is_rejected`.
Weight 0 and 0 sacks were rejected by both and still are. Money is not a difference: the price is stored as sent and the total as the raw product (2589.9741 for 333.33 x 7.77), like legacy; only the API output is rounded half-up to 2 places (2589.97).

**Deliberate rules of the rewrite** (not legacy differences)
- A user who has recorded activity (entries, exits or any audit line, a sign-in included) cannot be deleted: `audit_log.user_id` is RESTRICT, so the API answers 409 "لا يمكن حذف المستخدم لأن لديه نشاطاً مسجلاً في النظام" instead of a 500. Test: `test_user_with_audit_lines_is_409_not_500`.

**Tests**
1. **Parity:** run the legacy Flask app (test client) and the new API on the same test databases: the real data with names removed, plus edge cases (a type with no entries, overselling, empty ranges, end-of-day dates, duplicate type names). Compare every report's numbers, allowing only the three differences above.
2. **Business-rule unit tests:** total = weight × price, rounding, stock per seller × type × chamber, date filters, the review-queue lifecycle.
3. **API tests:** every role × action, the fields hidden from the clerk, CSRF, delete guards, input validation, the `next` redirect, the stock block and the admin override.
4. **Migration test:** row counts and stock per seller and type are the same before and after.
5. **Playwright** smoke and screenshot tests at 375, 768, 1024 and 1366 px.

## Goals

1. Replace the Jinja pages with a **React + Vite** single-page app (Arabic, RTL).
2. Keep **SQLite** and keep the existing data.
3. Run comfortably on a **small VM** (target: 1 vCPU, 512 MB–1 GB RAM).
4. Fix the known bugs (see `CLAUDE.md`) and make room for new features.

## Target architecture (recommended)

```
browser ── HTTPS ── Caddy (TLS, gzip) ── uvicorn (1 worker)
                                            ├── /api/*  FastAPI JSON API
                                            └── /*      built React files (static)
                                                 │
                                              SQLite (WAL mode) + daily backup
```

**One backend process serves both the API and the built frontend.** Node is only needed at build time, not on the VM. Expected memory use is about 60–120 MB *(guess)*.

### Backend: Python + FastAPI (recommended)

- Keeps the existing Python models and report logic, so porting is fast and low-risk.
- **FastAPI + SQLAlchemy 2 + Alembic + Pydantic**, served by uvicorn.
- Auth: username and password (Argon2 or keep Werkzeug hashes), with the session in an **httpOnly cookie** (simpler and safer than JWT in localStorage). Role checks are done once in a dependency (`require_admin`).
- SQLite settings: `journal_mode=WAL`, `foreign_keys=ON`, a single writer.
- Reports are computed with SQL `GROUP BY` instead of Python loops.
- Alternative: keep Flask and turn it into a JSON API. That is less work at first, but FastAPI gives validation and auto docs (`/docs`) for free. Node/Express or Go are only worth it if the team prefers them; none is needed for this load.

### Frontend: Vite + React + TypeScript

- **Mantine** UI kit *(recommendation)*: built-in RTL support, tables, forms, date pickers, modals. (shadcn/ui + Tailwind also works with `dir="rtl"`.)
- **React Router** for pages, **TanStack Query** for API calls and caching, **react-hook-form + zod** for forms.
- Arabic digits through `Intl.NumberFormat('ar-EG')`, so there is no custom digit filter. The Cairo font is **self-hosted**, so the app works offline on a LAN.
- Printing: dedicated print layouts with print CSS, plus an optional PDF export later.
- Proxy `/api` to the backend in dev (`vite.config.ts`). `npm run build` writes `dist/`, which the backend serves.

### Suggested repo layout

```
backend/   app/{main.py, db.py, models.py, schemas.py, auth.py, routers/, reports/}  alembic/  tests/
frontend/  src/{pages/, components/, api/, i18n/, lib/format.ts}  vite.config.ts
deploy/    Caddyfile  alomda.service (systemd)  backup.sh
legacy/    the current Flask app, kept read-only for reference until the rewrite ships
CLAUDE.md  REWRITE_PLAN.md
```

## Responsive design (laptop, tablet, phone)

The new app must work well on all three. Design **mobile-first**, then add layout for larger screens.

**Breakpoints** (Mantine defaults, close to Bootstrap):

| Device | Width | Layout |
|---|---|---|
| Phone | < 768 px | One column. The navbar becomes a burger menu or bottom tab bar (دخول، خروج، التقارير، المزيد). Forms open full-screen. |
| Tablet | 768–1199 px | Two columns where useful. Collapsible side menu. Forms in modals or drawers. |
| Laptop/desktop | ≥ 1200 px | Fixed right-side menu (RTL), full tables, filters shown inline. |

**Rules**
- RTL everywhere: `dir="rtl"` on `<html>`, Mantine `DirectionProvider`, and logical CSS properties (`margin-inline-start`, not `margin-left`). Icons that show direction (arrows, back) are mirrored.
- **Tables:** on phones, each row turns into a card (date, seller, type, weight, sacks, and an actions menu). On tablets, tables scroll sideways with the first column fixed. Build one shared `ResponsiveTable` component and use it for every list.
- **Touch:** buttons and tappable rows at least 44 × 44 px with enough spacing. Edit and delete sit in a "⋮" menu, not as tiny icons. Destructive actions need a confirm dialog.
- **Forms on a phone:** one field per row, large inputs, `inputMode="decimal"` for weight and price (numeric keypad), a phone-friendly date picker, the submit button fixed at the bottom, and a live total (weight × price) shown while typing. Searchable dropdowns for sellers and buyers.
- **Filters:** shown inline on desktop, in a bottom sheet or drawer behind a "تصفية" button on phone.
- **Reports:** summary cards first on every size (stock, sales, average price), with details below. Charts must resize. **Printing stays a desktop feature**, with dedicated A4 print CSS; on a phone, offer PDF or Excel download/share instead.
- Text is at least 16 px on phones. Numbers in Arabic-Indic digits must not wrap mid-number.
- Optional: make it a PWA (installable icon, works on a weak connection), useful for recording entries at the gate.

**Testing:** every page is checked at **375 px (phone), 768 px (tablet portrait), 1024 px (tablet landscape) and 1366 px (laptop)**, using browser dev tools plus at least one real Android phone. Add Playwright screenshot tests at these sizes for the main pages (login, entries, exits, one report).

## Offline laptop version (fallback when the server is down)

**Goal:** a Windows laptop can run the full app with a **double click**, with no internet and no install, so work continues when the VM is down.

**How it is built**
- The **same backend code and the same built frontend**, packaged with **PyInstaller** into one folder with `Alomda.exe` (a one-folder build starts faster than a one-file build). There is no separate code base.
- Double-clicking it starts the server on `127.0.0.1` on a free port, opens the default browser at that address, and shows a small tray icon or console window with "إيقاف" to stop it. A second double-click just reopens the browser.
- Data lives in a local SQLite file next to the exe (or in `%APPDATA%\Alomda`). Alembic migrations run automatically on start.
- Everything is bundled: fonts, icons, JS and CSS, so **no CDN and no internet**. A clear banner reads "نسخة غير متصلة" so nobody confuses it with the server.
- A config flag `MODE=offline` switches the settings: no HTTPS, local-only binding, and the laptop's own users.
- A script (`deploy/build_windows.bat`, or GitHub Actions on a Windows runner) builds it for every release, so the offline version always matches the server version.
- Note *(guess)*: unsigned exes can trigger Windows SmartScreen or antivirus warnings. Code signing fixes this if it becomes a problem.

**Syncing data: decided (Dec 10, 2026): option B, push new operations**

| Option | How it works | Pros | Cons |
|---|---|---|---|
| A. Manual export/import | Before an outage, download the server DB to the laptop. Afterwards, export the operations entered offline to a file and import it on the server. | Simple, transparent | Manual steps; someone can forget |
| **B. Push new operations (recommended)** | The laptop loads its copy of the data from the **latest Google Drive backup** (see below). Offline, it records only **new entries and exits**, each with a unique ID (UUID) and the tag "offline". When the server is back, one button ("إرسال العمليات للسيرفر") uploads them, and the server skips any it already has. Sellers, buyers, types and users are edited only on the server. | Almost no conflicts, because offline only adds records; safe to retry | Needs UUID columns and a sync screen; master data cannot be edited offline |
| C. Full two-way sync | Both sides edit everything and merge automatically, with conflict rules (for example, the last edit wins). | Most flexible | Complex and risky with money and stock; overkill for this app |
| D. Read-only offline copy | The laptop only shows the last copied data (stock, reports). No new records. | Simplest and safest | Cannot record operations during an outage |

**Chosen: B.** Outages should be rare, and the work done during one is mostly new entries and exits. Adding records almost never conflicts, so a one-way push is safe. After syncing, the server runs the stock check again, and any exit that now exceeds stock is flagged for review instead of being rejected silently.

Schema impact: add `uuid` (unique), `source` (`server` or `offline`) and `synced_at` to `entry` and `exit`.

## Google Drive backups and how the laptop uses them

**On the server, every 2–3 hours** (a systemd timer or cron job, e.g. `0 */2 * * *`):
1. Take a **safe snapshot** while the app is running, with SQLite's backup API (`sqlite3 db ".backup snap.db"` or Python `conn.backup()`). Never copy the live file directly, because a copy taken mid-write can be corrupt.
2. Check it with `PRAGMA integrity_check`, then **compress** it (gzip or zstd; the file is small, so this takes seconds).
3. **Encrypt** it *(recommended, since the data includes names, phones and money)*. The simplest way is an rclone `crypt` remote, so files are encrypted before they leave the VM. The password is kept outside the repo and written down safely, because without it the backups cannot be restored.
4. **Upload** to a dedicated Drive folder (e.g. `Alomda-Backups/`) as `alomda-YYYY-MM-DD_HHMM.db.gz`, and also overwrite `alomda-latest.db.gz` so the laptop always knows which file to fetch.
5. **Retention:** keep every backup for 3 days, then one per day for 30 days, then one per month for a year. rclone can delete the older ones.
6. If a backup fails, log it and show a warning on the admin dashboard ("آخر نسخة احتياطية: منذ …"). Optionally send an email or Telegram alert.

**Upload method:**
- **rclone** with Google OAuth for Mohamed's Google account (recommended, simple, supports crypt and retention).
- Or a Google **service account**. Note *(to verify)*: service accounts have no Drive storage of their own, so on a personal Gmail account they usually cannot own uploaded files. They work with a Shared Drive on Google Workspace.
- Give the VM access to the backup folder only, if possible. Never commit Drive credentials to git.

**On the offline laptop:**
- A button **"تحميل آخر نسخة من Google Drive"** downloads `alomda-latest.db.gz`, decrypts it, checks it, and replaces the laptop's *base copy* of the data. This needs internet at that moment. The laptop also has read-only Drive access (a separate rclone config, or read-only scope), never write access.
- The last downloaded copy is **always kept locally**, so the laptop still works if the internet is down too. The screen always shows the backup's date and time, e.g. "البيانات حتى: ١٠/١٢ ١٢:٠٠".
- **Data can be up to 2–3 hours old.** Operations entered on the server after the last backup are not on the laptop, so the laptop's stock figures may be slightly off. This is accepted; the server re-checks stock after the push.
- **Offline operations are never lost on refresh.** They are stored separately from the base copy (in their own table or file). Loading a newer backup replaces only the base copy. Unsent offline operations are kept and shown with the status "لم تُرسل بعد".
- **Pushing back:** when the server is up, the button "إرسال العمليات للسيرفر" sends the offline operations. Each one carries its **UUID**, so the server inserts it only once, even if the push is repeated or interrupted. Records that came from the backup already exist on the server and are never pushed. Each operation is marked as sent only after the server confirms it.
- The push refers to sellers, buyers and types by their IDs from the backup. Since these are edited only on the server and never deleted while in use, the IDs stay valid.

**Restore:** the same backup files are used to restore the server itself (stop the app, download, decompress, decrypt, replace the DB file, start the app). Test a restore once a month.

## Data migration from `potato_storage.db`

The current schema is small and clean, so **keep the same tables and columns** and evolve them with Alembic:

1. Copy the DB and back it up. Never work on the only copy.
2. Delete the old, never-applied migration. Create a **baseline** revision that matches the current tables, then run `alembic stamp` on the copied DB.
3. Apply new revisions: indexes on dates and foreign keys, `ON DELETE RESTRICT`, `created_by`/`updated_at` columns, plus any new tables from the features below.
4. Verify that the counts and stock totals per seller and type match before and after. Today there are 8 entries and 8 exits; stock is 3,600 kg سبونتا and 900 kg كارا.
5. Legacy password hashes (Werkzeug) are not accepted at sign-in. A migrated copy is for acceptance tests only; create an Admin on it with `create-admin --force`.

## Phased plan

| Phase | Work | Done when |
|---|---|---|
| 0 | Put the code in **git** (a private GitHub repo), add `CLAUDE.md`, move the current app to `legacy/` | Repo exists, DB is git-ignored |
| 1 | Backend: models, auth, CRUD for sellers, buyers, types, entries, exits and users, with correct role checks and delete guards | API tests pass; `/docs` works |
| 2 | Port the reports (overall, seller, buyer, date, chamber, type) as API endpoints, with tests comparing results to the old app on the same DB | Numbers match the legacy app |
| 3 | Frontend: login, responsive RTL layout, entries, exits, admin, users | Same features as the old app; works at phone, tablet and laptop sizes |
| 4 | Frontend reports and print layouts, Excel/CSV export (UTF-8 with BOM) | Prints correctly in Arabic |
| 5 | Deploy to the VM: systemd service, Caddy, backups, start with an empty DB and create the first Admin | Running on the VM; old app retired |
| 5b | Google Drive backups; offline Windows build (PyInstaller) that loads the latest backup and pushes new operations | Double-click works on a clean Windows laptop with no internet |
| 6+ | New features (below), one at a time | — |

## Fixes that go in automatically (from the review)

Role checks done on the server; no GET deletes; refuse deleting a seller, buyer or type that is in use; no default `admin/admin` (create the first admin through a CLI command); a fixed secret from an env var; debug off; a safe `next` redirect; a stock check on exits.

## Suggested new features (suggestions only — pick what you need)

- **Stock check on sale:** block or warn when an exit exceeds the stock for that seller, type and chamber.
- **Dashboard:** current stock per chamber and type, sales this week and month, recent operations.
- **Chambers table:** name, capacity in sacks or tons, and fill level.
- **Storage fees** *(guess: common in cold stores)*: a rent per sack per month for each seller, and a printable statement.
- **Accounts and payments:** what each buyer owes and has paid, and payouts to sellers, with a balance per person.
- **Printable receipts** for each entry (receipt to the seller) and exit (invoice to the buyer).
- **Search, filters and pagination** on all tables, plus Excel export.
- **Audit log:** who created, edited or deleted what and when; soft delete with restore.
- **Seasons:** close a season and carry the remaining stock forward.
- A restore button for admins, using the Drive backups.
- **Mobile-friendly / PWA,** so staff can record entries from a phone at the gate.
- More roles if needed, for example a data-entry role that cannot delete.

## Small-VM deployment notes

- Ubuntu LTS, Python 3.12, one uvicorn worker under systemd, Caddy in front for automatic HTTPS (or plain HTTP on a LAN).
- Build the frontend on your PC or in CI and copy `dist/` to the VM. Node is not needed on the VM.
- Backups: every 2–3 hours to Google Drive with rclone (see "Google Drive backups"), plus a few local copies on the VM.
- Docker is optional. It adds about 100 MB of overhead but makes setup repeatable.
