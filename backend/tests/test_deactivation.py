"""Deactivated users (ticket #20): the Admin cuts someone off; their records stay."""
from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.errors import DEACTIVATE_SELF, LAST_ADMIN, USER_DEACTIVATED
from tests.helpers import TEST_PASSWORD, call, login_as
from tests.test_auth import db_of
from tests.test_clerk_exits import CH, cbody
from tests.test_exits import add_entry


@pytest.fixture
def client(client_for):
    return client_for("real_anonymized")


def sql(client, query, args=()):
    """Run SQL straight on the test database (committed), returning any rows."""
    con = sqlite3.connect(db_of(client))
    try:
        rows = con.execute(query, args).fetchall()
        con.commit()
        return rows
    finally:
        con.close()


def device(client, role, name=None):
    other = TestClient(client.app)
    uid = login_as(other, role, name)
    return other, uid


def deactivate(admin, uid):
    return call(admin, "POST", f"/api/users/{uid}/deactivate")


def sign_in(client, username, password=TEST_PASSWORD):
    client.cookies.clear()
    client.get("/api/auth/csrf")
    return call(client, "POST", "/api/auth/login", {"username": username, "password": password})


def test_deactivating_ends_the_users_sessions_at_once(client):
    clerk, clerk_id = device(client, "clerk")
    clerk2, _ = device(client, "clerk")  # a second device of the same user
    assert clerk.get("/api/auth/me").status_code == 200
    login_as(client, "admin")
    r = deactivate(client, clerk_id)
    assert r.status_code == 200 and r.json()["deactivated"] is True
    assert clerk.get("/api/auth/me").status_code == 401
    assert clerk2.get("/api/auth/me").status_code == 401
    assert sql(client, "SELECT count(*) FROM user_session WHERE user_id=? AND ended_at IS NULL", (clerk_id,)) == [(0,)]


def test_sign_in_right_password_403_wrong_password_401_and_reactivation(client):
    _, clerk_id = device(client, "clerk")
    login_as(client, "admin")
    deactivate(client, clerk_id)
    other = TestClient(client.app)
    r = sign_in(other, "test-clerk")
    assert r.status_code == 403 and r.json()["code"] == USER_DEACTIVATED[0] and r.json()["detail"] == USER_DEACTIVATED[1]
    assert "session" not in other.cookies
    r = sign_in(other, "test-clerk", "wrong-password-xx")
    assert r.status_code == 401 and r.json()["code"] == "invalid_credentials"  # the flag is not leaked
    r = call(client, "POST", f"/api/users/{clerk_id}/reactivate")
    assert r.status_code == 200 and r.json()["deactivated"] is False
    assert sign_in(other, "test-clerk").status_code == 200


def test_cannot_deactivate_yourself(client):
    admin_id = login_as(client, "admin")
    login_as(other := TestClient(client.app), "admin", "second-admin")  # another active Admin exists
    r = deactivate(client, admin_id)
    assert r.status_code == 409 and r.json()["code"] == DEACTIVATE_SELF[0] and r.json()["detail"] == DEACTIVATE_SELF[1]
    assert client.get("/api/auth/me").status_code == 200
    assert other.get("/api/auth/me").status_code == 200


def test_the_last_active_admin_cannot_be_deactivated(client):
    """Through the API the last active Admin can only be the caller, so this is the self refusal."""
    admin_id = login_as(client, "admin")
    sql(client, "UPDATE users SET deactivated=1 WHERE role='admin' AND id != ?", (admin_id,))  # only one active
    r = deactivate(client, admin_id)
    assert r.status_code == 409 and r.json()["code"] == DEACTIVATE_SELF[0]
    assert sql(client, "SELECT deactivated FROM users WHERE id=?", (admin_id,)) == [(0,)]


def test_a_deactivated_admin_does_not_count_for_the_edit_and_delete_guards(client):
    admin_id = login_as(client, "admin")
    _, other_id = device(client, "admin", "other-admin")
    sql(client, "UPDATE users SET deactivated=1 WHERE role='admin' AND id NOT IN (?, ?)", (admin_id, other_id))
    deactivate(client, other_id)  # now the caller is the only active Admin
    me = {"full_name": "x", "username": "test-admin", "role": "accountant"}
    r = call(client, "PUT", f"/api/users/{admin_id}", me)
    assert r.status_code == 409 and r.json()["code"] == LAST_ADMIN[0]
    assert call(client, "DELETE", f"/api/users/{admin_id}").status_code == 409
    other = {"full_name": "x", "username": "other-admin", "role": "accountant"}
    assert call(client, "PUT", f"/api/users/{other_id}", other).status_code == 200  # a deactivated Admin is not guarded


