"""Sellers, Buyers and Potato types through the API: role x action, validation, delete guard, audit."""
from __future__ import annotations

import json
import sqlite3

import pytest

from tests.helpers import call, login_as
from tests.test_auth import db_of

RESOURCES = ["sellers", "buyers", "potato-types"]
RECORD_TYPE = {"sellers": "seller", "buyers": "buyer", "potato-types": "potato_type"}
TABLE = RECORD_TYPE
IN_USE_COLUMN = {"sellers": "seller_id", "buyers": "buyer_id", "potato-types": "potato_type_id"}


def sql(client, query, args=()):
    con = sqlite3.connect(db_of(client))
    try:
        return con.execute(query, args).fetchall()
    finally:
        con.close()


def body(res, name="اسم جديد"):
    return {"name": name} if res == "potato-types" else {"name": name, "phone": "0100"}


@pytest.fixture
def client(client_for):
    return client_for("real_anonymized")


def test_requires_sign_in(client):
    assert client.get("/api/sellers").status_code == 401


@pytest.mark.parametrize("res", RESOURCES)
@pytest.mark.parametrize("role,can_change", [("admin", True), ("accountant", True), ("clerk", False)])
def test_role_matrix(client, res, role, can_change):
    login_as(client, role)
    assert client.get(f"/api/{res}").status_code == 200
    created = call(client, "POST", f"/api/{res}", body(res))
    assert created.status_code == 201
    rid = created.json()["id"]
    edit = call(client, "PUT", f"/api/{res}/{rid}", body(res, "اسم معدل"))
    delete = call(client, "DELETE", f"/api/{res}/{rid}")
    if can_change:
        assert edit.status_code == 200 and edit.json()["name"] == "اسم معدل"
        assert delete.status_code == 204
    else:
        assert edit.status_code == 403 and delete.status_code == 403
        assert edit.json()["code"] == "forbidden"


@pytest.mark.parametrize("res", RESOURCES)
def test_blank_name_is_422_in_arabic(client, res):
    login_as(client, "admin")
    for name in ("", "   "):
        r = call(client, "POST", f"/api/{res}", body(res, name))
        assert r.status_code == 422
        assert r.json()["detail"] == "الاسم مطلوب"
    rid = call(client, "POST", f"/api/{res}", body(res)).json()["id"]
    assert call(client, "PUT", f"/api/{res}/{rid}", body(res, " ")).status_code == 422


@pytest.mark.parametrize("res", RESOURCES)
def test_name_is_trimmed(client, res):
    login_as(client, "admin")
    r = call(client, "POST", f"/api/{res}", body(res, "  احمد  "))
    assert r.json()["name"] == "احمد"


@pytest.mark.parametrize("res", RESOURCES)
def test_delete_in_use_is_409_and_unused_is_deleted(client, res):
    login_as(client, "admin")
    col = IN_USE_COLUMN[res]
    used_id = sql(client, f'SELECT {col} FROM "exit"')[0][0]
    r = call(client, "DELETE", f"/api/{res}/{used_id}")
    assert r.status_code == 409 and r.json()["code"] == "in_use"
    assert "مستخدم" in r.json()["detail"]
    assert sql(client, f"SELECT 1 FROM {TABLE[res]} WHERE id=?", (used_id,))
    fresh = call(client, "POST", f"/api/{res}", body(res)).json()["id"]
    assert call(client, "DELETE", f"/api/{res}/{fresh}").status_code == 204
    assert not sql(client, f"SELECT 1 FROM {TABLE[res]} WHERE id=?", (fresh,))
    assert call(client, "DELETE", f"/api/{res}/{fresh}").status_code == 404


def test_list_is_paginated(client):
    login_as(client, "accountant")
    total = len(sql(client, "SELECT id FROM seller"))
    r = client.get("/api/sellers", params={"page": 1, "page_size": 1}).json()
    assert r["total"] == total and len(r["items"]) == 1 and r["page_size"] == 1
    if total > 1:
        second = client.get("/api/sellers", params={"page": 2, "page_size": 1}).json()["items"]
        assert second and second[0]["id"] != r["items"][0]["id"]
    assert client.get("/api/sellers", params={"page_size": 1000}).status_code == 422


def test_seller_with_null_phone_lists_and_edits(client_for):
    client = client_for("edge_cases")
    login_as(client, "accountant")
    items = client.get("/api/sellers", params={"page_size": 200}).json()["items"]
    nulls = [s for s in items if s["phone"] is None]
    assert nulls
    sid = nulls[0]["id"]
    r = call(client, "PUT", f"/api/sellers/{sid}", {"name": nulls[0]["name"]})
    assert r.status_code == 200 and r.json()["phone"] is None
    r = call(client, "PUT", f"/api/sellers/{sid}", {"name": "س", "phone": " 0111 "})
    assert r.json()["phone"] == "0111"


@pytest.mark.parametrize("res", RESOURCES)
def test_changes_are_audited_with_old_and_new(client, res):
    uid = login_as(client, "accountant")
    rid = call(client, "POST", f"/api/{res}", body(res, "أ")).json()["id"]
    call(client, "PUT", f"/api/{res}/{rid}", body(res, "ب"))
    call(client, "DELETE", f"/api/{res}/{rid}")
    rows = sql(client, "SELECT action, record_type, record_id, user_id, old_values, new_values FROM audit_log "
                       "WHERE record_type=? ORDER BY id", (RECORD_TYPE[res],))
    assert [r[0] for r in rows] == ["create", "update", "delete"]
    assert all(r[2] == rid and r[3] == uid for r in rows)
    old_new = [(json.loads(o) if o else None, json.loads(n) if n else None) for *_, o, n in rows]
    assert old_new[0][0] is None and old_new[0][1]["name"] == "أ"
    assert old_new[1][0]["name"] == "أ" and old_new[1][1]["name"] == "ب"
    assert old_new[2][0]["name"] == "ب" and old_new[2][1] is None


def test_refused_requests_are_not_audited(client):
    login_as(client, "clerk")
    call(client, "POST", "/api/sellers", {"name": ""})
    call(client, "DELETE", "/api/sellers/1")
    assert not sql(client, "SELECT 1 FROM audit_log WHERE record_type='seller'")
