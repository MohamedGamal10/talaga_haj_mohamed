"""Date report (ticket #32): the operation parameter, entries and exits figures, the mixed priced + awaiting case."""
from __future__ import annotations

from decimal import Decimal

import pytest

from tests.reports_helpers import add_awaiting_exit, add_entry, add_priced_exit, as_role, seed_names

URL = "/api/reports/date"


@pytest.fixture
def world(client_for):
    c = client_for("empty")
    seed_names(c)
    add_entry(c, weight=100, sacks=10)
    add_entry(c, weight=50.5, sacks=5)
    add_priced_exit(c, weight=10, price=2, sacks=1)
    as_role(c, "accountant")
    return c


def test_operation_missing_gives_the_entries_report(world):
    r = world.get(URL)
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["operation"], body["total_weight"], body["total_sacks"]) == ("entries", 150.5, 15)
    assert body["total_sales"] is None and body["avg_price"] is None


def test_operation_empty_is_422(world):
    assert world.get(URL, params={"operation": ""}).status_code == 422


def test_operation_unknown_is_422(world):
    assert world.get(URL, params={"operation": "sales"}).status_code == 422


def test_exits_report_figures(world):
    body = world.get(URL, params={"operation": "exits"}).json()
    assert body["operation"] == "exits"
    assert (body["total_weight"], body["total_sacks"]) == (10, 1)
    assert Decimal(body["total_sales"]) == Decimal("20.00")
    assert Decimal(body["avg_price"]) == Decimal("2.00")
    assert (body["awaiting_count"], body["awaiting_weight"]) == (0, 0)


def test_exits_report_mixed_priced_and_awaiting(world):
    add_priced_exit(world, weight=30, price=4, sacks=3)  # priced: weight 40, sales 20 + 120 = 140
    add_awaiting_exit(world, weight=60, sacks=6)
    as_role(world, "accountant")
    body = world.get(URL, params={"operation": "exits"}).json()
    assert (body["total_weight"], body["total_sacks"]) == (100, 10)  # awaiting counts in weight and sacks
    assert Decimal(body["total_sales"]) == Decimal("140.00")
    assert Decimal(body["avg_price"]) == Decimal("3.50")  # 140 / 40, not 140 / 100
    assert (body["awaiting_count"], body["awaiting_weight"]) == (1, 60)


def test_exits_report_with_only_awaiting_has_null_average(client_for):
    c = client_for("empty")
    seed_names(c)
    add_entry(c, weight=100, sacks=10)
    add_awaiting_exit(c, weight=60, sacks=6)
    as_role(c, "accountant")
    body = c.get(URL, params={"operation": "exits"}).json()
    assert body["total_weight"] == 60 and Decimal(body["total_sales"]) == 0
    assert body["avg_price"] is None
    assert (body["awaiting_count"], body["awaiting_weight"]) == (1, 60)


def test_roles(world):
    as_role(world, "clerk")
    assert world.get(URL).status_code == 403
    world.cookies.clear()
    assert world.get(URL).status_code == 401
    as_role(world, "admin")
    assert world.get(URL).status_code == 200
