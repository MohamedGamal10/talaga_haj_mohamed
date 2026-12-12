"""Users management (Admin only) through the API."""
from __future__ import annotations

import json
import sqlite3

import pytest

from tests.helpers import call, login_as
from tests.test_auth import db_of


@pytest.fixture
def client(client_for):
    return client_for("real_anonymized")


def sql(client, query, args=()):
    con = sqlite3.connect(db_of(client))
    try:
        rows = con.execute(query, args).fetchall()
        con.commit()
        return rows
    finally:
        con.close()


def new_user(client, username="sara", role="accountant", **extra):
    body = {"full_name": "سارة", "username": username, "role": role, "password": "first-password-1", **extra}
    return call(client, "POST", "/api/users", body)


def second_client(client):
    other = client.__class__(client.app, base_url=str(client.base_url))
    other.get("/api/auth/csrf")
    return other


def test_requires_sign_in(client):
    assert client.get("/api/users").status_code == 401


@pytest.mark.parametrize("role", ["accountant", "clerk"])
def test_other_roles_get_403_everywhere(client, role):
    login_as(client, role)
    for method, path, body in [
        ("GET", "/api/users", None),
        ("POST", "/api/users", {"full_name": "x", "username": "x", "role": "clerk", "password": "12345678"}),
        ("PUT", "/api/users/1", {"full_name": "x", "username": "x", "role": "clerk"}),
        ("POST", "/api/users/1/reset-password", {"new_password": "12345678"}),
        ("DELETE", "/api/users/1", None),
    ]:
        r = call(client, method, path, body)
        assert r.status_code == 403, (method, path)
        assert r.json()["code"] == "forbidden"


def test_admin_lists_users_without_hashes(client):
    login_as(client, "admin")
    r = client.get("/api/users")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == len(data["items"]) >= 3
    assert "password" not in r.text.replace("must_change_password", "") and "argon2" not in r.text
    assert {"id", "full_name", "username", "role", "must_change_password"} <= set(data["items"][0])


def test_admin_creates_edits_deletes(client):
    login_as(client, "admin")
    created = new_user(client)
    assert created.status_code == 201
    user = created.json()
    assert user["role"] == "accountant" and user["must_change_password"] is True
    assert "argon2" not in created.text and "first-password-1" not in created.text
    edited = call(client, "PUT", f"/api/users/{user['id']}",
                  {"full_name": "سارة علي", "username": "sara2", "role": "clerk"})
    assert edited.status_code == 200
    assert edited.json()["username"] == "sara2" and edited.json()["role"] == "clerk"
    assert call(client, "DELETE", f"/api/users/{user['id']}").status_code == 204
    assert sql(client, "select count(*) from users where username='sara2'") == [(0,)]


def test_new_user_can_sign_in_but_must_change_password(client):
    login_as(client, "admin")
    new_user(client)
    other = second_client(client)
    r = call(other, "POST", "/api/auth/login", {"username": "sara", "password": "first-password-1"})
    assert r.status_code == 200 and r.json()["user"]["must_change_password"] is True


def test_duplicate_username_is_409_in_arabic(client):
    login_as(client, "admin")
    assert new_user(client).status_code == 201
    dup = new_user(client)
    assert dup.status_code == 409 and dup.json()["code"] == "username_taken"
    assert "اسم المستخدم" in dup.json()["detail"]
    other = new_user(client, username="omar").json()
    r = call(client, "PUT", f"/api/users/{other['id']}", {"full_name": "x", "username": "sara", "role": "clerk"})
    assert r.status_code == 409 and r.json()["code"] == "username_taken"


def test_validation(client):
    login_as(client, "admin")
    assert new_user(client, username="  ").status_code == 422
    assert new_user(client, full_name=" ").status_code == 422
    assert new_user(client, role="viewer").status_code == 422
    short = new_user(client, password="short")
    assert short.status_code == 422 and short.json()["code"] == "validation_error"


def test_last_admin_cannot_be_deleted_or_demoted(client):
    me = login_as(client, "admin")
    for (uid,) in sql(client, "select id from users where role='admin' and id != ?", (me,)):
        sql(client, "update users set role='clerk' where id=?", (uid,))
    r = call(client, "DELETE", f"/api/users/{me}")
    assert r.status_code == 409 and r.json()["code"] == "last_admin"
    r = call(client, "PUT", f"/api/users/{me}", {"full_name": "x", "username": "test-admin", "role": "accountant"})
    assert r.status_code == 409 and r.json()["code"] == "last_admin"
    assert sql(client, "select role from users where id=?", (me,)) == [("admin",)]


def test_admin_can_be_deleted_or_demoted_when_another_exists(client):
    login_as(client, "admin")
    second = new_user(client, username="boss", role="admin").json()
    r = call(client, "PUT", f"/api/users/{second['id']}",
             {"full_name": "x", "username": "boss", "role": "clerk"})
    assert r.status_code == 200
    third = new_user(client, username="boss2", role="admin").json()
    assert call(client, "DELETE", f"/api/users/{third['id']}").status_code == 204


