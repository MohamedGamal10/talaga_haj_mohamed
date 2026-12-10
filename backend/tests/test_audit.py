"""Audit log: the recorder, login logging, and the Admin-only listing."""
from __future__ import annotations

import sqlite3

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.audit import record
from app.auth.deps import DbSession, active_user
from app.errors import AppError
from app.models import User
from tests.test_auth import ADMIN, CLERK, NEW_PASSWORD, db_of, login, post


@pytest.fixture
def client(client_for) -> TestClient:
    c = client_for("real_anonymized")

    @c.app.post("/api/_audited")
    def audited(db: DbSession, user: User = Depends(active_user), fail: bool = False):
        record(db, user, "create", "entry", 7, new={"weight": 12.5, "note": "ملاحظة"})
        if fail:
            raise AppError(422, "boom", "فشل")
        db.commit()
        return {"ok": True}

    return c


def admin_session(client: TestClient) -> None:
    assert login(client, ADMIN).status_code == 200
    r = post(client, "/api/auth/change-password", {"current_password": ADMIN["password"], "new_password": NEW_PASSWORD})
    assert r.status_code == 200


def rows(client: TestClient, sql: str = "SELECT action, record_type, record_id, user_id, old_values, new_values FROM audit_log"):
    con = sqlite3.connect(db_of(client))
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def test_successful_login_is_logged(client):
    login(client, CLERK)
    (action, rtype, _rid, uid, _old, new), = rows(client)
    assert (action, rtype) == ("login", "user") and uid is not None
    assert '"clerk"' in new


def test_failed_login_is_logged_for_known_and_unknown_users(client):
    assert login(client, {"username": "clerk", "password": "nope"}).status_code == 401
    assert login(client, {"username": "ghost", "password": "nope"}).status_code == 401
    got = rows(client)
    assert [r[0] for r in got] == ["login_failed", "login_failed"]
    assert got[0][3] is not None and got[1][3] is None
    assert '"ghost"' in got[1][5]
    assert "nope" not in str(got)


def test_a_failing_change_rolls_back_its_audit_line(client):
    login(client, CLERK)
    before = len(rows(client))
    assert post(client, "/api/_audited?fail=true").status_code == 422
    assert len(rows(client)) == before
    assert post(client, "/api/_audited").status_code == 200
    assert len(rows(client)) == before + 1


def list_log(client, **params):
    return client.get("/api/audit-log", params=params)


def test_admin_lists_with_json_values_returned_as_is(client):
    login(client, CLERK)
    post(client, "/api/_audited")
    admin_session(client)
    r = list_log(client, record_type="entry")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["new_values"] == {"weight": 12.5, "note": "ملاحظة"}
    assert item["old_values"] is None
    assert (item["action"], item["record_id"], item["username"]) == ("create", 7, "clerk")


def test_filters_and_paging(client):
    login(client, CLERK)
    post(client, "/api/_audited")
    admin_session(client)
    all_ = list_log(client).json()
    assert all_["total"] >= 3
    clerk_id = list_log(client, record_type="entry").json()["items"][0]["user_id"]
    assert {i["user_id"] for i in list_log(client, user_id=clerk_id).json()["items"]} == {clerk_id}
    page = list_log(client, page=2, page_size=2).json()
    assert page["page"] == 2 and len(page["items"]) == min(2, all_["total"] - 2)
    assert page["items"][0]["id"] != all_["items"][0]["id"]
    assert all_["items"][0]["id"] > all_["items"][-1]["id"]  # newest first
    assert list_log(client, date_from="2999-01-01").json()["total"] == 0
    assert list_log(client, date_to="2000-01-01").json()["total"] == 0
    today = all_["items"][0]["at"][:10]
    assert list_log(client, date_from=today, date_to=today).json()["total"] == all_["total"]


def test_clerk_gets_403_and_anonymous_401(client):
    assert list_log(client).status_code == 401
    login(client, CLERK)
    r = list_log(client)
    assert r.status_code == 403 and r.json()["code"] == "forbidden"
