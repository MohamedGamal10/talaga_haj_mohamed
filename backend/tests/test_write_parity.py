"""Write-rule parity: every write the legacy app was recorded doing (parity/golden/edge_cases.json,
"writes") is replayed against the API on the same fixture.

Cases the legacy app accepted and we accept: the stored row must hold the same values (the total is
stored raw, exactly as legacy stored it; only the API output is rounded to 2 places).
Cases the legacy app rejected: the API rejects them too.
Deliberate differences: one named test each, and each is listed in REWRITE_PLAN.md."""
from __future__ import annotations

import json
import sqlite3

import pytest

from tests.conftest import PARITY
from tests.helpers import call, login_as
from tests.test_auth import db_of

GOLDEN = {w["name"]: w for w in json.loads((PARITY / "golden" / "edge_cases.json").read_text(encoding="utf-8"))["writes"]}

MATCHING = ["add entry", "add exit (total = weight x price, stored as float)", "edit exit recomputes total"]
REJECTED_BY_BOTH = ["legacy rejects weight 0 (DataRequired treats 0 as empty)", "legacy rejects 0 sacks on an entry"]
DIFFERENCES = ["legacy accepts a negative weight", "legacy accepts a negative price",
               "legacy accepts an exit larger than stock"]


def row(client, table, row_id):
    con = sqlite3.connect(db_of(client))
    con.row_factory = sqlite3.Row
    try:
        r = con.execute(f'SELECT * FROM "{table}" WHERE id=?', (row_id,)).fetchone()
        return dict(r) if r else None
    finally:
        con.close()


def count(client, table):
    con = sqlite3.connect(db_of(client))
    try:
        return con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    finally:
        con.close()


def to_body(form: dict) -> dict:
    """A legacy form post as the API's JSON body."""
    out = {"seller_id": int(form["seller"]), "potato_type_id": int(form["potato_type"]),
           "weight": float(form["weight"]), "sacks_count": int(form["sacks_count"]),
           "chamber_number": int(form["chamber_number"]), "date": form["date"], "notes": form["notes"]}
    if "buyer" in form:
        out.update(buyer_id=int(form["buyer"]), price_per_unit=form["price_per_unit"])
    else:
        out["truck_number"] = form["truck_number"]
    return out


def same_stored_values(api_row: dict, legacy_row: dict):
    for key, legacy in legacy_row.items():
        if key == "id":
            continue
        if key == "date":
            assert api_row[key][:10] == legacy[:10], key
        else:
            assert api_row[key] == legacy, key


@pytest.fixture
def edge(client_for):
    return client_for("edge_cases")


def test_every_golden_write_is_classified():
    assert set(GOLDEN) == set(MATCHING + REJECTED_BY_BOTH + DIFFERENCES)


def test_matching_cases_store_the_same_values(edge):
    login_as(edge, "accountant")
    entry, exit_, edit = (GOLDEN[n] for n in MATCHING)

    r = call(edge, "POST", "/api/entries", to_body(entry["form"]))
    assert r.status_code == 201, r.text
    assert r.json()["id"] == entry["created_row"]["id"]
    same_stored_values(row(edge, "entry", r.json()["id"]), entry["created_row"])

    r = call(edge, "POST", "/api/exits", to_body(exit_["form"]))
    assert r.status_code == 201, r.text
    exit_id = r.json()["id"]
    assert exit_id == exit_["created_row"]["id"]
    same_stored_values(row(edge, "exit", exit_id), exit_["created_row"])

    r = call(edge, "PUT", f"/api/exits/{exit_id}", to_body(edit["form"]))
    assert r.status_code == 200, r.text
    same_stored_values(row(edge, "exit", exit_id), edit["row_after"])  # total recomputed 10 x 2.5 = 25


@pytest.mark.parametrize("name", REJECTED_BY_BOTH)
def test_rejected_by_legacy_is_rejected_here(edge, name):
    login_as(edge, "admin")
    case = GOLDEN[name]
    assert case["rows_added"] == 0
    table = "exit" if case["url"] == "/exits" else "entry"
    before = count(edge, table)
    r = call(edge, "POST", "/api" + case["url"], to_body(case["form"]))
    assert r.status_code == 422
    assert count(edge, table) == before


def replay_difference(client, name):
    case = GOLDEN[name]
    assert case["rows_added"] == 1  # legacy accepted it
    before = count(client, "exit")
    return call(client, "POST", "/api/exits", to_body(case["form"])), before


def test_deliberate_difference_negative_weight_is_rejected(edge):
    login_as(edge, "accountant")
    r, before = replay_difference(edge, "legacy accepts a negative weight")
    assert r.status_code == 422 and r.json()["code"] == "validation_error"
    assert count(edge, "exit") == before


def test_deliberate_difference_negative_price_is_rejected(edge):
    login_as(edge, "accountant")
    r, before = replay_difference(edge, "legacy accepts a negative price")
    assert r.status_code == 422 and r.json()["code"] == "validation_error"
    assert count(edge, "exit") == before


def test_deliberate_difference_overselling_is_blocked(edge):
    login_as(edge, "accountant")
    r, before = replay_difference(edge, "legacy accepts an exit larger than stock")
    assert r.status_code == 409
    assert count(edge, "exit") == before


def test_money_is_stored_raw_and_shown_to_two_places(edge):
    """Not a difference in storage: legacy stores 2589.9741 and so do we; only the API output is rounded."""
    login_as(edge, "accountant")
    case = GOLDEN["add exit (total = weight x price, stored as float)"]
    assert case["created_row"]["total_price"] == 2589.9741
    r = call(edge, "POST", "/api/exits", to_body(case["form"]))
    assert r.json()["total_price"] == "2589.97"
    assert row(edge, "exit", r.json()["id"])["total_price"] == 2589.9741


def test_deliberate_difference_negative_chamber_is_rejected(edge):
    """Legacy accepted any integer chamber, even negative; the API requires chamber > 0."""
    login_as(edge, "accountant")
    before = count(edge, "exit")
    assert call(edge, "POST", "/api/exits", {**to_body(GOLDEN["add exit (total = weight x price, stored as float)"]["form"]),
                                             "chamber_number": -1}).status_code == 422
    assert call(edge, "POST", "/api/entries", {"seller_id": 1, "potato_type_id": 1, "weight": 5, "sacks_count": 1,
                                               "chamber_number": -1, "date": "2026-03-01"}).status_code == 422
    assert count(edge, "exit") == before
