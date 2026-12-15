"""Potato-type report parity extras (ticket #34): difference 3 and the row ids behind a name."""
from __future__ import annotations

import pytest

from tests.helpers import login_as
from tests.parity_endpoints import goldens
from tests.parity_endpoints import potato_type as p
from tests.test_parity_reports import all_ids


def legacy_for(fixture, name):
    return next(g["context"] for g in goldens(fixture) if g["path"] == "/reports/potato_type" and g["params"].get("type") == name)


def test_difference_3_two_types_named_alike_come_back_separately(client_for):
    c = client_for("edge_cases")
    login_as(c, "accountant")
    legacy = legacy_for("edge_cases", "سبونتا")
    assert p.type_ids(c, "سبونتا") == [1, 3]
    parts = [c.get(p.API, params={"potato_type_id": i}).json() for i in (1, 3)]
    assert all(len(b["potato_types"]) == 1 for b in parts)  # new: one row per id, where legacy merged them
    assert len(legacy["potato_summary"]) == 1
    merged = p.combine(parts)
    assert merged["total_entry_weight"] == pytest.approx(legacy["total_entry_weight"], abs=1e-9)
    assert merged["total_exit_sacks"] == legacy["total_exit_sacks"]
    assert merged["remaining_weight"] == pytest.approx(legacy["remaining_weight"], abs=1e-9)
    adjusted = p.difference_3_group_by_name(merged)
    assert len(adjusted["potato_types"]) == 1 and adjusted["potato_types"][0]["potato_type"]["name"] == "سبونتا"
    # only the rows change
    assert {k: v for k, v in adjusted.items() if k != "potato_types"} == {k: v for k, v in merged.items() if k != "potato_types"}


@pytest.mark.parametrize("fixture,name", [("edge_cases", "سبونتا"), ("edge_cases", "كارا"), ("real_anonymized", "سبونتا")])
def test_row_ids_behind_a_name_are_the_union_over_its_ids(client_for, fixture, name):
    c = client_for(fixture)
    login_as(c, "accountant")
    legacy = legacy_for(fixture, name)
    for key, path in (("entries", "/api/entries"), ("exits", "/api/exits")):
        ids = sorted(i for t in p.type_ids(c, name) for i in all_ids(c, path, {"potato_type_id": t}))
        assert ids == sorted(r["id"] for r in legacy[key])
