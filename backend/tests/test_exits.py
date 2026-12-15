"""Exits for Admin and Accountant through the API: totals, stock check, override, edits, list, delete."""
from __future__ import annotations

import json
import sqlite3
from decimal import Decimal

import pytest

from tests.helpers import call, login_as
from tests.test_auth import db_of


def sql(client, query, args=()):
    con = sqlite3.connect(db_of(client))
    try:
        rows = con.execute(query, args).fetchall()
        con.commit()
        return rows
    finally:
        con.close()


def add_entry(client, seller, ptype, chamber, weight, sacks):
    sql(client, "INSERT INTO entry (seller_id, potato_type_id, weight, sacks_count, chamber_number, date, uuid)"
                " VALUES (?,?,?,?,?, '2026-03-01', lower(hex(randomblob(16))))",
        (seller, ptype, weight, sacks, chamber))


def body(**over):
    data = {"buyer_id": 1, "seller_id": 1, "potato_type_id": 1, "weight": 100, "price_per_unit": "10",
            "sacks_count": 10, "chamber_number": 1, "date": "2026-03-05", "notes": "ملاحظة"}
    data.update(over)
    return data


@pytest.fixture
def edge(client_for):
    return client_for("edge_cases")


@pytest.fixture
def real(client_for):
    return client_for("real_anonymized")


def test_requires_sign_in(edge):
    assert edge.get("/api/exits").status_code == 401
    assert edge.get("/api/stock").status_code == 401


@pytest.mark.parametrize("role,status", [("admin", 201), ("accountant", 201), ("clerk", 403)])
def test_create_role_matrix(edge, role, status):
    login_as(edge, role)
    assert call(edge, "POST", "/api/exits", body()).status_code == status


def test_total_is_weight_times_price_half_up_and_edit_recomputes(edge):
    login_as(edge, "accountant")
    r = call(edge, "POST", "/api/exits", body(weight=333.33, price_per_unit="7.77", sacks_count=1))
    assert r.status_code == 201, r.text
    out = r.json()
    assert Decimal(out["total_price"]) == Decimal("2589.97")
    assert Decimal(out["price_per_unit"]) == Decimal("7.77")
    assert sql(edge, 'SELECT price_per_unit, total_price FROM "exit" WHERE id=?', (out["id"],)) == [(7.77, 333.33 * 7.77)]
    assert out["review_status"] == "none"
    assert out["warnings"] == []
    r = call(edge, "PUT", f"/api/exits/{out['id']}", body(weight=100, price_per_unit="12.345", sacks_count=1))
    assert r.status_code == 200
    assert Decimal(r.json()["price_per_unit"]) == Decimal("12.35")  # stored as sent (12.345), shown half-up
    assert Decimal(r.json()["total_price"]) == Decimal("1234.50")
    assert Decimal(call(edge, "GET", f"/api/exits/{out['id']}").json()["total_price"]) == Decimal("1234.50")


def test_legacy_exit_total_is_shown_to_two_places(edge):
    login_as(edge, "admin")
    assert call(edge, "GET", "/api/exits/2").json()["total_price"] == "2589.97"  # stored 2589.9741


def test_created_by_and_audit_line(edge):
    uid = login_as(edge, "accountant")
    rid = call(edge, "POST", "/api/exits", body()).json()["id"]
    assert sql(edge, 'SELECT created_by, source, review_status FROM "exit" WHERE id=?', (rid,)) == [(uid, "server", "none")]
    lines = sql(edge, "SELECT action, user_id FROM audit_log WHERE record_type='exit' AND record_id=?", (rid,))
    assert lines == [("create", uid)]


@pytest.mark.parametrize("field,value", [("weight", 0), ("weight", -5), ("price_per_unit", "0"), ("price_per_unit", "-1"),
                                         ("sacks_count", 0), ("date", "2026-02-30"), ("chamber_number", 0)])
def test_validation(edge, field, value):
    login_as(edge, "admin")
    r = call(edge, "POST", "/api/exits", body(**{field: value}))
    assert r.status_code == 422 and r.json()["code"] == "validation_error"


def test_price_is_required_for_accountant(edge):
    login_as(edge, "accountant")
    data = body()
    del data["price_per_unit"]
    assert call(edge, "POST", "/api/exits", data).status_code == 422


def test_unknown_references_are_422(edge):
    login_as(edge, "admin")
    assert call(edge, "POST", "/api/exits", body(buyer_id=999)).status_code == 422


