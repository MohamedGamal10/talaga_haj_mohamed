"""Named adjustments of the buyer report: legacy value next to the new one on a fixture where it changes."""
from __future__ import annotations

import pytest

from tests.helpers import login_as
from tests.parity_endpoints import buyer as b
from tests.parity_endpoints import goldens


def legacy_buyer(fixture, **params):
    return next(g["context"] for g in goldens(fixture) if g["path"] == "/reports/buyer" and g["params"] == params)


def new_buyer(client_for, fixture, **params):
    c = client_for(fixture)
    login_as(c, "accountant")
    return c.get("/api/reports/buyer", params=params).json()


def test_difference_3_two_types_with_one_name_are_two_rows(client_for):
    legacy, new = legacy_buyer("edge_cases"), new_buyer(client_for, "edge_cases")
    same_name = [r for r in new["potato_types"] if r["potato_type"]["name"] == "سبونتا"]
    assert sorted(r["potato_type"]["id"] for r in same_name) == [1, 3]
    assert sum(r["weight"] for r in same_name) == pytest.approx(legacy["potato_summary"]["سبونتا"]["weight"], abs=1e-9)
    adjusted = b.difference_3_group_by_name(new)
    assert [r["potato_type"]["name"] for r in adjusted["potato_types"]].count("سبونتا") == 1
    assert {k: v for k, v in adjusted.items() if k != "potato_types"} == {k: v for k, v in new.items() if k != "potato_types"}


def test_difference_4_average_is_null_not_zero_when_nothing_is_priced(client_for):
    legacy, new = legacy_buyer("empty")["stats"], new_buyer(client_for, "empty")
    assert legacy["avg_price"] == 0 and new["avg_price"] is None
    adjusted = b.difference_4_null_prices(new)
    assert adjusted["avg_price"] == 0
    assert {k: v for k, v in adjusted.items() if k != "avg_price"} == {k: v for k, v in new.items() if k != "avg_price"}


def test_difference_4_leaves_a_real_average_alone(client_for):
    new = new_buyer(client_for, "edge_cases")
    assert b.difference_4_null_prices(new) == new
