"""Record versions and stale_version (ticket #22, ADR 0004)."""
from __future__ import annotations

import pytest

from tests.helpers import call, login_as
from tests.test_clerk_exits import CH, as_, cbody
from tests.test_entries import body as entry_body
from tests.test_exits import add_entry, body as exit_body, sql

STALE = "هذا السجل تم تعديله من مستخدم آخر، أعد التحميل"


@pytest.fixture
def edge(client_for):
    c = client_for("edge_cases")
    add_entry(c, 1, 1, CH, 1000, 100)
    return c


def new_clerk_exit(edge):
    as_(edge, "clerk")
    r = call(edge, "POST", "/api/exits", cbody(weight=50))
    assert r.status_code == 201, r.text
    return r.json()


def test_entry_version_starts_at_one_and_rises_on_edit(edge):
    login_as(edge, "accountant")
    out = call(edge, "POST", "/api/entries", entry_body()).json()
    assert out["version"] == 1
    r = call(edge, "PUT", f"/api/entries/{out['id']}", {**entry_body(weight=9), "version": 1}, auto_version=False)
    assert r.status_code == 200 and r.json()["version"] == 2
    assert any(i["version"] == 2 for i in edge.get("/api/entries").json()["items"] if i["id"] == out["id"])


def test_entry_two_edits_with_same_version_second_is_409(edge):
    login_as(edge, "accountant")
    eid = call(edge, "POST", "/api/entries", entry_body()).json()["id"]
    put = lambda w: call(edge, "PUT", f"/api/entries/{eid}", {**entry_body(weight=w), "version": 1}, auto_version=False)
    assert put(10).status_code == 200
    r = put(20)
    assert r.status_code == 409 and r.json()["code"] == "stale_version" and r.json()["detail"] == STALE
    assert sql(edge, "SELECT weight, version FROM entry WHERE id=?", (eid,)) == [(10.0, 2)]


@pytest.mark.parametrize("path,method", [("/api/entries/1", "PUT")])
def test_entry_put_without_version_is_422(edge, path, method):
    login_as(edge, "accountant")
    assert call(edge, method, path, entry_body(), auto_version=False).status_code == 422


def test_exit_version_rises_on_edit_price_and_confirm(edge):
    created = new_clerk_exit(edge)
    eid = created["id"]
    assert created["version"] == 1
    r = call(edge, "PUT", f"/api/exits/{eid}", {**cbody(weight=60), "version": 1}, auto_version=False)
    assert r.status_code == 200 and r.json()["version"] == 2
    as_(edge, "accountant")
    r = call(edge, "POST", f"/api/exits/{eid}/price", {"price_per_unit": "5", "version": 2}, auto_version=False)
    assert r.status_code == 200 and r.json()["version"] == 3
    as_(edge, "clerk")
    call(edge, "PUT", f"/api/exits/{eid}", cbody(weight=70))
    as_(edge, "accountant")
    v = call(edge, "GET", f"/api/exits/{eid}").json()["version"]
    assert v == 4
    r = call(edge, "POST", f"/api/exits/{eid}/confirm", {"version": v}, auto_version=False)
    assert r.status_code == 200 and r.json()["version"] == 5


@pytest.mark.parametrize("action", ["price", "confirm"])
def test_review_with_version_from_before_a_clerk_edit_is_409_and_changes_nothing(edge, action):
    eid = new_clerk_exit(edge)["id"]
    as_(edge, "accountant")
    call(edge, "POST", f"/api/exits/{eid}/price", {"price_per_unit": "5"})  # priced, version 2
    as_(edge, "clerk")
    call(edge, "PUT", f"/api/exits/{eid}", cbody(weight=70))  # edited back into the queue, version 3
    as_(edge, "accountant")
    before = sql(edge, "SELECT weight, price_per_unit, total_price, review_status, version FROM exit WHERE id=?", (eid,))
    payload = {"version": 2, **({"price_per_unit": "9"} if action == "price" else {})}
    r = call(edge, "POST", f"/api/exits/{eid}/{action}", payload, auto_version=False)
    assert r.status_code == 409 and r.json()["code"] == "stale_version" and r.json()["detail"] == STALE
    assert sql(edge, "SELECT weight, price_per_unit, total_price, review_status, version FROM exit WHERE id=?", (eid,)) == before


def test_exit_two_edits_with_same_version_second_is_409(edge):
    eid = new_clerk_exit(edge)["id"]
    r1 = call(edge, "PUT", f"/api/exits/{eid}", {**cbody(weight=10), "version": 1}, auto_version=False)
    r2 = call(edge, "PUT", f"/api/exits/{eid}", {**cbody(weight=20), "version": 1}, auto_version=False)
    assert r1.status_code == 200 and r2.status_code == 409 and r2.json()["code"] == "stale_version"


def test_missing_version_is_422(edge):
    eid = new_clerk_exit(edge)["id"]
    assert call(edge, "PUT", f"/api/exits/{eid}", cbody(weight=10), auto_version=False).status_code == 422
    as_(edge, "accountant")
    assert call(edge, "POST", f"/api/exits/{eid}/price", {"price_per_unit": "5"}, auto_version=False).status_code == 422
    assert call(edge, "POST", f"/api/exits/{eid}/confirm", {}, auto_version=False).status_code == 422
    assert call(edge, "POST", f"/api/exits/{eid}/confirm", None, auto_version=False).status_code == 422


def test_delete_does_not_need_a_version(edge):
    login_as(edge, "admin")
    eid = call(edge, "POST", "/api/exits", exit_body(chamber_number=CH, weight=5)).json()["id"]
    assert call(edge, "DELETE", f"/api/exits/{eid}").status_code == 204
