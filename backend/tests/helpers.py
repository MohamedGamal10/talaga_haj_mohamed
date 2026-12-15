"""Shared test helpers for every API test file.

login_as(client, "admin" | "accountant" | "clerk") creates that user if needed (password already
changed), signs the client in and returns the User's id. call() sends any request with the CSRF header."""
from __future__ import annotations

import re
import sqlite3

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.passwords import hash_password
from app.models import User

ROLES = ("admin", "accountant", "clerk")
TEST_PASSWORD = "test-password-123"


def _username(role: str, name: str | None = None) -> str:
    return name or f"test-{role}"


def login_as(client: TestClient, role: str, name: str | None = None) -> int:
    """`name` makes a second user of the same role (e.g. a second clerk)."""
    assert role in ROLES, role
    username = _username(role, name)
    client.cookies.clear()
    with client.app.state.sessionmaker() as db:
        user = db.scalar(select(User).where(User.username == username))
        if user is None:
            user = User(username=username, full_name=f"test {role}", role=role,
                        password_hash=hash_password(TEST_PASSWORD), must_change_password=False)
            db.add(user)
            db.commit()
        user_id = user.id
    client.get("/api/auth/csrf")
    r = call(client, "POST", "/api/auth/login", {"username": username, "password": TEST_PASSWORD})
    assert r.status_code == 200, r.text
    return user_id


_VERSIONED = re.compile(r"^/api/(entries|exits)/(\d+)(/price|/confirm)?$")


def _current_version(client: TestClient, kind: str, record_id: int) -> int | None:
    """The stored version of an entry or exit, read straight from the test database."""
    from tests.test_auth import db_of
    con = sqlite3.connect(db_of(client))
    try:
        table = "entry" if kind == "entries" else "exit"
        row = con.execute(f"SELECT version FROM {table} WHERE id=?", (record_id,)).fetchone()
    finally:
        con.close()
    return row[0] if row else None


def call(client: TestClient, method: str, path: str, body: dict | None = None, *, auto_version: bool = True):
    """Any request, with the double-submit CSRF header (fetches the token first if needed).

    An edit (PUT), price or confirm of an entry or exit needs the record's `version` (ADR 0004). When the body
    has none, it is read with a GET first, so tests that don't care about versions stay short. Pass
    auto_version=False to send the body exactly as given."""
    if "csrf_token" not in client.cookies:
        client.get("/api/auth/csrf")
    match = _VERSIONED.match(path)
    if auto_version and match and (method == "PUT" or match.group(3)) and (body is None or "version" not in body):
        current = _current_version(client, match.group(1), int(match.group(2)))
        body = {**(body or {}), "version": current or 1}  # a missing record: any version reaches the 404
    kwargs = {"json": body} if body is not None else {}
    return client.request(method, path, headers={"X-CSRF-Token": client.cookies["csrf_token"]}, **kwargs)
