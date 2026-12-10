"""Record what the legacy Flask app computes, so the rewrite can be checked against it.

For each fixture in parity/fixtures/*.sql this script:
  1. builds a fresh SQLite file from parity/schema.sql + the fixture,
  2. imports legacy/app.py pointed at that file (no change to the legacy code),
  3. calls every report URL across a matrix of filters, capturing the variables each
     view passes to render_template (totals, averages, remaining stock, per-type summaries,
     and which records are listed, in order),
  4. on the edge_cases fixture, also runs a few writes (add/edit entry and exit, plus
     inputs the legacy forms accept or reject) and records the resulting rows,
  5. writes parity/golden/<fixture>.json.

Run it with the legacy venv (it needs Flask):
    legacy\\venv\\Scripts\\python parity\\capture_legacy.py            # rewrite all goldens
    legacy\\venv\\Scripts\\python parity\\capture_legacy.py --out DIR  # write elsewhere (used by the test)

Each fixture runs in its own subprocess, because legacy/app.py binds its database at import time.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

PARITY = Path(__file__).resolve().parent
ROOT = PARITY.parent
LEGACY = ROOT / "legacy"
FIXTURES = PARITY / "fixtures"
GOLDEN = PARITY / "golden"

# Date ranges tried on every date-filtered report. They cover both fixtures' data,
# the start/end-of-day boundaries, open-ended ranges and a range with no data.
DATE_RANGES = [
    {},
    {"start_date": "2026-01-01"},
    {"end_date": "2026-01-31"},
    {"start_date": "2026-01-01", "end_date": "2026-01-31"},
    {"start_date": "2026-01-31", "end_date": "2026-01-31"},
    {"start_date": "2025-05-13", "end_date": "2025-05-16"},
    {"start_date": "2025-05-16"},
    {"end_date": "2025-05-13"},
    {"start_date": "2030-01-01", "end_date": "2030-12-31"},
]


def build_db(fixture: Path, folder: Path) -> Path:
    """Create potato_storage.db in `folder` from the schema plus one fixture."""
    folder.mkdir(parents=True, exist_ok=True)
    db = folder / "potato_storage.db"
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    con.executescript((PARITY / "schema.sql").read_text(encoding="utf-8"))
    con.executescript(fixture.read_text(encoding="utf-8"))
    con.commit()
    con.close()
    return db


# --------------------------------------------------------------------------- worker


def _ids(db: Path, sql: str) -> list:
    con = sqlite3.connect(db)
    try:
        return [r[0] for r in con.execute(sql)]
    finally:
        con.close()


def report_matrix(db: Path) -> list[tuple[str, dict]]:
    sellers = _ids(db, "SELECT id FROM seller ORDER BY id")
    buyers = _ids(db, "SELECT id FROM buyer ORDER BY id")
    chambers = _ids(db, "SELECT chamber_number FROM entry UNION SELECT chamber_number FROM exit ORDER BY 1")
    type_names = _ids(db, "SELECT DISTINCT name FROM potato_type ORDER BY name")

    m: list[tuple[str, dict]] = [("/reports", {})]
    for r in DATE_RANGES:
        m.append(("/reports/seller", dict(r)))
        for s in sellers:
            m.append(("/reports/seller", {"seller_id": s, **r}))
    for r in DATE_RANGES:
        m.append(("/reports/buyer", dict(r)))
    for b in [None, *buyers]:
        for s in [None, *sellers]:
            p = {}
            if b is not None:
                p["buyer_id"] = b
            if s is not None:
                p["seller_id"] = s
            if p:
                m.append(("/reports/buyer", p))
    for b in buyers:
        m.append(("/reports/buyer", {"buyer_id": b, "start_date": "2026-01-01", "end_date": "2026-01-31"}))
    for op in ("entries", "exits"):
        for r in DATE_RANGES:
            m.append(("/reports/date", {"operation_type": op, **r}))
    m.append(("/reports/chamber", {}))
    for c in [*chambers, 99]:
        m.append(("/reports/chamber", {"chamber": c}))
        for s in sellers:
            m.append(("/reports/chamber", {"chamber": c, "seller_id": s}))
    m.append(("/reports/potato_type", {}))
    for t in [*type_names, "غير موجود"]:
        m.append(("/reports/potato_type", {"type": t}))
    return m


def to_jsonable(value, models):
    """Turn a template context value into JSON. Records become {"model", "id"}."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    if isinstance(value, models):
        return {"model": type(value).__name__, "id": value.id}
    if isinstance(value, dict):
        return {str(k): to_jsonable(v, models) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v, models) for v in value]
    if hasattr(value, "_mapping"):  # SQLAlchemy Row
        return [to_jsonable(v, models) for v in value]
    raise TypeError(f"cannot serialise {type(value)!r}")