@pytest.mark.parametrize("table", ["entry", "exit"])
def test_user_with_records_cannot_be_deleted(client, table):
    login_as(client, "admin")
    uid = new_user(client).json()["id"]
    first = sql(client, f'select id from "{table}" limit 1')
    assert first, f"fixture has no {table} rows"
    sql(client, f'update "{table}" set created_by=? where id=?', (uid, first[0][0]))
    r = call(client, "DELETE", f"/api/users/{uid}")
    assert r.status_code == 409 and r.json()["code"] == "in_use"
    assert sql(client, "select count(*) from users where id=?", (uid,)) == [(1,)]


def test_user_with_audit_lines_is_409_not_500(client):
    login_as(client, "admin")
    uid = new_user(client).json()["id"]
    sql(client, "insert into audit_log(at,user_id,action,record_type) values (datetime('now'),?, 'create','seller')",
        (uid,))
    r = call(client, "DELETE", f"/api/users/{uid}")
    assert r.status_code == 409 and r.json()["code"] == "in_use"
    assert "نشاطاً مسجلاً" in r.json()["detail"]  # deliberate rule: recorded activity keeps the user


def test_missing_user_is_404(client):
    login_as(client, "admin")
    assert call(client, "DELETE", "/api/users/999999").status_code == 404
    assert call(client, "POST", "/api/users/999999/reset-password", {"new_password": "12345678"}).status_code == 404
    body = {"full_name": "x", "username": "x", "role": "clerk"}
    assert call(client, "PUT", "/api/users/999999", body).status_code == 404


def test_reset_password_forces_change_at_next_login(client):
    login_as(client, "admin")
    uid = new_user(client, username="sara").json()["id"]
    sql(client, "update users set must_change_password=0 where id=?", (uid,))
    r = call(client, "POST", f"/api/users/{uid}/reset-password", {"new_password": "brand-new-pass-9"})
    assert r.status_code == 204
    assert sql(client, "select must_change_password from users where id=?", (uid,)) == [(1,)]
    other = second_client(client)
    assert call(other, "POST", "/api/auth/login", {"username": "sara", "password": "first-password-1"}).status_code == 401
    ok = call(other, "POST", "/api/auth/login", {"username": "sara", "password": "brand-new-pass-9"})
    assert ok.status_code == 200 and ok.json()["user"]["must_change_password"] is True


def test_reset_password_too_short_is_422(client):
    login_as(client, "admin")
    uid = new_user(client).json()["id"]
    assert call(client, "POST", f"/api/users/{uid}/reset-password", {"new_password": "abc"}).status_code == 422


def test_changes_are_audited_without_password_hashes(client):
    login_as(client, "admin")
    uid = new_user(client).json()["id"]
    call(client, "PUT", f"/api/users/{uid}", {"full_name": "سارة", "username": "sara", "role": "clerk"})
    call(client, "POST", f"/api/users/{uid}/reset-password", {"new_password": "brand-new-pass-9"})
    call(client, "DELETE", f"/api/users/{uid}")
    rows = sql(client, "select action, record_id, old_values, new_values from audit_log "
                       "where record_type='user' and action != 'login' order by id")
    assert [r[0] for r in rows] == ["create", "update", "reset_password", "delete"]
    assert all(r[1] == uid for r in rows)
    blob = json.dumps(rows, ensure_ascii=False)
    for secret in ("argon2", "password_hash", "brand-new-pass-9", "first-password-1"):
        assert secret not in blob
    assert json.loads(rows[1][2])["role"] == "accountant" and json.loads(rows[1][3])["role"] == "clerk"


def test_a_case_variant_of_a_username_is_taken(client):
    login_as(client, "admin")
    new_user(client, username="Boss")
    r = new_user(client, username="bOSS")
    assert r.status_code == 409 and r.json()["code"] == "username_taken"
    other = new_user(client, username="someone").json()
    r = call(client, "PUT", f"/api/users/{other['id']}", {"full_name": "x", "username": "BOSS", "role": "clerk"})
    assert r.status_code == 409 and r.json()["code"] == "username_taken"
    r = call(client, "PUT", f"/api/users/{other['id']}", {"full_name": "x", "username": "SomeOne", "role": "clerk"})
    assert r.status_code == 200  # a user may change the case of their own name


def test_a_user_with_only_failed_sign_ins_can_be_deleted(client):
    login_as(client, "admin")
    uid = new_user(client, username="target").json()["id"]
    login_c = client.__class__(client.app)
    call(login_c, "POST", "/api/auth/login", {"username": "target", "password": "wrong-password-1"})
    assert sql(client, "select count(*) from audit_log where new_values like '%target%' and action='login_failed'") == [(1,)]
    assert call(client, "DELETE", f"/api/users/{uid}").status_code == 204