def test_oversell_is_409_with_figures(edge):
    login_as(edge, "accountant")
    # seller 2, type 2, chamber 2: 4000 kg / 400 sacks in, 4500 kg / 450 sacks already out
    r = call(edge, "POST", "/api/exits", body(seller_id=2, potato_type_id=2, chamber_number=2, weight=10))
    assert r.status_code == 409
    j = r.json()
    assert j["code"] == "insufficient_stock"
    assert j["available_weight"] == -500 and j["available_sacks"] == -50
    assert sql(edge, 'SELECT count(*) FROM "exit"') == [(7,)]


def test_admin_override_succeeds_and_is_audited(edge):
    uid = login_as(edge, "admin")
    r = call(edge, "POST", "/api/exits", body(seller_id=2, potato_type_id=2, chamber_number=2, weight=10, override_stock=True))
    assert r.status_code == 201
    lines = sql(edge, "SELECT user_id, new_values FROM audit_log WHERE action='stock_override' AND record_id=?", (r.json()["id"],))
    assert len(lines) == 1 and lines[0][0] == uid
    assert json.loads(lines[0][1])["available_weight"] == -500


def test_accountant_override_is_403(edge):
    login_as(edge, "accountant")
    r = call(edge, "POST", "/api/exits", body(override_stock=True))
    assert r.status_code == 403 and r.json()["code"] == "forbidden"


def test_sacks_above_stock_warns_but_succeeds(edge):
    add_entry(edge, 3, 5, 9, 1000, 10)
    login_as(edge, "accountant")
    r = call(edge, "POST", "/api/exits", body(seller_id=3, potato_type_id=5, chamber_number=9, weight=100, sacks_count=11))
    assert r.status_code == 201
    assert len(r.json()["warnings"]) == 1


def test_edit_ignores_own_old_amount_and_allows_exactly_used_up(edge):
    add_entry(edge, 3, 5, 9, 500, 50)
    login_as(edge, "accountant")
    k = dict(seller_id=3, potato_type_id=5, chamber_number=9, sacks_count=50)
    rid = call(edge, "POST", "/api/exits", body(weight=500, **k)).json()["id"]
    assert call(edge, "GET", "/api/stock?seller_id=3&potato_type_id=5&chamber_number=9").json() == {"weight": 0, "sacks": 0}
    r = call(edge, "PUT", f"/api/exits/{rid}", body(weight=500, notes="نفس الوزن", **k))
    assert r.status_code == 200 and r.json()["warnings"] == []
    r = call(edge, "PUT", f"/api/exits/{rid}", body(weight=500.5, **k))
    assert r.status_code == 409 and r.json()["available_weight"] == 500


def test_stock_lookup_matches_every_cell_of_the_pre_migration_data(real, tmp_path):
    """Every seller x type x chamber cell, summed straight from the legacy-shaped SQL before migration."""
    from tests.conftest import build_legacy_db

    con = sqlite3.connect(build_legacy_db(tmp_path / "pre.db", "real_anonymized"))
    try:
        cells = con.execute("""
            SELECT seller_id, potato_type_id, chamber_number FROM entry
            UNION SELECT seller_id, potato_type_id, chamber_number FROM "exit" """).fetchall()
        expected = {}
        for seller, ptype, chamber in cells:
            w_in, s_in = con.execute("SELECT COALESCE(SUM(weight),0), COALESCE(SUM(sacks_count),0) FROM entry WHERE"
                                     " seller_id=? AND potato_type_id=? AND chamber_number=?", (seller, ptype, chamber)).fetchone()
            w_out, s_out = con.execute('SELECT COALESCE(SUM(weight),0), COALESCE(SUM(sacks_count),0) FROM "exit" WHERE'
                                       " seller_id=? AND potato_type_id=? AND chamber_number=?", (seller, ptype, chamber)).fetchone()
            expected[(seller, ptype, chamber)] = (round(w_in - w_out, 4), s_in - s_out)
    finally:
        con.close()
    assert len(expected) >= 3 and expected[(1, 1, 1)] == (3600, 20) and expected[(2, 2, 3)] == (900, 3)  # golden figures
    login_as(real, "accountant")
    for (seller, ptype, chamber), (weight, sacks) in expected.items():
        got = call(real, "GET", f"/api/stock?seller_id={seller}&potato_type_id={ptype}&chamber_number={chamber}").json()
        assert (got["weight"], got["sacks"]) == (weight, sacks), (seller, ptype, chamber)
    assert call(real, "GET", "/api/stock?seller_id=1&potato_type_id=2&chamber_number=1").json() == {"weight": 0, "sacks": 0}