def row_dict(db: Path, table: str, row_id: int) -> dict | None:
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    try:
        r = con.execute(f'SELECT * FROM "{table}" WHERE id = ?', (row_id,)).fetchone()
        return dict(r) if r else None
    finally:
        con.close()


def count(db: Path, table: str) -> int:
    con = sqlite3.connect(db)
    try:
        return con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    finally:
        con.close()


def max_id(db: Path, table: str) -> int:
    con = sqlite3.connect(db)
    try:
        return con.execute(f'SELECT COALESCE(MAX(id), 0) FROM "{table}"').fetchone()[0]
    finally:
        con.close()


def run_worker(fixture_name: str, out_dir: Path) -> None:
    work = Path(tempfile.mkdtemp(prefix=f"parity-{fixture_name}-"))
    try:
        db = build_db(FIXTURES / f"{fixture_name}.sql", work)

        import flask

        # legacy/app.py uses 'sqlite:///potato_storage.db', which Flask-SQLAlchemy resolves
        # against the instance folder. Point the instance folder at the fixture copy.
        flask.Flask.auto_find_instance_path = lambda self: str(work)
        sys.path.insert(0, str(LEGACY))
        import app as legacy  # noqa: E402  (legacy/app.py)
        from models import Buyer, Entry, Exit, PotatoType, Seller, User  # noqa: E402

        models = (Buyer, Entry, Exit, PotatoType, Seller, User)
        legacy.app.config.update(TESTING=True, LOGIN_DISABLED=True, WTF_CSRF_ENABLED=False)

        captured: dict = {}

        def capture(template_name, **context):
            captured["template"] = template_name
            captured["context"] = context
            return ""

        legacy.render_template = capture
        client = legacy.app.test_client()

        result: dict = {"fixture": fixture_name, "reports": [], "writes": [], "arabic_numerals": {}}

        for path, params in report_matrix(db):
            captured.clear()
            resp = client.get(path, query_string=params)
            if resp.status_code != 200 or "context" not in captured:
                raise RuntimeError(f"{path} {params} -> HTTP {resp.status_code}")
            with legacy.app.app_context():
                ctx = to_jsonable(captured["context"], models)
            result["reports"].append({"path": path, "params": params, "template": captured["template"], "context": ctx})

        for v in [None, 0, 5, 1234, 0.5, 1234.5, 2589.9741, -3.0, 1000000.0, "2026-01-31"]:
            result["arabic_numerals"][repr(v)] = legacy.convert_to_arabic_numerals(v)

        if fixture_name == "edge_cases":
            result["writes"] = run_writes(client, db)

        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{fixture_name}.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=1, sort_keys=False) + "\n", encoding="utf-8"
        )
    finally:
        shutil.rmtree(work, ignore_errors=True)


SMOKE_PAGES = [
    "/", "/entries", "/exits", "/reports", "/admin", "/users",
    "/reports/seller", "/reports/seller?seller_id=1&start_date=2026-01-01&end_date=2026-01-31",
    "/reports/buyer", "/reports/buyer?buyer_id=1&seller_id=1",
    "/reports/date?operation_type=entries", "/reports/date?operation_type=exits&start_date=2026-01-01",
    "/reports/chamber", "/reports/chamber?chamber=1&seller_id=1",
    "/reports/potato_type", "/reports/potato_type?type=كارا",
]


