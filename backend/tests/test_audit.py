"""Audit log: the recorder, login logging, and the Admin-only listing."""
from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.helpers import call, login_as
from tests.test_auth import ADMIN, CLERK, NEW_PASSWORD, db_of, login, post, with_argon2_users


@pytest.fixture
def client(client_for) -> TestClient:
    return with_argon2_users(client_for("real_anonymized"))


def add_entry(client, notes="ملاحظة"):
    r = call(client, "POST", "/api/entries", {"seller_id": 1, "potato_type_id": 1, "weight": 12.5, "sacks_count": 1,
                                               "chamber_number": 1, "date": "2026-03-01", "notes": notes})
    assert r.status_code == 201, r.text
    return r.json()["id"]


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


def test_failed_login_is_logged_without_a_user_and_with_the_attempted_name(client):
    assert login(client, {"username": "clerk", "password": "nope"}).status_code == 401
    assert login(client, {"username": "ghost", "password": "nope"}).status_code == 401
    got = rows(client)
    assert [r[0] for r in got] == ["login_failed", "login_failed"]
    assert got[0][3] is None and got[1][3] is None and got[0][2] is None
    assert '"clerk"' in got[0][5] and '"ghost"' in got[1][5]
    assert "nope" not in str(got)


def test_a_failing_change_rolls_back_its_audit_line_and_the_change(client, monkeypatch):
    login_as(client, "admin")
    before_log, before_entries = len(rows(client)), len(rows(client, "SELECT id FROM entry"))
    real_commit = Session.commit

    def failing_commit(self):
        raise RuntimeError("disk full")

    monkeypatch.setattr(Session, "commit", failing_commit)
    with pytest.raises(RuntimeError):
        add_entry(client)
    monkeypatch.setattr(Session, "commit", real_commit)
    assert len(rows(client)) == before_log
    assert len(rows(client, "SELECT id FROM entry")) == before_entries
    add_entry(client)
    assert len(rows(client)) == before_log + 1
    assert len(rows(client, "SELECT id FROM entry")) == before_entries + 1


def list_log(client, **params):
    return client.get("/api/audit-log", params=params)


def test_admin_lists_with_json_values_returned_as_is(client):
    login_as(client, "clerk")
    entry_id = add_entry(client)
    admin_session(client)
    r = list_log(client, record_type="entry")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["new_values"]["weight"] == 12.5 and item["new_values"]["notes"] == "ملاحظة"
    assert item["old_values"] is None
    assert (item["action"], item["record_id"], item["username"]) == ("create", entry_id, "test-clerk")


def test_filters_and_paging(client):
    login_as(client, "clerk")
    add_entry(client)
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
