"""Shared test helpers for every API test file.

login_as(client, "admin" | "accountant" | "clerk") creates that user if needed (password already
changed), signs the client in and returns the User's id. call() sends any request with the CSRF header."""
from __future__ import annotations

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


def call(client: TestClient, method: str, path: str, body: dict | None = None):
    """Any request, with the double-submit CSRF header (fetches the token first if needed)."""
    if "csrf_token" not in client.cookies:
        client.get("/api/auth/csrf")
    kwargs = {"json": body} if body is not None else {}
    return client.request(method, path, headers={"X-CSRF-Token": client.cookies["csrf_token"]}, **kwargs)
