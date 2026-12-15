"""Potato-type report parity: legacy /reports/potato_type vs /api/reports/potato-type.

Difference 3: legacy filters and groups by type NAME, the API by type id. A legacy `type` name maps to every id
with that name; the API is called once per id and the results are combined (sums only: weights, sacks, awaiting
count and weight; per-type rows are kept apart, and `difference_3_group_by_name` merges them by name).
Tests: tests/test_parity_potato_type.py."""
from __future__ import annotations

import copy
from collections import defaultdict
from typing import Any

from tests.helpers import call
from tests.parity_endpoints import Endpoint, same_count, same_weight

PARAMS = {"type": "potato_type_id"}  # the name is translated to ids in `fetch`
API = "/api/reports/potato-type"
SUMS = ("total_entry_weight", "total_entry_sacks", "total_exit_weight", "total_exit_sacks", "remaining_weight",
        "remaining_sacks", "awaiting_count", "awaiting_weight")


def type_ids(client: Any, name: str) -> list[int]:
    ids: list[int] = []
    page = 1
    while True:
        r = call(client, "GET", f"/api/potato-types?page={page}&page_size=200")
        assert r.status_code == 200, r.text
        body = r.json()
        ids += [t["id"] for t in body["items"] if t["name"] == name]
        if page * 200 >= body["total"]:
            return ids
        page += 1


def combine(bodies: list[dict[str, Any]]) -> dict[str, Any]:
    """Sums only. An empty list (a name no type has) is an all-zero body."""
    out: dict[str, Any] = {k: sum(b[k] for b in bodies) for k in SUMS}
    out["potato_types"] = [row for b in bodies for row in b["potato_types"]]
    return out


def fetch(client: Any, legacy: dict[str, Any]) -> dict[str, Any]:
    unknown = set(legacy) - set(PARAMS)
    assert not unknown, f"legacy params with no mapping: {sorted(unknown)}"
    ids: list[int | None] = [None] if not legacy.get("type") else list(type_ids(client, legacy["type"]))
    bodies = []
    for type_id in ids:
        r = call(client, "GET", API + (f"?potato_type_id={type_id}" if type_id is not None else ""))
        assert r.status_code == 200, r.text
        bodies.append(r.json())
    return combine(bodies)


def difference_3_group_by_name(body: dict[str, Any]) -> dict[str, Any]:
    """Legacy groups the per-type rows by name; the API by id. Sums only. Fields touched: the per-type rows."""
    out = copy.deepcopy(body)
    merged: dict[str, dict[str, Any]] = defaultdict(lambda: {"entry_weight": 0.0, "entry_sacks": 0, "exit_weight": 0.0,
                                                             "exit_sacks": 0, "remaining_weight": 0.0, "remaining_sacks": 0})
    for r in out["potato_types"]:
        m = merged[r["potato_type"]["name"]]
        for key in m:
            m[key] += r[key]
    out["potato_types"] = [{"potato_type": {"id": None, "name": name}, **m} for name, m in merged.items()]
    return out


def compare(legacy: dict[str, Any], body: dict[str, Any]) -> None:
    new = difference_3_group_by_name(body)
    for key in ("total_entry_weight", "total_exit_weight", "remaining_weight"):
        same_weight(key, legacy[key], new[key])
    for key in ("total_entry_sacks", "total_exit_sacks", "remaining_sacks"):
        same_count(key, legacy[key], new[key])
    legacy_rows = legacy["potato_summary"]
    new_rows = {r["potato_type"]["name"]: r for r in new["potato_types"]}
    assert set(legacy_rows) == set(new_rows), (sorted(legacy_rows), sorted(new_rows))
    for name, lrow in legacy_rows.items():
        for key in ("entry_weight", "exit_weight", "remaining_weight"):
            same_weight(f"{name} {key}", lrow[key], new_rows[name][key])
        for key in ("entry_sacks", "exit_sacks", "remaining_sacks"):
            same_count(f"{name} {key}", lrow[key], new_rows[name][key])


ENDPOINT = Endpoint(
    legacy_path="/reports/potato_type", api_path=API, params=PARAMS, compare=compare, fetch=fetch,
    compare_rows=False,  # the row ids are checked in tests/test_parity_potato_type.py (a name is several ids)
    adjustments={"difference_3": difference_3_group_by_name})
