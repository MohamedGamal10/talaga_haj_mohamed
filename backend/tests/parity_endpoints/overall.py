"""Overall report parity: legacy /reports vs /api/reports/overall, with its named adjustments.

Each adjustment takes the API body and returns a copy; it touches only the fields of its own difference
(REWRITE_PLAN.md "Deliberate differences from the legacy reports"). Tests: tests/test_parity_overall.py."""
from __future__ import annotations

import copy
from collections import defaultdict
from typing import Any

from tests.parity_endpoints import Endpoint, same_count, same_money, same_weight

PARAMS: dict[str, str] = {}  # the overall report takes no filters


def _percentages(rows: list[dict[str, Any]]) -> None:
    """Recompute `percentage` from the rows left (floats: legacy's own raw value is the reference)."""
    total = sum(r["remaining_weight"] for r in rows)
    for r in rows:
        r["percentage"] = r["remaining_weight"] / total * 100 if total > 0 else None


def difference_1_types_without_entries(body: dict[str, Any]) -> dict[str, Any]:
    """Legacy drops a type that has exits but no entries from the per-type rows (its exits are still in the
    headline totals). Fields touched: the removed rows, and every row's `percentage` (recomputed without them)."""
    out = copy.deepcopy(body)
    out["potato_types"] = [r for r in out["potato_types"] if r["entry_sacks"] > 0]
    _percentages(out["potato_types"])
    return out


def difference_3_group_by_name(body: dict[str, Any]) -> dict[str, Any]:
    """Legacy groups per-type rows by name; the API groups by id. Combine rule: sums only (weights, sacks);
    `percentage` is recomputed from the combined totals. Fields touched: the per-type rows only."""
    out = copy.deepcopy(body)
    merged: dict[str, dict[str, Any]] = defaultdict(lambda: {"remaining_weight": 0.0, "entry_sacks": 0, "exit_sacks": 0,
                                                             "remaining_sacks": 0})
    for r in out["potato_types"]:
        m = merged[r["potato_type"]["name"]]
        m["remaining_weight"] += r["remaining_weight"]
        for key in ("entry_sacks", "exit_sacks", "remaining_sacks"):
            m[key] += r[key]
    out["potato_types"] = [{"potato_type": {"id": None, "name": name}, **m} for name, m in merged.items()]
    _percentages(out["potato_types"])
    return out


def difference_4_null_prices(body: dict[str, Any]) -> dict[str, Any]:
    """Legacy shows 0 where nothing is priced; the API says null. Fields touched: avg, highest, lowest price."""
    out = copy.deepcopy(body)
    for key in ("avg_price", "highest_price", "lowest_price"):
        if out[key] is None:
            out[key] = 0
    return out


def percentage_null(legacy_row: dict[str, Any], new_row: dict[str, Any]) -> dict[str, Any]:
    """Legacy leaves `percentage` and `remaining_sacks` out of every row when the total remaining weight is
    <= 0; the API always sends remaining_sacks and sends percentage null. Only the two fields of a row are
    touched: they are dropped from the new row where legacy has none (so they are compared only where legacy has them)."""
    out = dict(new_row)
    for key in ("percentage", "remaining_sacks"):
        if key not in legacy_row:
            if key == "percentage":
                assert out[key] is None, ("percentage must be null when legacy has none", out)
            out.pop(key)
    return out


def adjusted(body: dict[str, Any]) -> dict[str, Any]:
    return difference_3_group_by_name(difference_1_types_without_entries(difference_4_null_prices(body)))


def compare(legacy: dict[str, Any], body: dict[str, Any]) -> None:
    new = adjusted(body)
    same_weight("total_entry_weight", legacy["total_entry_weight"], new["total_entry_weight"])
    same_weight("total_exit_weight", legacy["total_exit_weight"], new["total_exit_weight"])
    same_count("total_entry_sacks", legacy["total_entry_sacks"], new["total_entry_sacks"])
    same_count("total_exit_sacks", legacy["total_exit_sacks"], new["total_exit_sacks"])
    for key in ("total_sales", "avg_price", "highest_price", "lowest_price"):
        same_money(key, legacy[key], new[key])
    legacy_rows = legacy["potato_distribution"]
    new_rows = {r["potato_type"]["name"]: r for r in new["potato_types"]}
    assert set(legacy_rows) == set(new_rows), (sorted(legacy_rows), sorted(new_rows))
    for name, lrow in legacy_rows.items():
        nrow = percentage_null(lrow, new_rows[name])
        same_weight(f"{name} weight", lrow["weight"], nrow["remaining_weight"])
        same_count(f"{name} entry_sacks", lrow["entry_sacks"], nrow["entry_sacks"])
        same_count(f"{name} exit_sacks", lrow["exit_sacks"], nrow["exit_sacks"])
        if "remaining_sacks" in lrow:
            same_count(f"{name} remaining_sacks", lrow["remaining_sacks"], nrow["remaining_sacks"])
        if "percentage" in lrow:
            same_money(f"{name} percentage", lrow["percentage"], nrow["percentage"])


ENDPOINT = Endpoint(
    legacy_path="/reports", api_path="/api/reports/overall", params=PARAMS, compare=compare,
    adjustments={"difference_1": difference_1_types_without_entries, "difference_3": difference_3_group_by_name,
                 "difference_4": difference_4_null_prices, "percentage_null": percentage_null})