def test_stock_counts_exits_awaiting_review(edge):
    add_entry(edge, 3, 5, 9, 500, 50)
    sql(edge, 'INSERT INTO "exit" (buyer_id, seller_id, potato_type_id, weight, sacks_count, chamber_number, date, uuid, review_status)'
              " VALUES (1,3,5,200,20,9,'2026-03-02','u-await','awaiting')")
    new_id = sql(edge, "SELECT id FROM \"exit\" WHERE uuid='u-await'")[0][0]
    login_as(edge, "admin")
    q = "/api/stock?seller_id=3&potato_type_id=5&chamber_number=9"
    assert call(edge, "GET", q).json() == {"weight": 300, "sacks": 30}
    assert call(edge, "GET", f"{q}&exclude_exit_id={new_id}").json() == {"weight": 500, "sacks": 50}


def test_stock_of_a_cell_with_exits_but_no_entries_is_negative_and_isolated(edge):
    add_entry(edge, 3, 5, 8, 100, 10)  # same seller and type, other chamber: must not leak in
    sql(edge, 'INSERT INTO "exit" (buyer_id, seller_id, potato_type_id, weight, sacks_count, chamber_number, date, uuid, review_status)'
              " VALUES (1,3,5,40,4,9,'2026-03-02','u-noentry','none')")
    login_as(edge, "admin")
    assert call(edge, "GET", "/api/stock?seller_id=3&potato_type_id=5&chamber_number=9").json() == {"weight": -40, "sacks": -4}
    assert call(edge, "GET", "/api/stock?seller_id=3&potato_type_id=5&chamber_number=8").json() == {"weight": 100, "sacks": 10}


@pytest.mark.parametrize("role,status", [("admin", 200), ("accountant", 200), ("clerk", 403)])
def test_stock_lookup_roles(edge, role, status):
    login_as(edge, role)
    assert call(edge, "GET", "/api/stock?seller_id=1&potato_type_id=1&chamber_number=1").status_code == status


def test_list_newest_first_with_paging_and_filters(edge):
    login_as(edge, "accountant")
    j = call(edge, "GET", "/api/exits?page_size=3").json()
    assert j["total"] == 7 and j["page"] == 1 and j["page_size"] == 3
    assert [i["id"] for i in j["items"]] == [6, 4, 5]  # 2026-02-15, 02-10, 02-01
    assert j["items"][0]["buyer_name"] == "مشتري ب" and j["items"][0]["seller_name"] == "بائع أ"

    def ids(q):
        return sorted(i["id"] for i in call(edge, "GET", f"/api/exits?{q}").json()["items"])

    assert ids("buyer_id=2") == [2, 4, 6]
    assert ids("seller_id=4") == [4, 5]
    assert ids("potato_type_id=3") == [5]
    assert ids("chamber_number=5") == [5]
    assert ids("date_from=2026-01-31&date_to=2026-01-31") == [2, 7]
    assert ids("date_from=2026-02-01") == [4, 5, 6]


def test_delete_roles_and_audit(edge):
    login_as(edge, "accountant")
    assert call(edge, "DELETE", "/api/exits/1").status_code == 403
    uid = login_as(edge, "admin")
    assert call(edge, "DELETE", "/api/exits/1").status_code == 204
    assert call(edge, "GET", "/api/exits/1").status_code == 404
    assert call(edge, "DELETE", "/api/exits/1").status_code == 404
    assert sql(edge, "SELECT action, user_id FROM audit_log WHERE record_type='exit' AND record_id=1") == [("delete", uid)]


@pytest.mark.parametrize("role,status", [("accountant", 200), ("admin", 200), ("clerk", 403)])
def test_edit_roles(edge, role, status):
    login_as(edge, role)
    assert call(edge, "PUT", "/api/exits/1", body()).status_code == status


def test_edit_missing_is_404_and_edit_audits_old_and_new(edge):
    login_as(edge, "accountant")
    assert call(edge, "PUT", "/api/exits/999", body()).status_code == 404
    assert call(edge, "PUT", "/api/exits/1", body(weight=50)).status_code == 200
    old, new = sql(edge, "SELECT old_values, new_values FROM audit_log WHERE action='update' AND record_id=1")[0]
    assert json.loads(old)["weight"] == 1000 and json.loads(new)["weight"] == 50
