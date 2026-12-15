"""Potato-type report (ticket #34): figures per type id, awaiting exits, roles."""
from __future__ import annotations

import pytest

from tests.reports_helpers import add_awaiting_exit, add_entry, add_priced_exit, as_role, seed_names

URL = "/api/reports/potato-type"


@pytest.fixture
def world(client_for):
    c = client_for("empty")
    seed_names(c, types=2)
    add_entry(c, weight=100, sacks=10, ptype=1)
    add_entry(c, weight=50, sacks=5, ptype=2)
    add_priced_exit(c, weight=30, price=2, sacks=3, ptype=1)
    add_awaiting_exit(c, weight=10, sacks=1, ptype=1)
    as_role(c, "accountant")
    return c


def test_visitor_401_and_clerk_403(world):
    world.cookies.clear()
    assert world.get(URL).status_code == 401
    as_role(world, "clerk")
    assert world.get(URL).status_code == 403


def test_filtered_by_one_type_id(world):
    body = world.get(URL, params={"potato_type_id": 1}).json()
    assert (body["total_entry_weight"], body["total_entry_sacks"]) == (100, 10)
    assert (body["total_exit_weight"], body["total_exit_sacks"]) == (40, 4)  # awaiting exit counts
    assert (body["remaining_weight"], body["remaining_sacks"]) == (60, 6)
    assert (body["awaiting_count"], body["awaiting_weight"]) == (1, 10)
    [row] = body["potato_types"]
    assert row["potato_type"] == {"id": 1, "name": "potato_type 1"}
    assert (row["entry_weight"], row["exit_weight"], row["remaining_weight"], row["remaining_sacks"]) == (100, 40, 60, 6)


def test_unfiltered_has_a_row_per_type_id(world):
    body = world.get(URL).json()
    assert [r["potato_type"]["id"] for r in body["potato_types"]] == [1, 2]
    assert body["remaining_weight"] == 110


def test_negative_remaining_for_an_oversold_type(client_for):
    c = client_for("empty")
    seed_names(c)
    add_priced_exit(c, weight=5, price=1, sacks=2)
    as_role(c, "admin")
    body = c.get(URL).json()
    assert (body["remaining_weight"], body["remaining_sacks"]) == (-5, -2)
    assert body["potato_types"][0]["entry_weight"] == 0
