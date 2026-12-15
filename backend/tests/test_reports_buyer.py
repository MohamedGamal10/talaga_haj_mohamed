"""Buyer report (ticket #31): roles, filters, awaiting exits, the mixed priced + awaiting case."""
from __future__ import annotations

from decimal import Decimal

import pytest

from tests.reports_helpers import add_awaiting_exit, add_entry, add_priced_exit, as_role, seed_names

URL = "/api/reports/buyer"


@pytest.fixture
def empty(client_for):
    c = client_for("empty")
    seed_names(c, sellers=2, types=2, buyers=2)
    return c


def get(client, **params):
    r = client.get(URL, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_visitor_401_and_clerk_403(empty):
    assert empty.get(URL).status_code == 401
    as_role(empty, "clerk")
    assert empty.get(URL).status_code == 403


@pytest.mark.parametrize("role", ["admin", "accountant"])
def test_admin_and_accountant_get_200(empty, role):
    as_role(empty, role)
    assert empty.get(URL).status_code == 200


def test_nothing_recorded_gives_zeros_and_null_price(empty):
    as_role(empty, "accountant")
    body = get(empty)
    assert body["total_weight"] == 0 and body["total_sacks"] == 0 and Decimal(body["total_sales"]) == 0
    assert body["avg_price"] is None and body["potato_types"] == []
    assert (body["awaiting_count"], body["awaiting_weight"]) == (0, 0)


def test_mixed_priced_and_awaiting_for_one_buyer(empty):
    add_entry(empty, weight=2000, sacks=200, ptype=1)
    add_entry(empty, weight=2000, sacks=200, ptype=2)
    add_priced_exit(empty, weight=100, price=10, sacks=10, ptype=1)
    add_priced_exit(empty, weight=300, price=20, sacks=30, ptype=2)
    add_priced_exit(empty, weight=500, price=99, sacks=50, ptype=1, buyer=2)  # another buyer
    add_awaiting_exit(empty, weight=50, sacks=5, ptype=1)
    as_role(empty, "accountant")
    body = get(empty, buyer_id=1)
    assert body["total_weight"] == 450 and body["total_sacks"] == 45  # awaiting counts in weight and sacks
    assert Decimal(body["total_sales"]) == Decimal("7000.00")
    assert Decimal(body["avg_price"]) == Decimal("17.50")  # 7000 / 400 priced kg
    assert (body["awaiting_count"], body["awaiting_weight"]) == (1, 50)
    rows = {r["potato_type"]["id"]: r for r in body["potato_types"]}
    assert rows[1]["potato_type"] == {"id": 1, "name": "potato_type 1"}
    assert (rows[1]["weight"], rows[1]["sacks"], Decimal(rows[1]["total_sales"])) == (150, 15, Decimal("1000.00"))
    assert (rows[2]["weight"], rows[2]["sacks"], Decimal(rows[2]["total_sales"])) == (300, 30, Decimal("6000.00"))


def test_only_awaiting_exits_give_null_price(empty):
    add_entry(empty, weight=1000)
    add_awaiting_exit(empty, weight=200, sacks=20)
    as_role(empty, "accountant")
    body = get(empty)
    assert body["total_weight"] == 200 and Decimal(body["total_sales"]) == 0 and body["avg_price"] is None
    assert (body["awaiting_count"], body["awaiting_weight"]) == (1, 200)


def test_seller_filter_and_types_with_one_name_stay_apart(empty):
    from tests.test_exits import sql
    sql(empty, "UPDATE potato_type SET name='same'")
    add_priced_exit(empty, weight=10, price=2, ptype=1, seller=1)
    add_priced_exit(empty, weight=30, price=2, ptype=2, seller=1)
    add_priced_exit(empty, weight=70, price=2, ptype=2, seller=2)
    as_role(empty, "accountant")
    body = get(empty, seller_id=1)
    assert {r["potato_type"]["id"]: r["weight"] for r in body["potato_types"]} == {1: 10, 2: 30}


def test_half_up_money(empty):
    add_priced_exit(empty, weight=5, price=0.025)  # 0.125 -> 0.13
    as_role(empty, "accountant")
    body = get(empty)
    assert body["total_sales"] == "0.13" and body["potato_types"][0]["total_sales"] == "0.13"
