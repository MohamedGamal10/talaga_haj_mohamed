"""Named adjustments of the overall report: each shows legacy next to the new value on a fixture where it
changes, and that it touches only its own fields. Differences are listed in REWRITE_PLAN.md."""
from __future__ import annotations

import pytest

from tests.helpers import login_as
from tests.parity_endpoints import goldens
from tests.parity_endpoints import overall as o
from tests.reports_helpers import add_entry, add_priced_exit, seed_names


def legacy_overall(fixture):
    return next(g["context"] for g in goldens(fixture) if g["path"] == "/reports" and not g["params"])


def new_overall(shared_client, fixture):
    c = shared_client(fixture)
    return c.get("/api/reports/overall").json()


def top_level_without(body, *keys):
    return {k: v for k, v in body.items() if k not in keys}


def test_difference_1_a_type_with_exits_but_no_entries_is_counted(shared_client):
    legacy, new = legacy_overall("edge_cases"), new_overall(shared_client, "edge_cases")
    assert "ليدي روزيتا" not in legacy["potato_distribution"]  # legacy dropped type 4 and its exits per type
    row4 = next(r for r in new["potato_types"] if r["potato_type"]["id"] == 4)
    assert (row4["remaining_weight"], row4["entry_sacks"], row4["exit_sacks"], row4["remaining_sacks"]) == (-200, 0, 20, -20)
    adjusted = o.difference_1_types_without_entries(new)
    assert all(r["potato_type"]["id"] != 4 for r in adjusted["potato_types"])
    # only the rows and their percentages change
    assert top_level_without(adjusted, "potato_types") == top_level_without(new, "potato_types")
    before = {r["potato_type"]["id"]: r["remaining_weight"] for r in new["potato_types"] if r["potato_type"]["id"] != 4}
    assert {r["potato_type"]["id"]: r["remaining_weight"] for r in adjusted["potato_types"]} == before
    assert new["total_exit_weight"] == legacy["total_exit_weight"]  # the headline already counted them in legacy


def test_difference_3_two_types_with_one_name_are_two_rows(shared_client):
    legacy, new = legacy_overall("edge_cases"), new_overall(shared_client, "edge_cases")
    same_name = [r for r in new["potato_types"] if r["potato_type"]["name"] == "سبونتا"]
    assert sorted(r["potato_type"]["id"] for r in same_name) == [1, 3]  # new: one row per type id
    assert sum(r["remaining_weight"] for r in same_name) == pytest.approx(legacy["potato_distribution"]["سبونتا"]["weight"], abs=1e-9)
    adjusted = o.difference_3_group_by_name(o.difference_1_types_without_entries(new))
    assert [r["potato_type"]["name"] for r in adjusted["potato_types"]].count("سبونتا") == 1
    assert top_level_without(adjusted, "potato_types") == top_level_without(new, "potato_types")


def test_difference_4_prices_are_null_not_zero_when_nothing_is_priced(shared_client):
    legacy, new = legacy_overall("empty"), new_overall(shared_client, "empty")
    assert (legacy["avg_price"], legacy["highest_price"], legacy["lowest_price"]) == (0, 0, 0)
    assert (new["avg_price"], new["highest_price"], new["lowest_price"]) == (None, None, None)
    adjusted = o.difference_4_null_prices(new)
    assert (adjusted["avg_price"], adjusted["highest_price"], adjusted["lowest_price"]) == (0, 0, 0)
    assert top_level_without(adjusted, "avg_price", "highest_price", "lowest_price") == top_level_without(
        new, "avg_price", "highest_price", "lowest_price")


def test_difference_4_leaves_real_prices_alone(shared_client):
    new = new_overall(shared_client, "edge_cases")
    assert o.difference_4_null_prices(new) == new


def test_percentage_null_when_legacy_has_no_percentage(client_for):
    """Legacy (total remaining <= 0) leaves percentage and remaining_sacks out of the row. Here the real API on a
    DB where everything was sold (legacy's own rule gives this row: weight, entry_sacks, exit_sacks only)."""
    c = client_for("empty")
    seed_names(c)
    add_entry(c, weight=100, sacks=10)
    add_priced_exit(c, weight=100, price=2, sacks=10)
    login_as(c, "accountant")
    row = c.get("/api/reports/overall").json()["potato_types"][0]
    legacy_row = {"weight": 0.0, "entry_sacks": 10, "exit_sacks": 10}
    assert "percentage" not in legacy_row and row["percentage"] is None and row["remaining_sacks"] == 0
    adjusted = o.percentage_null(legacy_row, row)
    assert "percentage" not in adjusted and "remaining_sacks" not in adjusted
    assert adjusted["remaining_weight"] == row["remaining_weight"]  # nothing else touched


def test_a_percentage_that_legacy_has_is_kept(shared_client):
    new = new_overall(shared_client, "real_anonymized")
    row = new["potato_types"][0]
    assert o.percentage_null({"percentage": 80.0, "remaining_sacks": 1}, row) == row


def test_percentage_null_adjustment_is_exercised_end_to_end_and_changes_the_row(client_for):
    """No golden has a total remaining <= 0 (every fixture's rows carry a percentage), so this builds the case:
    everything sold. The legacy-shaped context has no percentage / remaining_sacks; `compare` passes only through
    the adjustment, and the adjustment really changes the row (two fields dropped)."""
    c = client_for("empty")
    seed_names(c)
    add_entry(c, weight=100, sacks=10)
    add_priced_exit(c, weight=100, price=2, sacks=10)
    login_as(c, "accountant")
    body = c.get("/api/reports/overall").json()
    (row,) = body["potato_types"]
    assert row["percentage"] is None and row["remaining_sacks"] == 0
    legacy = {"total_entry_weight": 100.0, "total_exit_weight": 100.0, "total_entry_sacks": 10, "total_exit_sacks": 10,
              "total_sales": 200.0, "avg_price": 2.0, "highest_price": 2.0, "lowest_price": 2.0,
              "potato_distribution": {"potato_type 1": {"weight": 0.0, "entry_sacks": 10, "exit_sacks": 10}}}
    o.compare(legacy, body)
    adjusted = o.percentage_null(legacy["potato_distribution"]["potato_type 1"], row)
    assert set(row) - set(adjusted) == {"percentage", "remaining_sacks"}
