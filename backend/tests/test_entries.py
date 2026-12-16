"""Entries through the API: role x action, validation, filters and paging, audit, quote round-trip."""
from __future__ import annotations

import json
import sqlite3

import pytest

from tests.helpers import call, login_as
from tests.test_auth import db_of


def sql(client, query, args=()):
    con = sqlite3.connect(db_of(client))
    try:
        return con.execute(query, args).fetchall()
    finally:
        con.close()


def body(**over):
    data = {"seller_id": 1, "potato_type_id": 1, "weight": 1500.5, "sacks_count": 150,
            "truck_number": "ن ع 9", "chamber_number": 3, "date": "2026-01-20", "notes": "ملاحظة"}
    data.update(over)
    return data


@pytest.fixture
def client(client_for):
    return client_for("edge_cases")


def test_requires_sign_in(client):
    assert client.get("/api/entries").status_code == 401


@pytest.mark.parametrize("role", ["admin", "accountant", "clerk"])
def test_create_sets_created_by_uuid_and_audit(client, role):
    uid = login_as(client, role)
    r = call(client, "POST", "/api/entries", body())
    assert r.status_code == 201, r.text
    out = r.json()
    assert out["created_by"] == uid and out["weight"] == 1500.5 and out["date"] == "2026-01-20"
    assert len(out["uuid"]) == 36 and out["source"] == "server" and out["updated_at"]
    audit = sql(client, "SELECT user_id, action, new_values FROM audit_log WHERE record_type='entry' AND record_id=?",
                (out["id"],))
    assert audit[0][:2] == (uid, "create") and json.loads(audit[0][2])["weight"] == 1500.5


@pytest.mark.parametrize("role,edit,delete", [("admin", 200, 204), ("accountant", 200, 403), ("clerk", 403, 403)])
def test_role_matrix_on_someone_elses_entry(client, role, edit, delete):
    login_as(client, role)
    assert call(client, "PUT", "/api/entries/1", body()).status_code == edit
    assert call(client, "DELETE", "/api/entries/1").status_code == delete


def test_clerk_edits_and_deletes_own_entry(client):
    login_as(client, "clerk")
    eid = call(client, "POST", "/api/entries", body()).json()["id"]
    r = call(client, "PUT", f"/api/entries/{eid}", body(weight=10))
    assert r.status_code == 200 and r.json()["weight"] == 10
    assert call(client, "DELETE", f"/api/entries/{eid}").status_code == 204
    assert sql(client, "SELECT count(*) FROM entry WHERE id=?", (eid,)) == [(0,)]
    rows = sql(client, "SELECT action FROM audit_log WHERE record_type='entry' AND record_id=? ORDER BY id", (eid,))
    assert [a for (a,) in rows] == ["create", "update", "delete"]


def test_update_audits_old_and_new(client):
    login_as(client, "accountant")
    assert call(client, "PUT", "/api/entries/1", body(weight=42)).status_code == 200
    old, new = sql(client, "SELECT old_values, new_values FROM audit_log WHERE record_type='entry' AND record_id=1")[0]
    assert json.loads(old)["weight"] == 5000.0 and json.loads(new)["weight"] == 42


@pytest.mark.parametrize("over", [{"weight": 0}, {"weight": -5}, {"sacks_count": 0}, {"sacks_count": -1},
                                  {"date": "2026-02-30"}, {"date": "x"}, {"chamber_number": 0}])
def test_invalid_input_is_422_arabic(client, over):
    login_as(client, "admin")
    r = call(client, "POST", "/api/entries", body(**over))
    assert r.status_code == 422 and r.json()["code"] == "validation_error"
    assert any("؀" <= ch <= "ۿ" for ch in r.json()["detail"])


def test_unknown_seller_is_422(client):
    login_as(client, "admin")
    assert call(client, "POST", "/api/entries", body(seller_id=999)).status_code == 422


def test_missing_entry_is_404(client):
    login_as(client, "admin")
    assert call(client, "PUT", "/api/entries/999", body()).status_code == 404
    assert call(client, "DELETE", "/api/entries/999").status_code == 404


def test_notes_with_quotes_round_trip(client):
    login_as(client, "clerk")
    note = "قال \"مرحبا\" و 'اقتباس' <b>x</b>"
    eid = call(client, "POST", "/api/entries", body(notes=note)).json()["id"]
    items = client.get("/api/entries?page_size=200").json()["items"]
    assert next(e for e in items if e["id"] == eid)["notes"] == note
    assert next(e for e in items if e["id"] == 2)["notes"] == "ملاحظة فيها \"علامات\" و 'اقتباس'"


def ids(client, query=""):
    r = client.get(f"/api/entries?{query}")
    assert r.status_code == 200, r.text
    return [e["id"] for e in r.json()["items"]]


def test_list_newest_first_with_paging(client):
    login_as(client, "clerk")
    assert ids(client, "page_size=200") == [5, 4, 3, 6, 7, 2, 1]
    r = client.get("/api/entries?page=2&page_size=3").json()
    assert (r["total"], r["page"], r["page_size"], [e["id"] for e in r["items"]]) == (7, 2, 3, [6, 7, 2])