def run_smoke(fixture_name: str) -> None:
    """Log in through the real login form and render every page with the real templates."""
    work = Path(tempfile.mkdtemp(prefix=f"smoke-{fixture_name}-"))
    try:
        build_db(FIXTURES / f"{fixture_name}.sql", work)
        import flask

        flask.Flask.auto_find_instance_path = lambda self: str(work)
        sys.path.insert(0, str(LEGACY))
        import app as legacy  # noqa: E402

        legacy.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
        client = legacy.app.test_client()
        failures = []
        if client.get("/entries").status_code != 302:
            failures.append("/entries should redirect to login when logged out")
        resp = client.post("/login", data={"username": "admin", "password": "parity-admin"})
        if resp.status_code != 302:
            failures.append(f"login failed: HTTP {resp.status_code}")
        for page in SMOKE_PAGES:
            r = client.get(page)
            if r.status_code != 200:
                failures.append(f"{page} -> HTTP {r.status_code}")
            elif "lang=\"ar\"" not in r.get_data(as_text=True) and "dir=\"rtl\"" not in r.get_data(as_text=True):
                failures.append(f"{page} did not render the Arabic RTL layout")
        if failures:
            raise SystemExit("smoke failures:\n" + "\n".join(failures))
        print(f"smoke ok: {fixture_name}, {len(SMOKE_PAGES)} pages")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_writes(client, db: Path) -> list[dict]:
    """Record what the legacy write routes store, and which inputs they accept."""
    out: list[dict] = []

    def post(name, url, form, table):
        before_count, before_max = count(db, table), max_id(db, table)
        resp = client.post(url, data=form)
        after_count = count(db, table)
        created = row_dict(db, table, before_max + 1) if after_count > before_count else None
        out.append({
            "name": name, "url": url, "form": form, "status": resp.status_code,
            "rows_added": after_count - before_count, "created_row": created,
        })
        return created

    entry_form = {"seller": "1", "potato_type": "1", "weight": "100.25", "sacks_count": "10",
                  "truck_number": "ن ع 9", "chamber_number": "9", "date": "2026-03-01", "notes": ""}
    post("add entry", "/entries", entry_form, "entry")

    exit_form = {"buyer": "1", "seller": "1", "potato_type": "1", "weight": "333.33", "price_per_unit": "7.77",
                 "sacks_count": "33", "chamber_number": "1", "date": "2026-03-02", "notes": "x"}
    created = post("add exit (total = weight x price, stored as float)", "/exits", exit_form, "exit")

    if created:
        edit = dict(exit_form, exit_id=str(created["id"]), weight="10", price_per_unit="2.5")
        client.post("/exits/edit", data=edit)
        out.append({"name": "edit exit recomputes total", "url": "/exits/edit", "form": edit,
                    "row_after": row_dict(db, "exit", created["id"])})

    # Inputs the legacy forms accept or reject. The rewrite deliberately rejects all of these
    # (weights and prices must be > 0, sacks >= 0); this records the old behaviour.
    post("legacy rejects weight 0 (DataRequired treats 0 as empty)", "/exits", dict(exit_form, weight="0"), "exit")
    post("legacy accepts a negative weight", "/exits", dict(exit_form, weight="-5"), "exit")
    post("legacy accepts a negative price", "/exits", dict(exit_form, price_per_unit="-1"), "exit")
    post("legacy rejects 0 sacks on an entry", "/entries", dict(entry_form, sacks_count="0"), "entry")
    post("legacy accepts an exit larger than stock", "/exits",
         dict(exit_form, seller="3", weight="999999"), "exit")
    return out


# --------------------------------------------------------------------------- driver


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker", help=argparse.SUPPRESS)
    ap.add_argument("--smoke", metavar="FIXTURE", help="log in and render every legacy page on FIXTURE")
    ap.add_argument("--out", type=Path, default=GOLDEN)
    args = ap.parse_args()

    if args.smoke:
        run_smoke(args.smoke)
        return 0
    if args.worker:
        run_worker(args.worker, args.out)
        return 0

    fixtures = sorted(p.stem for p in FIXTURES.glob("*.sql"))
    for name in fixtures:
        subprocess.run([sys.executable, __file__, "--worker", name, "--out", str(args.out)], check=True, cwd=ROOT)
        print(f"captured {name} -> {args.out / (name + '.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
