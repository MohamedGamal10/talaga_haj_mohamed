"""Named adjustments of the seller report: legacy value next to the new one on a fixture where it changes."""
from __future__ import annotations

import pytest

from tests.helpers import login_as
from tests.parity_endpoints import goldens
from tests.parity_endpoints import seller as s


def legacy_seller(fixture, params):
    return next(g["context"] for g in goldens(fixture) if g["path"] == "/reports/seller" and g["params"] == params)


def new_seller(client_for, fixture, params):
    c = client_for(fixture)
    login_as(c, "accountant")
    r = c.get("/api/reports/seller", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_difference_2_remaining_counts_stock_before_the_range(client_for):
    """edge_cases, seller 1, 2026-01-01..2026-01-31: legacy nets only the range, the API is Stock up to the end date."""
    params = {"seller_id": 1, "start_date": "2026-01-01", "end_date": "2026-01-31"}
    legacy = legacy_seller("edge_cases", params)
    new = new_seller(client_for, "edge_cases", {"seller_id": 1, "date_from": "2026-01-01", "date_to": "2026-01-31"})
    adjusted = s.difference_2_remaining_in_range(new)
    assert new["remaining"] != adjusted["remaining"]  # the value really changes on this fixture
    assert adjusted["remaining"]["weight"] == pytest.approx(legacy["remaining_stats"]["weight"], abs=1e-9)
    assert adjusted["remaining"]["sacks"] == legacy["remaining_stats"]["sacks"]


def test_difference_2_later_operations_after_the_end_date_are_left_out_of_remaining(client_for):
    """edge_cases plus one entry and one exit dated after end_date (no fixture has any): remaining ignores them."""
    from tests.reports_helpers import add_entry, add_priced_exit
    c = client_for("edge_cases")
    login_as(c, "accountant")
    base = c.get("/api/reports/seller", params={"seller_id": 1, "date_to": "2026-01-31"}).json()
    add_entry(c, weight=500, sacks=50, seller=1, ptype=1, chamber=1, day="2026-02-15")
    add_priced_exit(c, weight=20, price=3, sacks=2, seller=1, ptype=1, buyer=1, chamber=1, day="2026-02-20")
    login_as(c, "accountant")
    after = c.get("/api/reports/seller", params={"seller_id": 1, "date_to": "2026-01-31"}).json()
    assert after["remaining"] == base["remaining"] and after["entry_stats"] == base["entry_stats"]
    legacy = legacy_seller("edge_cases", {"seller_id": 1, "end_date": "2026-01-31"})
    assert s.difference_2_remaining_in_range(after)["remaining"]["weight"] == pytest.approx(
        legacy["remaining_stats"]["weight"], abs=1e-9)
    all_time = c.get("/api/reports/seller", params={"seller_id": 1}).json()
    assert all_time["remaining"]["weight"] == pytest.approx(7851.73 + 480)  # the fixture already has later operations; ours add 500 - 20


def test_difference_2_with_a_start_date_only_remaining_is_all_time(client_for):
    params = {"seller_id": 1, "start_date": "2026-01-01"}
    legacy = legacy_seller("edge_cases", params)
    new = new_seller(client_for, "edge_cases", {"seller_id": 1, "date_from": "2026-01-01"})
    assert new["remaining"]["weight"] != pytest.approx(legacy["remaining_stats"]["weight"])
    assert s.difference_2_remaining_in_range(new)["remaining"]["weight"] == pytest.approx(
        legacy["remaining_stats"]["weight"], abs=1e-9)


def test_difference_2_touches_only_remaining_fields_and_rows_without_operations(client_for):
    new = new_seller(client_for, "edge_cases", {"seller_id": 1, "date_to": "2026-01-31"})
    adjusted = s.difference_2_remaining_in_range(new)
    for key in ("entry_stats", "exit_stats", "awaiting_count", "awaiting_weight"):
        assert adjusted[key] == new[key]
    before = {r["potato_type"]["id"]: r for r in new["potato_types"]}
    for row in adjusted["potato_types"]:
        old = before[row["potato_type"]["id"]]
        assert {k: v for k, v in row.items() if not k.startswith("remaining")} == \
            {k: v for k, v in old.items() if not k.startswith("remaining")}
    assert {r["potato_type"]["id"] for r in adjusted["potato_types"]} <= set(before)


def test_difference_3_two_types_with_one_name_are_two_rows(client_for):
    legacy = legacy_seller("edge_cases", {})
    new = new_seller(client_for, "edge_cases", {})
    same_name = [r for r in new["potato_types"] if r["potato_type"]["name"] == "سبونتا"]
    assert sorted(r["potato_type"]["id"] for r in same_name) == [1, 3]
    merged = s.difference_3_group_by_name(new)
    (row,) = [r for r in merged["potato_types"] if r["potato_type"]["name"] == "سبونتا"]
    assert row["entry_weight"] == pytest.approx(legacy["potato_summary"]["سبونتا"]["weight"], abs=1e-9)
    assert {k: v for k, v in merged.items() if k != "potato_types"} == {k: v for k, v in new.items() if k != "potato_types"}
