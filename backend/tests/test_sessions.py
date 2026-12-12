"""Server-side sessions (ADR 0003), seen through the HTTP API. Fixtures and helpers come from test_auth."""
from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from tests.helpers import call
from tests.test_auth import (ADMIN, CLERK, NEW_PASSWORD, Clock, clock, client, db_of, legacy_client, login, post,  # noqa: F401
                             token)


def second_device(client: TestClient, creds: dict = CLERK) -> TestClient:
    other = TestClient(client.app)
    assert login(other, creds).status_code == 200
    return other


def sql(client: TestClient, query: str, args: tuple = ()):
    con = sqlite3.connect(db_of(client))
    try:
        return con.execute(query, args).fetchall()
    finally:
        con.close()


def test_signing_out_on_one_device_leaves_the_other_signed_in(client):
    login(client)
    phone = second_device(client)
    assert post(client, "/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert phone.get("/api/auth/me").status_code == 200


def test_a_cookie_copied_before_sign_out_is_refused_afterwards(client):
    login(client)
    copy = TestClient(client.app)
    copy.cookies.set("session", client.cookies["session"])
    assert copy.get("/api/auth/me").status_code == 200
    post(client, "/api/auth/logout")
    assert copy.get("/api/auth/me").status_code == 401


def test_changing_the_password_ends_other_sessions_and_keeps_this_one(client):
    login(client)
    phone = second_device(client)
    r = post(client, "/api/auth/change-password", {"current_password": CLERK["password"], "new_password": NEW_PASSWORD})
    assert r.status_code == 200
    assert phone.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me").status_code == 200


def test_an_admin_reset_ends_every_session_of_that_user(client):
    login(client)
    phone = second_device(client)
    admin = TestClient(client.app)
    login(admin, ADMIN)
    post(admin, "/api/auth/change-password", {"current_password": ADMIN["password"], "new_password": NEW_PASSWORD})
    clerk_id = sql(client, "SELECT id FROM users WHERE username='clerk'")[0][0]
    r = call(admin, "POST", f"/api/users/{clerk_id}/reset-password", {"new_password": "another-password-1"})
    assert r.status_code == 204
    assert client.get("/api/auth/me").status_code == 401
    assert phone.get("/api/auth/me").status_code == 401
    assert admin.get("/api/auth/me").status_code == 200


def test_sign_in_removes_old_ended_and_expired_sessions(client, clock):
    login(client)
    post(client, "/api/auth/logout")  # an ended one
    login(client, remember_me=False)  # will expire
    clock.now += 2 * 24 * 3600  # both are now old
    other = TestClient(client.app)
    login(other, ADMIN)  # someone else signs in: expired sessions older than a day of everyone go
    assert len(sql(client, "SELECT id FROM user_session")) == 1
    login(client)  # the clerk signs in again: only the new session is left for them
    assert len(sql(client, "SELECT id FROM user_session")) == 2


def test_last_seen_is_written_at_most_every_five_minutes(client, clock):
    login(client)
    first = sql(client, "SELECT last_seen_at FROM user_session")[0][0]
    clock.now += 4 * 60
    client.get("/api/auth/me")
    assert sql(client, "SELECT last_seen_at FROM user_session")[0][0] == first
    clock.now += 2 * 60
    client.get("/api/auth/me")
    assert sql(client, "SELECT last_seen_at FROM user_session")[0][0] != first


def test_password_change_and_logout_are_audited(client):
    login(client)
    clerk_id = sql(client, "SELECT id FROM users WHERE username='clerk'")[0][0]
    post(client, "/api/auth/change-password", {"current_password": "wrong-password", "new_password": NEW_PASSWORD})
    post(client, "/api/auth/change-password", {"current_password": CLERK["password"], "new_password": NEW_PASSWORD})
    post(client, "/api/auth/logout")
    lines = sql(client, "SELECT action, user_id FROM audit_log WHERE action IN "
                        "('change_password','change_password_failed','logout') ORDER BY id")
    assert lines == [("change_password_failed", clerk_id), ("change_password", clerk_id), ("logout", clerk_id)]
