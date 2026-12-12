"""Signing in, seen from outside: HTTP calls against the real app on a migrated fixture database.

Fixture users (migrated): admin / parity-admin (must change password), clerk / parity-viewer
(role clerk). Their legacy scrypt hashes never work; the `client` fixture gives them Argon2 hashes
for the passwords above (what a reset would do). `legacy_client` keeps the migrated legacy hashes."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.auth.deps import active_user
from app.auth.passwords import hash_password
from app.config import Settings
from app.main import create_app
from app.models import User
from app.migrations import database_path
from tests.conftest import make_settings

ADMIN = {"username": "admin", "password": "parity-admin"}
CLERK = {"username": "clerk", "password": "parity-viewer"}
NEW_PASSWORD = "a-new-password-1"


class Clock:
    def __init__(self) -> None:
        self.now = 1_800_000_000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def legacy_client(client_for, clock) -> TestClient:
    """A migrated copy of the legacy fixture, its users still holding their legacy hashes."""
    return client_for("real_anonymized", clock=clock)


def with_argon2_users(c: TestClient) -> TestClient:
    """Gives the migrated fixture users Argon2 hashes for the ADMIN / CLERK passwords."""
    with c.app.state.sessionmaker() as db:
        for creds in (ADMIN, CLERK):
            user = db.query(User).filter(User.username == creds["username"]).one()
            user.password_hash = hash_password(creds["password"])
        db.commit()
    return c


@pytest.fixture
def client(legacy_client) -> TestClient:
    c = with_argon2_users(legacy_client)

    @c.app.get("/api/_probe")
    def probe(user=Depends(active_user)):  # stands in for any protected endpoint
        return {"user": user.username}

    @c.app.post("/api/_probe")
    def probe_post(user=Depends(active_user)):
        return {"user": user.username}

    return c


def token(client: TestClient) -> str:
    return client.get("/api/auth/csrf").json()["csrf_token"]


def post(client: TestClient, path: str, body: dict | None = None, **kw):
    return client.post(path, json=body or {}, headers={"X-CSRF-Token": client.cookies["csrf_token"]}, **kw)


def login(client: TestClient, creds: dict = CLERK, **extra):
    token(client)
    return post(client, "/api/auth/login", {**creds, **extra})


def db_of(client: TestClient) -> Path:
    return database_path(client.app.state.settings.database_url)


def stored_hash(client: TestClient, username: str) -> str:
    con = sqlite3.connect(db_of(client))
    try:
        return con.execute("SELECT password_hash FROM users WHERE username=?", (username,)).fetchone()[0]
    finally:
        con.close()


# --- login -------------------------------------------------------------------------------------

def test_login_works_with_an_argon2_hash(client):
    r = login(client, CLERK)

    assert r.status_code == 200
    body = r.json()
    assert body["user"] == {"id": 2, "username": "clerk", "full_name": "مدخل تجريبي", "role": "clerk",
                            "must_change_password": False}
    assert body["next"] == "/"
    assert stored_hash(client, "clerk").startswith("$argon2")


def test_legacy_users_cannot_sign_in_even_with_their_known_password(legacy_client):
    assert stored_hash(legacy_client, "clerk").startswith("scrypt:")
    assert stored_hash(legacy_client, "admin").startswith("scrypt:")
    for creds in (CLERK, ADMIN):
        r = login(legacy_client, creds)
        assert r.status_code == 401 and r.json()["code"] == "invalid_credentials"
    assert stored_hash(legacy_client, "clerk").startswith("scrypt:")  # and nothing was rehashed


def test_login_updates_last_login(client):
    con = sqlite3.connect(db_of(client))
    before = con.execute("SELECT last_login FROM users WHERE username='clerk'").fetchone()[0]
    con.close()
    login(client, CLERK)
    con = sqlite3.connect(db_of(client))
    after = con.execute("SELECT last_login FROM users WHERE username='clerk'").fetchone()[0]
    con.close()
    assert after and after != before


def test_wrong_password_is_401_with_an_arabic_message(client):
    r = login(client, {"username": "clerk", "password": "nope"})
    assert r.status_code == 401
    assert r.json() == {"detail": "اسم المستخدم أو كلمة المرور غير صحيحة", "code": "invalid_credentials"}


def test_unknown_user_gets_the_same_answer_as_a_wrong_password(client):
    r = login(client, {"username": "ghost", "password": "whatever-1"})
    assert r.status_code == 401 and r.json()["code"] == "invalid_credentials"


def test_username_is_trimmed(client):
    assert login(client, {"username": "  clerk ", "password": "parity-viewer"}).status_code == 200


def test_missing_fields_are_422_in_the_error_shape(client):
    token(client)
    r = post(client, "/api/auth/login", {"username": "clerk"})
    assert r.status_code == 422
    assert r.json()["code"] == "validation_error" and r.json()["detail"]


# --- rate limit --------------------------------------------------------------------------------

def fail(client, n, username="clerk"):
    return [login(client, {"username": username, "password": "bad"}).status_code for _ in range(n)]


def test_the_sixth_attempt_is_429_even_with_the_right_password(client):
    assert fail(client, 5) == [401] * 5
    r = login(client, CLERK)
    assert r.status_code == 429
    assert r.json()["code"] == "too_many_attempts"
    assert int(r.headers["Retry-After"]) > 0


def test_the_block_lifts_after_the_window(client, clock):
    fail(client, 5)
    clock.now += 15 * 60 - 1
    assert login(client, CLERK).status_code == 429
    clock.now += 2
    assert login(client, CLERK).status_code == 200


def test_a_success_clears_the_failures(client):
    fail(client, 4)
    assert login(client, CLERK).status_code == 200
    assert fail(client, 4) == [401] * 4


def test_the_limit_is_per_username_not_global(client):
    fail(client, 5)
    assert login(client, ADMIN).status_code == 200


def test_username_case_does_not_dodge_the_limit(client):
    fail(client, 3, "clerk")
    fail(client, 2, "CLERK")
    assert login(client, CLERK).status_code == 429


# --- CSRF --------------------------------------------------------------------------------------

def test_non_get_without_a_csrf_token_is_403(client):
    r = client.post("/api/auth/login", json=CLERK)
    assert r.status_code == 403 and r.json()["code"] == "csrf_failed"
    assert client.post("/api/auth/logout").status_code == 403


def test_header_must_match_the_cookie(client):
    token(client)
    r = client.post("/api/auth/login", json=CLERK, headers={"X-CSRF-Token": "something-else"})
    assert r.status_code == 403 and r.json()["code"] == "csrf_failed"


def test_a_forged_matching_pair_is_refused_because_the_token_is_signed(client):
    client.cookies.set("csrf_token", "forged")
    r = client.post("/api/auth/login", json=CLERK, headers={"X-CSRF-Token": "forged"})
    assert r.status_code == 403


def test_with_a_token_the_request_goes_through(client):
    login(client)
    assert post(client, "/api/_probe").status_code == 200


def test_the_csrf_cookie_is_readable_by_the_page_and_get_needs_no_token(client):
    r = client.get("/api/auth/csrf")
    assert r.status_code == 200
    set_cookie = r.headers["set-cookie"].lower()
    assert "csrf_token=" in set_cookie and "httponly" not in set_cookie and "samesite=lax" in set_cookie
    assert client.cookies["csrf_token"] == r.json()["csrf_token"]


# --- the session cookie ------------------------------------------------------------------------

def session_cookie_header(r) -> str:
    return next(h for h in r.headers.get_list("set-cookie") if h.startswith("session=")).lower()


def test_session_cookie_is_httponly_samesite_and_secure_when_configured(client_for):
    base = with_argon2_users(client_for("real_anonymized"))
    c = TestClient(create_app(make_settings(db_of(base), cookie_secure=True)),
                   base_url="https://testserver")  # a Secure cookie only travels over https
    header = session_cookie_header(login(c))
    assert "httponly" in header and "samesite=lax" in header and "secure" in header
    assert "max-age" not in header  # a normal sign-in ends with the browser session


def test_secure_flag_is_off_when_not_configured(client_for):
    header = session_cookie_header(login(with_argon2_users(client_for("real_anonymized", cookie_secure=False))))
    assert "secure" not in header


def test_remember_me_gives_a_30_day_cookie(client):
    header = session_cookie_header(login(client, CLERK, remember_me=True))
    assert f"max-age={30 * 24 * 3600}" in header


def test_me_returns_the_signed_in_user(client):
    login(client)
    r = client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.json()["username"] == "clerk" and r.json()["role"] == "clerk"
    assert r.json()["must_change_password"] is False


def test_the_session_survives_an_app_restart_with_the_same_key(client_for, legacy_db):
    first = with_argon2_users(client_for("real_anonymized"))
    login(first)
    cookie = first.cookies["session"]
    restarted = TestClient(create_app(make_settings(db_of(first))))  # a brand new app on the same database
    restarted.cookies.set("session", cookie)
    assert restarted.get("/api/auth/me").status_code == 200


def test_a_different_secret_key_rejects_the_cookie(client_for):
    first = with_argon2_users(client_for("real_anonymized"))
    login(first)
    other = TestClient(create_app(make_settings(db_of(first), secret_key="another-key")))
    other.cookies.set("session", first.cookies["session"])
    assert other.get("/api/auth/me").status_code == 401


def test_a_tampered_cookie_is_401(client):
    import base64
    import json

    login(client)
    body, mac = client.cookies["session"].split(".")
    payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    payload["uid"] = 1  # try to become the admin
    forged = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    for bad in (f"{forged}.{mac}", f"{body}.{mac[::-1]}", "garbage", body):
        fresh = TestClient(client.app)
        fresh.cookies.set("session", bad)
        assert fresh.get("/api/auth/me").status_code == 401, bad


def test_a_normal_session_expires_after_12_hours_and_remember_me_after_30_days(client, clock):
    login(client)
    clock.now += 12 * 3600 - 5
    assert client.get("/api/auth/me").status_code == 200
    clock.now += 10
    assert client.get("/api/auth/me").status_code == 401

    login(client, CLERK, remember_me=True)
    clock.now += 29 * 24 * 3600
    assert client.get("/api/auth/me").status_code == 200
    clock.now += 2 * 24 * 3600
    assert client.get("/api/auth/me").status_code == 401


def test_logout_ends_the_session(client):
    login(client)
    r = post(client, "/api/auth/logout")
    assert r.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_unauthenticated_requests_to_protected_endpoints_are_401(client):
    for r in (client.get("/api/auth/me"), client.get("/api/_probe")):
        assert r.status_code == 401
        assert r.json() == {"detail": "يجب تسجيل الدخول أولاً", "code": "not_authenticated"}
    token(client)
    assert post(client, "/api/_probe").status_code == 401
    assert post(client, "/api/auth/change-password", {"current_password": "x", "new_password": "y"}).status_code == 401


def test_a_deleted_user_s_session_stops_working(client):
    login(client)
    con = sqlite3.connect(db_of(client))
    con.execute("DELETE FROM users WHERE username='clerk'")
    con.commit()
    con.close()
    assert client.get("/api/auth/me").status_code == 401


# --- forced password change and change-password ----------------------------------------------

def test_must_change_password_blocks_everything_but_me_change_password_and_logout(client):
    r = login(client, ADMIN)
    assert r.status_code == 200 and r.json()["user"]["must_change_password"] is True

    blocked = client.get("/api/_probe")
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "must_change_password"
    assert post(client, "/api/_probe").status_code == 403
    assert client.get("/api/auth/me").json()["must_change_password"] is True

    ok = post(client, "/api/auth/change-password", {"current_password": "parity-admin", "new_password": NEW_PASSWORD})
    assert ok.status_code == 200 and ok.json()["must_change_password"] is False
    assert client.get("/api/_probe").status_code == 200  # same browser, still signed in


def test_must_change_password_user_can_still_log_out(client):
    login(client, ADMIN)
    assert post(client, "/api/auth/logout").status_code == 200


def test_change_password_works_for_anyone_and_the_new_one_is_needed_next_time(client):
    login(client, CLERK)
    r = post(client, "/api/auth/change-password", {"current_password": "parity-viewer", "new_password": NEW_PASSWORD})
    assert r.status_code == 200
    post(client, "/api/auth/logout")
    assert login(client, CLERK).status_code == 401
    assert login(client, {"username": "clerk", "password": NEW_PASSWORD}).status_code == 200


def test_change_password_rejects_a_wrong_current_password(client):
    login(client)
    r = post(client, "/api/auth/change-password", {"current_password": "wrong", "new_password": NEW_PASSWORD})
    assert r.status_code == 422 and r.json()["code"] == "invalid_current_password"
    assert login(client, CLERK).status_code == 200


def test_change_password_rejects_short_and_unchanged_passwords(client):
    login(client)
    short = post(client, "/api/auth/change-password", {"current_password": "parity-viewer", "new_password": "short"})
    assert short.status_code == 422 and short.json()["code"] == "password_too_short"
    same = post(client, "/api/auth/change-password",
                {"current_password": "parity-viewer", "new_password": "parity-viewer"})
    assert same.status_code == 422 and same.json()["code"] == "password_unchanged"


def test_changing_the_password_signs_out_other_sessions(client, client_for):
    login(client)
    other = TestClient(client.app)
    other.cookies.set("session", client.cookies["session"])
    assert other.get("/api/auth/me").status_code == 200
    post(client, "/api/auth/change-password", {"current_password": "parity-viewer", "new_password": NEW_PASSWORD})
    assert other.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me").status_code == 200


def test_remember_me_survives_a_password_change(client):
    login(client, CLERK, remember_me=True)
    r = post(client, "/api/auth/change-password", {"current_password": "parity-viewer", "new_password": NEW_PASSWORD})
    assert f"max-age={30 * 24 * 3600}" in session_cookie_header(r)


def test_guessing_the_current_password_is_rate_limited_too(client):
    login(client)
    body = {"current_password": "wrong", "new_password": NEW_PASSWORD}
    codes = [post(client, "/api/auth/change-password", body).status_code for _ in range(6)]
    assert codes == [422] * 5 + [429]


# --- next --------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", ["//evil.com", "https://evil.com", "/\\evil.com", "evil.com", "", "javascript:alert(1)",
                                   "/\tevil", "/ok\nSet-Cookie: x=1", "///evil.com", "\\\\evil.com"])
def test_unsafe_next_falls_back_to_the_home_page(client, value):
    assert login(client, CLERK, next=value).json()["next"] == "/"


@pytest.mark.parametrize("value", ["/exits", "/exits?page=2", "/reports/seller?id=1#top"])
def test_a_path_inside_the_app_is_kept(client, value):
    assert login(client, CLERK, next=value).json()["next"] == value


# --- errors and docs ---------------------------------------------------------------------------

def test_unknown_routes_use_the_error_shape(client):
    r = client.get("/api/nope")
    assert r.status_code == 404 and set(r.json()) == {"detail", "code"}


def test_auth_endpoints_are_in_the_docs(client):
    paths = client.get("/openapi.json").json()["paths"]
    for p in ("/api/auth/login", "/api/auth/logout", "/api/auth/me", "/api/auth/change-password", "/api/auth/csrf"):
        assert p in paths


# --- other stored hash formats -----------------------------------------------------------------

def set_hash(client, value: str) -> None:
    con = sqlite3.connect(db_of(client))
    con.execute("UPDATE users SET password_hash=? WHERE username='clerk'", (value,))
    con.commit()
    con.close()


def test_a_pbkdf2_hash_never_signs_anyone_in(client):
    import hashlib

    digest = hashlib.pbkdf2_hmac("sha256", b"old-pass-123", b"somesalt", 600_000).hex()
    set_hash(client, f"pbkdf2:sha256:600000$somesalt${digest}")
    assert login(client, {"username": "clerk", "password": "old-pass-123"}).status_code == 401


def test_an_argon2_hash_with_other_parameters_still_works_and_is_not_rewritten(client):
    from argon2 import PasswordHasher

    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash("weak-pass-123")
    set_hash(client, weak)
    assert login(client, {"username": "clerk", "password": "weak-pass-123"}).status_code == 200
    assert stored_hash(client, "clerk") == weak


def test_a_garbage_stored_hash_never_logs_anyone_in(client):
    set_hash(client, "not-a-hash")
    assert login(client, CLERK).status_code == 401


# --- review fixes ------------------------------------------------------------------------------

def test_non_ascii_cookies_and_headers_are_refused_not_500(client):
    raw = "é.é".encode()
    assert client.get("/api/auth/me", headers={"Cookie": b"session=" + raw}).status_code == 401

    r = client.post("/api/auth/logout", headers={"Cookie": b"csrf_token=" + raw, "X-CSRF-Token": raw})
    assert r.status_code == 403 and r.json()["code"] == "csrf_failed"
    token(client)
    r = client.post("/api/auth/logout", headers={"X-CSRF-Token": raw})
    assert r.status_code == 403


def test_a_username_cannot_fill_the_change_password_bucket_of_another_user(client):
    for _ in range(5):  # the attack: log in "as" change-password:clerk
        login(client, {"username": "change-password:clerk", "password": "x"})
    assert login(client, CLERK).status_code == 200
    r = post(client, "/api/auth/change-password", {"current_password": "wrong", "new_password": NEW_PASSWORD})
    assert r.status_code == 422  # not 429


def test_a_too_long_new_password_is_refused(client):
    login(client)
    r = post(client, "/api/auth/change-password", {"current_password": "parity-viewer", "new_password": "x" * 129})
    assert r.status_code == 422 and r.json()["code"] == "password_too_long"
    ok = post(client, "/api/auth/change-password", {"current_password": "parity-viewer", "new_password": "x" * 128})
    assert ok.status_code == 200


def test_every_api_endpoint_requires_sign_in_unless_listed(client_for):
    """Walks the published API (/openapi.json): anything not on the allowlist must answer 401 when signed
    out and 403 must_change_password when the password is still the handed-out one. A new router should
    use protected_router(); one that forgets fails here."""
    open_paths = {"/api/health", "/api/auth/csrf", "/api/auth/login", "/api/auth/logout", "/api/auth/me",
                  "/api/auth/change-password"}
    c = with_argon2_users(client_for("real_anonymized"))
    paths = c.get("/openapi.json").json()["paths"]
    protected = [(m.upper(), p) for p, ops in paths.items() for m in ops
                 if p.startswith("/api") and not (p in open_paths and p != "/api/auth/change-password")]
    assert ("POST", "/api/auth/change-password") in protected  # needs a session, though not active_user
    token(c)
    for method, path in protected:
        url = path.replace("{", "").replace("}", "1")
        r = c.request(method, url, headers={"X-CSRF-Token": c.cookies["csrf_token"]})
        assert r.status_code == 401, (method, path)
    login(c, ADMIN)  # must change password
    for method, path in protected:
        if path in open_paths:
            continue
        r = c.request(method, path.replace("{", "").replace("}", "1"), headers={"X-CSRF-Token": c.cookies["csrf_token"]})
        assert r.status_code == 403 and r.json()["code"] == "must_change_password", (method, path)


def test_timestamps_are_written_like_the_legacy_ones(client):
    import re
    from datetime import datetime, timedelta

    login(client)
    con = sqlite3.connect(db_of(client))
    (last_login,) = con.execute("SELECT last_login FROM users WHERE username='clerk'").fetchone()
    con.close()
    assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{6}", last_login)  # naive UTC, like legacy rows
    from datetime import UTC
    assert abs(datetime.fromisoformat(last_login).replace(tzinfo=UTC) - datetime.now(UTC)) < timedelta(minutes=1)


# --- usernames ignore letter case ---------------------------------------------------------------

def test_sign_in_works_with_any_letter_case(client):
    assert login(client, {"username": "CLERK", "password": CLERK["password"]}).status_code == 200
    assert login(client, {"username": " Clerk ", "password": CLERK["password"]}).status_code == 200


def test_a_success_of_another_account_does_not_clear_failures(client):
    fail(client, 4, "clerk")
    assert login(client, ADMIN).status_code == 200
    assert fail(client, 1, "clerk") == [401]
    assert login(client, CLERK).status_code == 429
