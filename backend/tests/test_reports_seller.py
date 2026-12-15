"""Seller report (ticket #30): roles, difference 2 (remaining is Stock up to date_to), invariants, awaiting exits."""
from __future__ import annotations

from decimal import Decimal

import pytest

from tests.reports_helpers import add_awaiting_exit, add_entry, add_priced_exit, as_role, seed_names

URL = "/api/reports/seller"


@pytest.fixture
def empty(client_for):
    c = client_for("empty")
    seed_names(c, sellers=2, types=2, buyers=1)
    return c


def get(client, **params):
    r = client.get(URL, params=params)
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


def test_figures_and_per_type_rows(empty):
    add_entry(empty, weight=1000, sacks=100, ptype=1, day="2026-03-01")
    add_entry(empty, weight=500, sacks=50, ptype=2, day="2026-03-02")
    add_entry(empty, weight=900, sacks=90, ptype=1, seller=2)  # another seller
    add_priced_exit(empty, weight=100, price=10, sacks=10, ptype=1, day="2026-03-05")
    add_priced_exit(empty, weight=50, price=4, sacks=5, ptype=1, day="2026-03-06")
    as_role(empty, "accountant")
    body = get(empty, seller_id=1)
    assert body["entry_stats"] == {"total_weight": 1500, "total_sacks": 150}
    assert body["exit_stats"] == {"total_weight": 150, "total_sacks": 15, "total_sales": "1200.00"}
    assert body["remaining"] == {"weight": 1350, "sacks": 135}
    assert (body["awaiting_count"], body["awaiting_weight"]) == (0, 0)
    rows = {r["potato_type"]["id"]: r for r in body["potato_types"]}
    assert rows[1] == {"potato_type": {"id": 1, "name": "potato_type 1"}, "entry_weight": 1000, "entry_sacks": 100,
                       "entry_operations": 1, "exit_weight": 150, "exit_sacks": 15, "exit_operations": 2,
                       "remaining_weight": 850, "remaining_sacks": 85}
    assert rows[2]["exit_operations"] == 0 and rows[2]["remaining_weight"] == 500


def test_awaiting_exits_count_in_weights_and_remaining_not_in_sales(empty):
    add_entry(empty, weight=1000, sacks=100)
    add_priced_exit(empty, weight=100, price=10, sacks=10)
    add_awaiting_exit(empty, weight=50, sacks=5)
    as_role(empty, "accountant")
    body = get(empty, seller_id=1)
    assert body["exit_stats"]["total_weight"] == 150 and Decimal(body["exit_stats"]["total_sales"]) == 1000
    assert body["remaining"] == {"weight": 850, "sacks": 85}
    assert (body["awaiting_count"], body["awaiting_weight"]) == (1, 50)


def test_remaining_is_stock_up_to_date_to_while_figures_use_the_range(empty):
    add_entry(empty, weight=1000, sacks=100, day="2026-03-01")
    add_priced_exit(empty, weight=100, price=1, sacks=10, day="2026-03-05")
    add_priced_exit(empty, weight=300, price=1, sacks=30, day="2026-03-20")  # after date_to
    add_entry(empty, weight=50, sacks=5, day="2026-03-25")  # after date_to
    as_role(empty, "accountant")
    body = get(empty, seller_id=1, date_from="2026-03-04", date_to="2026-03-10")
    assert body["entry_stats"]["total_weight"] == 0  # the entry is before date_from
    assert body["exit_stats"]["total_weight"] == 100
    assert body["remaining"] == {"weight": 900, "sacks": 90}  # 1000 - 100, nothing after 2026-03-10
    (row,) = body["potato_types"]
    assert row["entry_weight"] == 0 and row["exit_weight"] == 100 and row["remaining_weight"] == 900


def test_remaining_boundary_date_to_in_date_to_plus_one_out(empty):
    add_entry(empty, weight=100, day="2026-03-01")
    add_entry(empty, weight=10, day="2026-03-10")
    add_entry(empty, weight=1, day="2026-03-11")
    as_role(empty, "accountant")
    assert get(empty, seller_id=1, date_to="2026-03-10")["remaining"]["weight"] == 110
    assert get(empty, seller_id=1, date_to="2026-03-09")["remaining"]["weight"] == 100


