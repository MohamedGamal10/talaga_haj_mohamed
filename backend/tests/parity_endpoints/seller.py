"""Seller report parity: legacy /reports/seller vs /api/reports/seller, with its named adjustments.

Each adjustment takes the API body and returns a copy; it touches only the fields of its own difference
(REWRITE_PLAN.md "Deliberate differences from the legacy reports"). Tests: tests/test_parity_seller.py."""
from __future__ import annotations

import copy
from collections import defaultdict
from typing import Any

from tests.parity_endpoints import Endpoint, same_count, same_money, same_weight

PARAMS = {"seller_id": "seller_id", "start_date": "date_from", "end_date": "date_to"}
SUMS = ("entry_weight", "entry_sacks", "entry_operations", "exit_weight", "exit_sacks", "exit_operations",
        "remaining_weight", "remaining_sacks")


def difference_2_remaining_in_range(body: dict[str, Any]) -> dict[str, Any]:
    """Legacy's remaining is entries minus exits inside the date range; the API's is Stock up to `date_to`.
    Fields touched: `remaining` and every row's remaining_weight / remaining_sacks (back to range entries minus
    range exits), and the rows of types with no operation in the range (legacy has no row for them)."""
    out = copy.deepcopy(body)
    out["remaining"] = {"weight": out["entry_stats"]["total_weight"] - out["exit_stats"]["total_weight"],
                        "sacks": out["entry_stats"]["total_sacks"] - out["exit_stats"]["total_sacks"]}
    rows = [r for r in out["potato_types"] if r["entry_operations"] + r["exit_operations"] > 0]
    for r in rows:
        r["remaining_weight"] = r["entry_weight"] - r["exit_weight"]
        r["remaining_sacks"] = r["entry_sacks"] - r["exit_sacks"]
    out["potato_types"] = rows
    return out


def difference_3_group_by_name(body: dict[str, Any]) -> dict[str, Any]:
    """Legacy groups per-type rows by name; the API groups by id. Combine rule: sums only. Fields touched:
    the per-type rows only."""
    out = copy.deepcopy(body)
    merged: dict[str, dict[str, Any]] = defaultdict(lambda: dict.fromkeys(SUMS, 0))
    for r in out["potato_types"]:
        m = merged[r["potato_type"]["name"]]
        for key in SUMS:
            m[key] += r[key]
    out["potato_types"] = [{"potato_type": {"id": None, "name": name}, **m} for name, m in merged.items()]
    return out


def adjusted(body: dict[str, Any]) -> dict[str, Any]:
    return difference_3_group_by_name(difference_2_remaining_in_range(body))


def compare(legacy: dict[str, Any], body: dict[str, Any]) -> None:
    new = adjusted(body)
    same_weight("entry weight", legacy["entry_stats"]["total_weight"], new["entry_stats"]["total_weight"])
    same_count("entry sacks", legacy["entry_stats"]["total_sacks"], new["entry_stats"]["total_sacks"])
    same_weight("exit weight", legacy["exit_stats"]["total_weight"], new["exit_stats"]["total_weight"])
    same_count("exit sacks", legacy["exit_stats"]["total_sacks"], new["exit_stats"]["total_sacks"])
    same_money("total sales", legacy["exit_stats"]["total_price"], new["exit_stats"]["total_sales"])
    same_weight("remaining weight", legacy["remaining_stats"]["weight"], new["remaining"]["weight"])
    same_count("remaining sacks", legacy["remaining_stats"]["sacks"], new["remaining"]["sacks"])
    legacy_rows = legacy["potato_summary"]
    new_rows = {r["potato_type"]["name"]: r for r in new["potato_types"]}
    assert set(legacy_rows) == set(new_rows), (sorted(legacy_rows), sorted(new_rows))
    for name, lrow in legacy_rows.items():
        nrow = new_rows[name]
        for lkey, nkey in (("weight", "entry_weight"), ("exit_weight", "exit_weight"),
                           ("remaining_weight", "remaining_weight")):
            same_weight(f"{name} {lkey}", lrow[lkey], nrow[nkey])
        for lkey, nkey in (("sacks", "entry_sacks"), ("operations", "entry_operations"), ("exit_sacks", "exit_sacks"),
                           ("exit_operations", "exit_operations"), ("remaining_sacks", "remaining_sacks")):
            same_count(f"{name} {lkey}", lrow[lkey], nrow[nkey])
    assert new["awaiting_count"] == 0  # legacy fixtures have no exit awaiting review


ENDPOINT = Endpoint(
    legacy_path="/reports/seller", api_path="/api/reports/seller", params=PARAMS, compare=compare,
    adjustments={"difference_2": difference_2_remaining_in_range, "difference_3": difference_3_group_by_name})
