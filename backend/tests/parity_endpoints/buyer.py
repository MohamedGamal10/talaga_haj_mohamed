"""Buyer report parity: legacy /reports/buyer vs /api/reports/buyer, with its named adjustments.
Tests: tests/test_parity_buyer.py."""
from __future__ import annotations

import copy
from collections import defaultdict
from typing import Any

from tests.parity_endpoints import Endpoint, same_count, same_money, same_weight

PARAMS: dict[str, str] = {"buyer_id": "buyer_id", "seller_id": "seller_id", "start_date": "date_from",
                          "end_date": "date_to"}


def difference_3_group_by_name(body: dict[str, Any]) -> dict[str, Any]:
    """Legacy groups the per-type summary by name; the API groups by id. Combine rule: sums only (weight, sacks,
    sales). Fields touched: the per-type rows only."""
    out = copy.deepcopy(body)
    merged: dict[str, dict[str, Any]] = defaultdict(lambda: {"weight": 0.0, "sacks": 0, "total_sales": 0.0})
    for r in out["potato_types"]:
        m = merged[r["potato_type"]["name"]]
        m["weight"] += r["weight"]
        m["sacks"] += r["sacks"]
        m["total_sales"] += float(r["total_sales"])
    out["potato_types"] = [{"potato_type": {"id": None, "name": name}, **m} for name, m in merged.items()]
    return out


def difference_4_null_prices(body: dict[str, Any]) -> dict[str, Any]:
    """Legacy shows 0 where nothing is priced; the API says null. Fields touched: avg_price."""
    out = copy.deepcopy(body)
    if out["avg_price"] is None:
        out["avg_price"] = 0
    return out


def compare(legacy: dict[str, Any], body: dict[str, Any]) -> None:
    new = difference_3_group_by_name(difference_4_null_prices(body))
    stats = legacy["stats"]
    same_weight("total_weight", stats["total_weight"], new["total_weight"])
    same_count("total_sacks", stats["total_sacks"], new["total_sacks"])
    same_money("total_sales", stats["total_price"], new["total_sales"])
    same_money("avg_price", stats["avg_price"], new["avg_price"])
    new_rows = {r["potato_type"]["name"]: r for r in new["potato_types"]}
    assert set(legacy["potato_summary"]) == set(new_rows), (sorted(legacy["potato_summary"]), sorted(new_rows))
    for name, lrow in legacy["potato_summary"].items():
        same_weight(f"{name} weight", lrow["weight"], new_rows[name]["weight"])
        same_count(f"{name} sacks", lrow["sacks"], new_rows[name]["sacks"])
        same_money(f"{name} sales", lrow["total_price"], new_rows[name]["total_sales"])


ENDPOINT = Endpoint(legacy_path="/reports/buyer", api_path="/api/reports/buyer", params=PARAMS, compare=compare,
                    adjustments={"difference_3": difference_3_group_by_name, "difference_4": difference_4_null_prices})