@pytest.mark.parametrize("role", ["accountant", "clerk"])
def test_other_roles_get_403(client, role):
    login_as(client, role)
    for action in ("deactivate", "reactivate"):
        r = call(client, "POST", f"/api/users/1/{action}")
        assert r.status_code == 403 and r.json()["code"] == "forbidden"


def test_exits_of_a_deactivated_clerk_stay_in_the_review_queue_and_can_be_priced(client_for):
    edge = client_for("edge_cases")
    add_entry(edge, 1, 1, CH, 1000, 100)
    edge.cookies.clear()
    clerk_id = login_as(edge, "clerk")
    eid = call(edge, "POST", "/api/exits", cbody()).json()["id"]
    login_as(edge, "admin")
    assert deactivate(edge, clerk_id).status_code == 200
    login_as(edge, "accountant")
    assert [i["id"] for i in call(edge, "GET", "/api/review-queue").json()["items"]] == [eid]
    r = call(edge, "POST", f"/api/exits/{eid}/price", {"price_per_unit": "10"})
    assert r.status_code == 200 and r.json()["review_status"] == "none"


def test_audit_lines_and_list_flag(client):
    _, clerk_id = device(client, "clerk")
    admin_id = login_as(client, "admin")
    deactivate(client, clerk_id)
    call(client, "POST", f"/api/users/{clerk_id}/reactivate")
    deactivate(client, clerk_id)
    rows = sql(client, "SELECT user_id, action, record_type, record_id FROM audit_log "
                       "WHERE action IN ('deactivate','reactivate') ORDER BY id")
    assert rows == [(admin_id, "deactivate", "user", clerk_id), (admin_id, "reactivate", "user", clerk_id),
                    (admin_id, "deactivate", "user", clerk_id)]
    users = {u["id"]: u for u in client.get("/api/users?page_size=200").json()["items"]}
    assert users[clerk_id]["deactivated"] is True and users[admin_id]["deactivated"] is False


def test_unknown_user_is_404(client):
    login_as(client, "admin")
    assert deactivate(client, 999999).status_code == 404


def test_a_deactivated_admin_is_not_a_usable_admin(client):
    from app.cli import has_usable_admin
    admin_id = login_as(client, "admin")
    settings = client.app.state.settings
    assert has_usable_admin(settings)
    sql(client, "UPDATE users SET deactivated=1 WHERE role='admin'")
    assert not has_usable_admin(settings)


def test_an_admin_who_cannot_sign_in_does_not_count_for_the_last_admin_guards(client):
    """The fixture's legacy Admins have Werkzeug/scrypt hashes: active, but they can never sign in."""
    admin_id = login_as(client, "admin")
    assert sql(client, "SELECT count(*) FROM users WHERE role='admin' AND deactivated=0 AND id != ? "
                       "AND password_hash NOT LIKE '$argon2%'", (admin_id,))[0][0] > 0
    me = {"full_name": "x", "username": "test-admin", "role": "accountant"}
    r = call(client, "PUT", f"/api/users/{admin_id}", me)
    assert r.status_code == 409 and r.json()["code"] == LAST_ADMIN[0]
    assert call(client, "DELETE", f"/api/users/{admin_id}").status_code == 409
    legacy_id, name, username = sql(client, "SELECT id, full_name, username FROM users WHERE role='admin' AND id != ? "
                                            "AND password_hash NOT LIKE '$argon2%' LIMIT 1", (admin_id,))[0]
    r = call(client, "PUT", f"/api/users/{legacy_id}", {"full_name": name, "username": username, "role": "accountant"})
    assert r.status_code == 200  # a legacy Admin is not protected: demoting them leaves sign-in possible
    assert deactivate(client, legacy_id).status_code == 200


def test_a_null_or_placeholder_hash_does_not_count(client):
    admin_id = login_as(client, "admin")
    sql(client, "UPDATE users SET deactivated=1 WHERE role='admin' AND id != ?", (admin_id,))
    _, other_id = device(client, "admin", "other-admin")
    sql(client, "UPDATE users SET password_hash='!' WHERE id=?", (other_id,))  # placeholder: cannot match
    r = call(client, "PUT", f"/api/users/{admin_id}", {"full_name": "x", "username": "test-admin", "role": "accountant"})
    assert r.status_code == 409 and r.json()["code"] == LAST_ADMIN[0]


def test_right_password_attempts_by_a_deactivated_user_count_toward_the_login_limit(client):
    """Decided on #20: they count like failures, so after the limit the answer is 429."""
    _, clerk_id = device(client, "clerk")
    login_as(client, "admin")
    deactivate(client, clerk_id)
    other = TestClient(client.app)
    codes = [sign_in(other, "test-clerk").status_code for _ in range(6)]
    assert codes[:5] == [403] * 5 and codes[5] == 429
