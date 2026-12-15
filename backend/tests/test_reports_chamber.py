"""Chamber report and chamber list (ticket #33): behaviour through the HTTP API."""
from __future__ import annotations

import pytest

from tests.helpers import call
from tests.reports_helpers import add_awaiting_exit, add_entry, add_priced_exit, as_role, seed_names


@pytest.fixture
def empty(client_for):
    c = client_for("empty")
    seed_names(c, sellers=2)
    return c


def chamber(client, **params):
    r = client.get("/api/reports/chamber", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_chamber_number_is_required(empty):
    as_role(empty, "accountant")
    assert call(empty, "GET", "/api/reports/chamber").status_code == 422


def test_totals_for_one_chamber_include_awaiting_exits(empty):
    add_entry(empty, weight=1000, sacks=100, chamber=1)
    add_entry(empty, weight=500, sacks=50, chamber=2)
    add_priced_exit(empty, weight=100, price=3, sacks=10, chamber=1)
    add_awaiting_exit(empty, weight=40, sacks=4, chamber=1)
    add_awaiting_exit(empty, weight=7, sacks=1, chamber=2)
    as_role(empty, "accountant")
    body = chamber(empty, chamber_number=1)
    assert (body["total_entry_weight"], body["total_entry_sacks"]) == (1000, 100)
    assert (body["total_exit_weight"], body["total_exit_sacks"]) == (140, 14)
    assert (body["awaiting_count"], body["awaiting_weight"]) == (1, 40)


def test_seller_filter(empty):
    add_entry(empty, weight=300, sacks=3, seller=1)
    add_entry(empty, weight=200, sacks=2, seller=2)
    add_priced_exit(empty, weight=50, price=1, sacks=1, seller=2)
    as_role(empty, "accountant")
    body = chamber(empty, chamber_number=1, seller_id=2)
    assert (body["total_entry_weight"], body["total_exit_weight"]) == (200, 50)


def test_chambers_list_is_sorted_distinct_and_includes_exit_only_chambers(empty):
    add_entry(empty, weight=1, chamber=5)
    add_entry(empty, weight=1, chamber=2)
    add_entry(empty, weight=1, chamber=5)
    add_priced_exit(empty, weight=1, price=1, chamber=7)
    add_priced_exit(empty, weight=1, price=1, chamber=2)
    as_role(empty, "accountant")
    r = call(empty, "GET", "/api/reports/chambers")
    assert r.status_code == 200 and r.json() == [2, 5, 7]


def test_chambers_list_empty(empty):
    as_role(empty, "accountant")
    assert call(empty, "GET", "/api/reports/chambers").json() == []


@pytest.mark.parametrize("path", ["/api/reports/chamber?chamber_number=1", "/api/reports/chambers"])
def test_roles(empty, path):
    for role, status in (("admin", 200), ("accountant", 200), ("clerk", 403)):
        as_role(empty, role)
        assert call(empty, "GET", path).status_code == status
    empty.cookies.clear()
    assert call(empty, "GET", path).status_code == 401
