"""Checks on the legacy app and its golden files. Run with the legacy venv:

    legacy\\venv\\Scripts\\python -m pytest parity

- The goldens must be exactly what the legacy app produces today. If this fails after a fixture
  or legacy change, re-run parity/capture_legacy.py and review the diff before committing it.
- A few headline numbers are asserted by name, so the goldens can't silently drift.
- Every legacy page must render after logging in (the legacy app stays runnable).

The rewrite's own parity tests (phase 2) read parity/golden/*.json and compare the new API to it,
allowing only the deliberate differences listed in REWRITE_PLAN.md.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

PARITY = Path(__file__).resolve().parent
SCRIPT = PARITY / "capture_legacy.py"
FIXTURES = sorted(p.stem for p in (PARITY / "fixtures").glob("*.sql"))


def golden(name):
    return json.loads((PARITY / "golden" / f"{name}.json").read_text(encoding="utf-8"))


def report(g, path, **params):
    for r in g["reports"]:
        if r["path"] == path and r["params"] == params:
            return r["context"]
    raise KeyError((path, params))


@pytest.fixture(scope="session")
def fresh_capture(tmp_path_factory):
    out = tmp_path_factory.mktemp("capture")
    subprocess.run([sys.executable, str(SCRIPT), "--out", str(out)], check=True, capture_output=True)
    return out


@pytest.mark.parametrize("name", FIXTURES)
def test_golden_matches_legacy(name, fresh_capture):
    fresh = json.loads((fresh_capture / f"{name}.json").read_text(encoding="utf-8"))
    assert fresh == golden(name)


@pytest.mark.parametrize("name", FIXTURES)
def test_legacy_pages_render(name):
    subprocess.run([sys.executable, str(SCRIPT), "--smoke", name], check=True)


def test_real_data_headline_numbers():
    ctx = report(golden("real_anonymized"), "/reports")
    assert ctx["potato_distribution"]["سبونتا"]["weight"] == 3600.0
    assert ctx["potato_distribution"]["كارا"]["weight"] == 900.0
    assert ctx["total_sales"] == 48700.0
    assert ctx["highest_price"] == 30.0 and ctx["lowest_price"] == 10.0


def test_quirk_a_overall_report_drops_exits_of_types_without_entries():
    ctx = report(golden("edge_cases"), "/reports")
    assert "ليدي روزيتا" not in ctx["potato_distribution"]
    assert ctx["total_exit_weight"] == 6483.33  # ...but the overall exit total still counts them


def test_quirk_b_seller_report_remaining_is_limited_to_the_date_range():
    g = golden("edge_cases")
    all_time = report(g, "/reports/seller", seller_id=1)["remaining_stats"]["weight"]
    january = report(g, "/reports/seller", seller_id=1, start_date="2026-01-01", end_date="2026-01-31")
    assert january["remaining_stats"]["weight"] != all_time


def test_quirk_c_type_report_merges_types_with_the_same_name():
    ctx = report(golden("edge_cases"), "/reports/potato_type", type="سبونتا")
    assert list(ctx["potato_summary"]) == ["سبونتا"]
    assert ctx["total_entry_weight"] == 5000.0 + 2500.5 + 800.0 + 600.0  # types 1 and 3 together


def test_end_date_covers_the_whole_day():
    ctx = report(golden("edge_cases"), "/reports/date", operation_type="entries", end_date="2026-01-31")
    ids = [e["id"] for e in ctx["entries"]]
    assert 4 in ids  # dated 2026-01-31 23:59:59
    assert 5 not in ids  # dated 2026-02-01


def test_legacy_write_rules():
    writes = {w["name"]: w for w in golden("edge_cases")["writes"]}
    assert writes["add exit (total = weight x price, stored as float)"]["created_row"]["total_price"] == 2589.9741
    assert writes["edit exit recomputes total"]["row_after"]["total_price"] == 25.0
    assert writes["legacy rejects weight 0 (DataRequired treats 0 as empty)"]["rows_added"] == 0
    assert writes["legacy accepts a negative weight"]["rows_added"] == 1
    assert writes["legacy accepts an exit larger than stock"]["rows_added"] == 1
