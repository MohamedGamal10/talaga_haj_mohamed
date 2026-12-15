"""Overall report (ticket #29): roles, awaiting exits, the mixed priced + awaiting case, half-up rounding."""
from __future__ import annotations

from decimal import Decimal

import pytest

from tests.reports_helpers import add_awaiting_exit, add_entry, add_priced_exit, as_role, seed_names
from tests.helpers import call

URL = "/api/reports/overall"


@pytest.fixture
def empty(client_for):
    c = client_for("empty")
    seed_names(c, sellers=1, types=3, buyers=1)
    return c


def get(client):
    r = client.get(URL)
    assert r.status_code == 200, r.text
    return r.json()


def test_visitor_gets_401(empty):
    assert empty.get(URL).status_code == 401


def test_clerk_gets_403(empty):
    as_role(empty, "clerk")
    assert empty.get(URL).status_code == 403


@pytest.mark.parametrize("role", ["admin", "accountant"])
def test_admin_and_accountant_get_200(empty, role):
    as_role(empty, role)
    assert empty.get(URL).status_code == 200


def test_report_resource_is_view_only_for_admin_and_accountant():
    from app.models import User
    from app.permissions import can
    for role, expected in (("admin", True), ("accountant", True), ("clerk", False)):
        user = User(id=1, role=role, username=role, full_name=role, password_hash="x")
        assert can(user, "view", "report") is expected
        assert not can(user, "add", "report")


def test_nothing_recorded_gives_zeros_and_null_prices(empty):
    as_role(empty, "accountant")
    body = get(empty)
    assert body["total_entry_weight"] == 0 and body["total_exit_sacks"] == 0
    assert Decimal(body["total_sales"]) == 0
    assert body["avg_price"] is None and body["highest_price"] is None and body["lowest_price"] is None
    assert body["potato_types"] == []
    assert body["awaiting_count"] == 0 and body["awaiting_weight"] == 0


def test_only_awaiting_exits(empty):
    add_entry(empty, weight=1000, sacks=100)
    add_awaiting_exit(empty, weight=200, sacks=20)
    as_role(empty, "accountant")
    body = get(empty)
    assert body["total_exit_weight"] == 200 and body["total_exit_sacks"] == 20
    assert Decimal(body["total_sales"]) == 0
    assert body["avg_price"] is None and body["highest_price"] is None and body["lowest_price"] is None
    assert (body["awaiting_count"], body["awaiting_weight"]) == (1, 200)
    (row,) = body["potato_types"]
    assert row["remaining_weight"] == 800 and row["remaining_sacks"] == 80  # the awaiting exit counts in Stock
    assert row["potato_type"] == {"id": 1, "name": "potato_type 1"}


def test_mixed_priced_and_awaiting(empty):
    add_entry(empty, weight=1000, sacks=100)
    add_priced_exit(empty, weight=100, price=10, sacks=10)
    add_priced_exit(empty, weight=300, price=20, sacks=30)
    add_awaiting_exit(empty, weight=50, sacks=5)
    as_role(empty, "accountant")
    body = get(empty)
    assert body["total_exit_weight"] == 450 and body["total_exit_sacks"] == 45
    assert Decimal(body["total_sales"]) == Decimal("7000.00")
    assert Decimal(body["avg_price"]) == Decimal("17.50")  # 7000 / 400 priced kg, not 7000 / 450
    assert Decimal(body["highest_price"]) == Decimal("20.00")
    assert Decimal(body["lowest_price"]) == Decimal("10.00")  # no zero from the awaiting exit
    assert (body["awaiting_count"], body["awaiting_weight"]) == (1, 50)
    assert body["potato_types"][0]["remaining_weight"] == 550


def test_half_up_money_and_percentage(empty):
    # sales 5 x 0.025 = 0.125 -> 0.13; remaining 12.345 and 87.655 of 100 kg -> 12.35 % and 87.66 %
    add_entry(empty, weight=12.345, ptype=1)
    add_entry(empty, weight=92.655, ptype=2)
    add_priced_exit(empty, weight=5, price=0.025, ptype=2)
    as_role(empty, "accountant")
    body = get(empty)
    assert body["total_sales"] == "0.13"
    rows = {r["potato_type"]["id"]: r for r in body["potato_types"]}
    assert rows[1]["percentage"] == "12.35" and rows[2]["percentage"] == "87.66"


def test_percentage_is_null_when_total_remaining_is_not_positive(empty):
    add_entry(empty, weight=100, ptype=1)
    add_priced_exit(empty, weight=100, price=1, ptype=1)  # nothing left
    as_role(empty, "accountant")
    (row,) = get(empty)["potato_types"]
    assert row["percentage"] is None and row["remaining_sacks"] == 0


def test_types_with_the_same_name_stay_apart(empty):
    from tests.test_exits import sql
    sql(empty, "UPDATE potato_type SET name='same' WHERE id IN (1, 2)")
    add_entry(empty, weight=100, ptype=1)
    add_entry(empty, weight=300, ptype=2)
    as_role(empty, "accountant")
    rows = {r["potato_type"]["id"]: r for r in get(empty)["potato_types"]}
    assert set(rows) == {1, 2} and rows[1]["remaining_weight"] == 100 and rows[2]["remaining_weight"] == 300


def test_overall_remaining_equals_the_stock_lookup(empty):
    add_entry(empty, weight=500, sacks=50, chamber=1)
    add_entry(empty, weight=250, sacks=25, chamber=2)
    add_awaiting_exit(empty, weight=100, sacks=10, chamber=2)
    as_role(empty, "accountant")
    (row,) = get(empty)["potato_types"]
    stock = [call(empty, "GET", f"/api/stock?seller_id=1&potato_type_id=1&chamber_number={c}").json() for c in (1, 2)]
    assert row["remaining_weight"] == sum(s["weight"] for s in stock)
    assert row["remaining_sacks"] == sum(s["sacks"] for s in stock)


def test_sales_and_average_round_half_up_when_the_float_sum_lands_just_below(empty):
    """39.073 + 18.072 is exactly 57.145, but the float sum is 57.144999999999996: it must still show 57.15."""
    add_priced_exit(empty, weight=1, price=39.073)
    add_priced_exit(empty, weight=1, price=18.072)
    as_role(empty, "accountant")
    body = get(empty)
    assert body["total_sales"] == "57.15"
    # 57.145 kg-price total over 2 kg = 28.5725 -> 28.57
    assert body["avg_price"] == "28.57"


def test_average_rounds_half_up_when_the_exact_quotient_is_x_xx5(empty):
    """Sales 57.145 over 1 kg priced weight (a 0.5 kg exit at 114.29 gives 57.145): average 57.15 exactly half-up."""
    add_priced_exit(empty, weight=0.5, price=39.073 * 2)  # total 39.073
    add_priced_exit(empty, weight=0.5, price=18.072 * 2)  # total 18.072
    as_role(empty, "accountant")
    body = get(empty)
    assert body["total_sales"] == "57.15" and body["avg_price"] == "57.15"