def test_without_date_to_remaining_is_all_time_even_with_date_from(empty):
    add_entry(empty, weight=100, day="2026-03-01")
    add_entry(empty, weight=10, day="2026-03-10")
    as_role(empty, "accountant")
    body = get(empty, seller_id=1, date_from="2026-03-05")
    assert body["entry_stats"]["total_weight"] == 10 and body["remaining"]["weight"] == 110


def test_per_type_remaining_sums_to_headline(empty):
    add_entry(empty, weight=400, sacks=40, ptype=1, day="2026-03-01")
    add_entry(empty, weight=300, sacks=30, ptype=2, day="2026-03-02")
    add_priced_exit(empty, weight=120, price=1, sacks=12, ptype=1, day="2026-03-08")
    add_priced_exit(empty, weight=20, price=1, sacks=2, ptype=2, day="2026-03-30")
    as_role(empty, "accountant")
    for params in ({"seller_id": 1}, {"seller_id": 1, "date_to": "2026-03-10"},
                   {"seller_id": 1, "date_from": "2026-03-07", "date_to": "2026-03-10"}, {}):
        body = get(empty, **params)
        assert sum(r["remaining_weight"] for r in body["potato_types"]) == pytest.approx(body["remaining"]["weight"])
        assert sum(r["remaining_sacks"] for r in body["potato_types"]) == body["remaining"]["sacks"]


def test_type_with_stock_but_no_operation_in_range_still_has_a_row(empty):
    add_entry(empty, weight=400, ptype=1, day="2026-03-01")
    add_entry(empty, weight=300, ptype=2, day="2026-03-12")
    as_role(empty, "accountant")
    body = get(empty, seller_id=1, date_from="2026-03-10", date_to="2026-03-15")
    rows = {r["potato_type"]["id"]: r for r in body["potato_types"]}
    assert rows[1]["entry_operations"] == 0 and rows[1]["remaining_weight"] == 400
    assert rows[2]["entry_operations"] == 1 and rows[2]["remaining_weight"] == 300


def test_without_date_to_seller_type_remaining_equals_sum_of_stock_over_chambers(empty):
    add_entry(empty, weight=400, sacks=40, ptype=1, chamber=1)
    add_entry(empty, weight=250, sacks=25, ptype=1, chamber=2)
    add_priced_exit(empty, weight=90, price=1, sacks=9, ptype=1, chamber=2)
    add_entry(empty, weight=70, ptype=2, chamber=3)
    as_role(empty, "accountant")
    body = get(empty, seller_id=1)
    for row in body["potato_types"]:
        weight = sacks = 0
        for chamber in (1, 2, 3):
            r = empty.get("/api/stock", params={"seller_id": 1, "potato_type_id": row["potato_type"]["id"],
                                                "chamber_number": chamber}).json()
            weight, sacks = weight + r["weight"], sacks + r["sacks"]
        assert weight == pytest.approx(row["remaining_weight"]) and sacks == row["remaining_sacks"]


def test_same_named_types_stay_apart(empty):
    from tests.test_exits import sql
    sql(empty, "UPDATE potato_type SET name='same' WHERE id IN (1, 2)")
    add_entry(empty, weight=100, ptype=1)
    add_entry(empty, weight=300, ptype=2)
    as_role(empty, "accountant")
    rows = {r["potato_type"]["id"]: r for r in get(empty, seller_id=1)["potato_types"]}
    assert rows[1]["remaining_weight"] == 100 and rows[2]["remaining_weight"] == 300


def test_empty_gives_zeros_and_no_rows(empty):
    as_role(empty, "accountant")
    body = get(empty)
    assert body["potato_types"] == [] and body["remaining"] == {"weight": 0, "sacks": 0}
    assert body["exit_stats"]["total_sales"] == "0.00"


def test_date_from_never_changes_remaining(empty):
    """Remaining is Stock up to date_to: moving date_from (even past every entry) leaves it, headline and rows, alone."""
    add_entry(empty, weight=1000, sacks=100, day="2026-03-01")
    add_priced_exit(empty, weight=100, price=1, sacks=10, day="2026-03-05")
    as_role(empty, "accountant")
    reference = get(empty, seller_id=1, date_to="2026-03-10")
    for date_from in ("2026-01-01", "2026-03-05", "2026-03-10"):
        body = get(empty, seller_id=1, date_from=date_from, date_to="2026-03-10")
        assert body["remaining"] == reference["remaining"] == {"weight": 900, "sacks": 90}
        assert [r["remaining_weight"] for r in body["potato_types"]] == [900]
