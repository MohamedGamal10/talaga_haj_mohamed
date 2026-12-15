"""The shared filter contract every filtered report must meet (ticket #29; tickets #30 to #34 each add ONE row).

Add your report's row to DATE_FILTERED (if it takes date_from/date_to) and to ID_FILTERED (one row per id filter
it takes), nothing else. Rows are plain dict entries, one per report, e.g.

    DATE_FILTERED["seller"] = DateCase(path="/api/reports/seller", base={"seller_id": 1}, kind="entry",
                                       figure=lambda body: body["entry_stats"]["total_weight"])
    ID_FILTERED["seller:seller_id"] = IdCase(path="/api/reports/seller", base={}, param="seller_id",
                                             figures=lambda body: [body["entry_stats"]["total_weight"]],
                                             prices=lambda body: [])

`figure` reads the weight total the date filter acts on (entry weight for kind "entry", exit weight for "exit");
`figures` lists numbers that must all be 0 for an unknown id, `prices` the price figures that must be null.
The seeded data: Seller 1, Potato type 1, Buyer 1, Chamber 1; one row of weight 10 on each of three days
(2026-03-09, 2026-03-10, 2026-03-11) for both entries and priced exits (price 2)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pytest

from tests.reports_helpers import add_entry, add_priced_exit, as_role, seed_names

DAYS = ("2026-03-09", "2026-03-10", "2026-03-11")  # the middle one is the boundary under test


@dataclass(frozen=True)
class DateCase:
    path: str
    base: dict[str, Any]  # params that make the report apply (e.g. a required chamber_number)
    kind: str  # "entry" or "exit": which weight `figure` reads
    figure: Callable[[dict[str, Any]], float]


@dataclass(frozen=True)
class IdCase:
    path: str
    base: dict[str, Any]
    param: str  # the id filter under test: seller_id, buyer_id, potato_type_id, chamber_number
    figures: Callable[[dict[str, Any]], list[float]]  # all must be 0 for an unknown id
    prices: Callable[[dict[str, Any]], list[Any]]  # all must be None for an unknown id


DATE_FILTERED: dict[str, DateCase] = {}
ID_FILTERED: dict[str, IdCase] = {}

ID_FILTERED["potato-type:potato_type_id"] = IdCase(
    path="/api/reports/potato-type", base={}, param="potato_type_id",
    figures=lambda body: [body["total_entry_weight"], body["total_exit_weight"], body["remaining_weight"], len(body["potato_types"])],
    prices=lambda body: [])


ID_FILTERED["chamber:seller_id"] = IdCase(
    path="/api/reports/chamber", base={"chamber_number": 1}, param="seller_id",
    figures=lambda body: [body["total_entry_weight"], body["total_exit_weight"], body["awaiting_count"]],
    prices=lambda body: [])


DATE_FILTERED["seller:entry"] = DateCase(path="/api/reports/seller", base={"seller_id": 1}, kind="entry",
                                         figure=lambda body: body["entry_stats"]["total_weight"])
DATE_FILTERED["seller:exit"] = DateCase(path="/api/reports/seller", base={"seller_id": 1}, kind="exit",
                                        figure=lambda body: body["exit_stats"]["total_weight"])
ID_FILTERED["seller:seller_id"] = IdCase(
    path="/api/reports/seller", base={}, param="seller_id",
    figures=lambda body: [body["entry_stats"]["total_weight"], body["exit_stats"]["total_weight"],
                          float(body["exit_stats"]["total_sales"]), body["remaining"]["weight"]],
    prices=lambda body: [])


DATE_FILTERED["buyer"] = DateCase(path="/api/reports/buyer", base={}, kind="exit", figure=lambda body: body["total_weight"])
ID_FILTERED["buyer:buyer_id"] = IdCase(path="/api/reports/buyer", base={}, param="buyer_id",
                                       figures=lambda body: [body["total_weight"], body["total_sacks"], body["awaiting_count"]],
                                       prices=lambda body: [body["avg_price"]])
ID_FILTERED["buyer:seller_id"] = IdCase(path="/api/reports/buyer", base={}, param="seller_id",
                                        figures=lambda body: [body["total_weight"], body["total_sacks"], body["awaiting_count"]],
                                        prices=lambda body: [body["avg_price"]])

# --- date report (#32) -------------------------------------------------------------------------------
DATE_FILTERED["date:entries"] = DateCase(path="/api/reports/date", base={}, kind="entry",
                                         figure=lambda body: body["total_weight"])
DATE_FILTERED["date:exits"] = DateCase(path="/api/reports/date", base={"operation": "exits"}, kind="exit",
                                       figure=lambda body: body["total_weight"])


@pytest.fixture
def world(client_for):
    c = client_for("empty")
    seed_names(c)
    for day in DAYS:
        add_entry(c, weight=10, sacks=1, day=day)
        add_priced_exit(c, weight=10, price=2, sacks=1, day=day)
    as_role(c, "accountant")
    return c


def get(client, path: str, params: dict[str, Any]):
    r = client.get(path, params=params)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.skipif(not DATE_FILTERED, reason="no filtered report yet")
@pytest.mark.parametrize("name", sorted(DATE_FILTERED))
def test_date_to_is_inclusive_and_date_to_plus_one_is_out(world, name):
    case = DATE_FILTERED[name]
    on_boundary = get(world, case.path, {**case.base, "date_to": DAYS[1]})
    before_boundary = get(world, case.path, {**case.base, "date_to": DAYS[0]})
    assert case.figure(on_boundary) - case.figure(before_boundary) == 10  # the row on date_to is in
    assert case.figure(before_boundary) == 10  # the row on date_to + 1 is out


@pytest.mark.skipif(not DATE_FILTERED, reason="no filtered report yet")
@pytest.mark.parametrize("name", sorted(DATE_FILTERED))
def test_date_from_is_inclusive_and_the_day_before_is_out(world, name):
    case = DATE_FILTERED[name]
    on_boundary = get(world, case.path, {**case.base, "date_from": DAYS[1]})
    after_boundary = get(world, case.path, {**case.base, "date_from": DAYS[2]})
    assert case.figure(on_boundary) == 20  # the row on date_from is in, the day before is out
    assert case.figure(after_boundary) == 10


@pytest.mark.skipif(not ID_FILTERED, reason="no filtered report yet")
@pytest.mark.parametrize("name", sorted(ID_FILTERED))
def test_unknown_id_gives_200_with_zeros_and_null_prices(world, name):
    case = ID_FILTERED[name]
    body = get(world, case.path, {**case.base, case.param: 99999})
    assert all(v == 0 for v in case.figures(body)), body
    assert all(v is None for v in case.prices(body)), body


def test_contract_tables_only_name_known_kinds():
    assert all(c.kind in ("entry", "exit") for c in DATE_FILTERED.values())