def test_filters_on_edge_cases(client):
    login_as(client, "admin")
    assert ids(client, "date_from=2026-01-01&date_to=2026-01-31") == [4, 3, 6, 7, 2]  # end covers whole day
    assert ids(client, "date_from=2026-02-01") == [5]
    assert ids(client, "date_to=2025-12-31") == [1]
    assert ids(client, "seller_id=1") == [5, 7, 2, 1]
    assert ids(client, "potato_type_id=2") == [5, 4, 3]
    assert ids(client, "chamber_number=2") == [4, 3, 7]
    assert ids(client, "seller_id=1&chamber_number=2") == [7]


# --- Stock rule on entry changes (hardening 08) ---------------------------------------------------
def _place_with_exit(client, entry_weight=1000.0, sold=800.0, sacks=100, sold_sacks=10):
    """A fresh seller x type x chamber 77 holding one entry, with one exit sold from it."""
    login_as(client, "admin")
    e = call(client, "POST", "/api/entries", body(weight=entry_weight, sacks_count=sacks, chamber_number=77)).json()
    x = call(client, "POST", "/api/exits", {"buyer_id": 1, "seller_id": 1, "potato_type_id": 1, "weight": sold,
                                            "sacks_count": sold_sacks, "chamber_number": 77, "date": "2026-02-01",
                                            "price_per_unit": "5"})
    assert x.status_code == 201, x.text
    return e["id"]


def _put(client, eid, **over):
    return call(client, "PUT", f"/api/entries/{eid}", body(chamber_number=77, **over))


@pytest.mark.parametrize("role", ["clerk", "accountant", "admin"])
def test_lowering_entry_below_sold_is_refused(client, role):
    eid = _place_with_exit(client)
    if role == "clerk":
        login_as(client, "clerk")
        eid = call(client, "POST", "/api/entries", body(weight=1000, chamber_number=88)).json()["id"]
        call(client, "POST", "/api/exits", {"buyer_id": 1, "seller_id": 1, "potato_type_id": 1, "weight": 800,
                                            "sacks_count": 10, "chamber_number": 88, "date": "2026-02-01"})
        r = call(client, "PUT", f"/api/entries/{eid}", body(weight=500, chamber_number=88))
    else:
        login_as(client, role)
        r = _put(client, eid, weight=500)
    assert r.status_code == 409 and r.json()["code"] == "insufficient_stock"
    if role == "clerk":
        assert "available_weight" not in r.json() and "available_sacks" not in r.json()
    else:
        assert r.json()["available_weight"] == 200


def test_admin_override_lowers_entry_and_logs(client):
    eid = _place_with_exit(client)
    r = _put(client, eid, weight=500, override_stock=True)
    assert r.status_code == 200, r.text
    assert sql(client, "SELECT count(*) FROM audit_log WHERE action='stock_override' AND record_type='entry' AND record_id=?",
               (eid,))[0][0] == 1


def test_override_is_admin_only(client):
    eid = _place_with_exit(client)
    login_as(client, "accountant")
    assert _put(client, eid, weight=500, override_stock=True).status_code == 403


def test_moving_entry_is_checked_against_the_place_it_leaves(client):
    eid = _place_with_exit(client)
    login_as(client, "accountant")
    for over in ({"chamber_number": 78}, {"seller_id": 2}, {"potato_type_id": 2}):
        data = body(chamber_number=77) | over
        assert call(client, "PUT", f"/api/entries/{eid}", data).status_code == 409, over


def test_deleting_entry_that_exits_depend_on(client):
    eid = _place_with_exit(client)
    assert call(client, "DELETE", f"/api/entries/{eid}").status_code == 409
    assert call(client, "DELETE", f"/api/entries/{eid}?override_stock=true").status_code == 204
    assert sql(client, "SELECT count(*) FROM audit_log WHERE action='stock_override' AND record_id=?", (eid,))[0][0] == 1


def test_sacks_only_shortfall_warns(client):
    eid = _place_with_exit(client, sacks=100, sold_sacks=90)
    r = _put(client, eid, weight=900, sacks_count=50)
    assert r.status_code == 200 and r.json()["warnings"]


def test_changes_that_keep_stock_non_negative_work(client):
    eid = _place_with_exit(client)
    assert _put(client, eid, weight=900).json()["warnings"] == []
    assert _put(client, eid, weight=5000).status_code == 200
    assert _put(client, eid, weight=900, notes="x").status_code == 200


@pytest.mark.parametrize("role", ["admin", "accountant", "clerk"])
def test_get_one_entry_for_every_role_and_404_when_missing(client, role):
    login_as(client, role)
    made = call(client, "POST", "/api/entries", body()).json()
    got = client.get(f"/api/entries/{made['id']}")
    assert got.status_code == 200 and got.json() == made
    assert client.get("/api/entries/999999").status_code == 404
