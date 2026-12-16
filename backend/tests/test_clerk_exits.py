"""Clerk exits and the review queue (ticket #10, ADR 0002)."""
from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import event

from tests.helpers import call, login_as
from tests.test_exits import add_entry, body, sql

CH = 77
MONEY_KEYS = {"price_per_unit", "total_price", "available_weight", "available_sacks", "stock", "weight_in_stock"}


@pytest.fixture
def edge(client_for):
    c = client_for("edge_cases")
    add_entry(c, 1, 1, CH, 1000, 100)
    return c


def cbody(**over):
    data = body(chamber_number=CH, **over)
    data.pop("price_per_unit")
    return data


def as_(client, role):
    client.cookies.clear()
    return login_as(client, role)


def assert_clean(resp, figures=()):
    """A clerk response never has price/total/stock keys, nor a stock figure anywhere in the body."""
    def keys(o):
        if isinstance(o, dict):
            for k, v in o.items():
                yield k
                yield from keys(v)
        elif isinstance(o, list):
            for v in o:
                yield from keys(v)
    try:
        found = set(keys(resp.json()))
    except ValueError:
        found = set()
    assert not (found & MONEY_KEYS), (found, resp.text)
    for f in figures:
        assert str(f) not in resp.text, (f, resp.text)


def test_full_lifecycle(edge):
    as_(edge, "clerk")
    r = call(edge, "POST", "/api/exits", cbody())
    assert r.status_code == 201, r.text
    assert_clean(r)
    eid = r.json()["id"]
    assert r.json()["review_status"] == "awaiting"

    as_(edge, "accountant")
    q = call(edge, "GET", "/api/review-queue").json()
    assert [i["id"] for i in q["items"]] == [eid]
    assert call(edge, "GET", "/api/review-queue/count").json() == {"count": 1}
    r = call(edge, "POST", f"/api/exits/{eid}/price", {"price_per_unit": "10"})
    assert r.status_code == 200, r.text
    assert r.json()["review_status"] == "none"
    assert Decimal(r.json()["total_price"]) == Decimal("1000.00")
    assert call(edge, "GET", "/api/review-queue/count").json() == {"count": 0}

    as_(edge, "clerk")
    r = call(edge, "PUT", f"/api/exits/{eid}", cbody(weight=150))
    assert r.status_code == 200, r.text
    assert_clean(r)
    assert r.json()["review_status"] == "awaiting_edited"
    assert r.json()["changes"]["old"]["weight"] == 100
    assert r.json()["changes"]["new"]["weight"] == 150

    as_(edge, "accountant")
    q = call(edge, "GET", "/api/review-queue").json()["items"]
    assert q[0]["review_status"] == "awaiting_edited"
    assert q[0]["changes"]["old"]["weight"] == 100 and q[0]["changes"]["new"]["weight"] == 150
    assert Decimal(q[0]["price_per_unit"]) == Decimal("10.00")
    assert Decimal(q[0]["total_price"]) == Decimal("1500.00")
    r = call(edge, "POST", f"/api/exits/{eid}/confirm")
    assert r.status_code == 200 and r.json()["review_status"] == "none"
    assert Decimal(r.json()["total_price"]) == Decimal("1500.00")
    assert call(edge, "GET", "/api/review-queue/count").json() == {"count": 0}
    actions = [a[0] for a in sql(edge, "SELECT action FROM audit_log WHERE record_type='exit' ORDER BY id")]
    assert actions == ["create", "price", "returned_after_edit", "confirm"]


def test_clerk_cannot_send_price_or_omit_buyer(edge):
    as_(edge, "clerk")
    r = call(edge, "POST", "/api/exits", {**cbody(), "price_per_unit": "5"})
    assert r.status_code in (403, 422)
    assert_clean(r)
    data = cbody()
    del data["buyer_id"]
    r = call(edge, "POST", "/api/exits", data)
    assert r.status_code == 422
    assert_clean(r)


def test_clerk_stock_error_has_no_numbers_and_awaiting_reduces_stock(edge):
    as_(edge, "clerk")
    assert call(edge, "POST", "/api/exits", cbody(weight=900, sacks_count=10)).status_code == 201
    r = call(edge, "POST", "/api/exits", cbody(weight=200, sacks_count=10))
    assert r.status_code == 409
    assert_clean(r, figures=(100, "100.0", 1000, 900))
    assert set(r.json()) == {"detail", "code"}
    assert call(edge, "GET", "/api/stock?seller_id=1&potato_type_id=1&chamber_number=77").status_code == 403
    r = call(edge, "POST", "/api/exits", cbody(weight=100, override_stock=True))
    assert r.status_code == 403
    assert_clean(r)


def test_clerk_list_and_detail_are_clean(edge):
    as_(edge, "accountant")
    call(edge, "POST", "/api/exits", body(chamber_number=CH, weight=50))
    as_(edge, "clerk")
    eid = call(edge, "POST", "/api/exits", cbody(weight=60)).json()["id"]
    r = call(edge, "GET", "/api/exits")
    assert r.status_code == 200 and r.json()["items"]
    assert_clean(r)
    assert all("price_per_unit" not in i and "total_price" not in i for i in r.json()["items"])
    r = call(edge, "GET", f"/api/exits/{eid}")
    assert_clean(r)
    assert "price_per_unit" not in r.json()


def test_clerk_cannot_see_queue_or_price(edge):
    as_(edge, "clerk")
    eid = call(edge, "POST", "/api/exits", cbody()).json()["id"]
    for method, path, b in (("GET", "/api/review-queue", None), ("GET", "/api/review-queue/count", None),
                            ("POST", f"/api/exits/{eid}/price", {"price_per_unit": "3"}),
                            ("POST", f"/api/exits/{eid}/confirm", None)):
        r = call(edge, method, path, b)
        assert r.status_code == 403, path
        assert_clean(r)


def test_clerk_delete_rules(edge):
    as_(edge, "clerk")
    mine = call(edge, "POST", "/api/exits", cbody(weight=10)).json()["id"]
    priced = call(edge, "POST", "/api/exits", cbody(weight=10)).json()["id"]
    as_(edge, "accountant")
    call(edge, "POST", f"/api/exits/{priced}/price", {"price_per_unit": "4"})
    other = call(edge, "POST", "/api/exits", body(chamber_number=CH, weight=10)).json()["id"]
    as_(edge, "clerk")
    assert call(edge, "DELETE", f"/api/exits/{priced}").status_code == 403
    assert call(edge, "DELETE", f"/api/exits/{other}").status_code == 403
    assert call(edge, "DELETE", f"/api/exits/{mine}").status_code == 204


def test_clerk_edits_own_only_and_unpriced_stays_awaiting(edge):
    as_(edge, "accountant")
    other = call(edge, "POST", "/api/exits", body(chamber_number=CH, weight=10)).json()["id"]
    as_(edge, "clerk")
    assert call(edge, "PUT", f"/api/exits/{other}", cbody()).status_code == 403
    eid = call(edge, "POST", "/api/exits", cbody()).json()["id"]
    r = call(edge, "PUT", f"/api/exits/{eid}", cbody(weight=30))
    assert r.status_code == 200 and r.json()["review_status"] == "awaiting"
    assert_clean(r)


def test_staff_exits_never_enter_queue_and_count_matches(edge):
    as_(edge, "accountant")
    call(edge, "POST", "/api/exits", body(chamber_number=CH, weight=10))
    as_(edge, "admin")
    call(edge, "POST", "/api/exits", body(chamber_number=CH, weight=10))
    as_(edge, "clerk")
    call(edge, "POST", "/api/exits", cbody(weight=10))
    call(edge, "POST", "/api/exits", cbody(weight=20))
    as_(edge, "admin")
    items = call(edge, "GET", "/api/review-queue").json()["items"]
    assert len(items) == 2 and items == sorted(items, key=lambda i: (i["date"], i["id"]))
    assert call(edge, "GET", "/api/review-queue/count").json()["count"] == 2


def test_confirm_needs_a_price_and_a_queued_exit(edge):
    as_(edge, "clerk")
    eid = call(edge, "POST", "/api/exits", cbody()).json()["id"]
    as_(edge, "accountant")
    assert call(edge, "POST", f"/api/exits/{eid}/confirm").status_code == 422
    call(edge, "POST", f"/api/exits/{eid}/price", {"price_per_unit": "2"})
    assert call(edge, "POST", f"/api/exits/{eid}/confirm").status_code == 409
    assert call(edge, "POST", f"/api/exits/{eid}/price", {"price_per_unit": "2"}).status_code == 409
    assert call(edge, "POST", "/api/exits/99999/price", {"price_per_unit": "2"}).status_code == 404
    assert call(edge, "POST", f"/api/exits/{eid}/price", {"price_per_unit": "0"}).status_code == 422


def test_a_second_clerk_cannot_oversell_what_the_first_clerk_took(edge):
    login_as(edge, "clerk", "test-clerk-one")
    assert call(edge, "POST", "/api/exits", cbody(weight=900, sacks_count=10)).status_code == 201
    login_as(edge, "clerk", "test-clerk-two")
    r = call(edge, "POST", "/api/exits", cbody(weight=200, sacks_count=10))
    assert r.status_code == 409 and r.json()["code"] == "insufficient_stock"
    assert_clean(r, figures=(100, "100.0", 1000, 900))
    assert call(edge, "POST", "/api/exits", cbody(weight=100, sacks_count=10)).status_code == 201


def test_clerk_price_on_put_is_refused_and_changes_nothing(edge):
    as_(edge, "clerk")
    eid = call(edge, "POST", "/api/exits", cbody(weight=30)).json()["id"]
    before = sql(edge, 'SELECT weight, price_per_unit, total_price, review_status FROM "exit" WHERE id=?', (eid,))
    r = call(edge, "PUT", f"/api/exits/{eid}", {**cbody(weight=40), "price_per_unit": "5"})
    assert r.status_code == 403
    assert_clean(r)
    assert sql(edge, 'SELECT weight, price_per_unit, total_price, review_status FROM "exit" WHERE id=?', (eid,)) == before
    assert sql(edge, "SELECT action FROM audit_log WHERE record_type='exit' AND record_id=?", (eid,)) == [("create",)]


def test_review_status_filter_is_validated(edge):
    as_(edge, "accountant")
    assert call(edge, "GET", "/api/exits?review_status=bogus").status_code == 422
    assert call(edge, "GET", "/api/exits?review_status=awaiting").status_code == 200


def priced_then_edited(edge, weights):
    """A clerk exit, priced 10/kg by the Accountant, then edited by the clerk once per weight."""
    as_(edge, "clerk")
    eid = call(edge, "POST", "/api/exits", cbody(weight=100)).json()["id"]
    as_(edge, "accountant")
    call(edge, "POST", f"/api/exits/{eid}/price", {"price_per_unit": "10"})
    as_(edge, "clerk")
    for w in weights:
        assert call(edge, "PUT", f"/api/exits/{eid}", cbody(weight=w)).status_code == 200
    return eid


def test_changes_compare_with_the_state_at_the_last_review_not_the_previous_edit(edge):
    eid = priced_then_edited(edge, (120, 150))
    r = call(edge, "GET", f"/api/exits/{eid}")
    assert_clean(r)
    assert r.json()["changes"]["old"]["weight"] == 100 and r.json()["changes"]["new"]["weight"] == 150
    actions = [a[0] for a in sql(edge, "SELECT action FROM audit_log WHERE record_type='exit' ORDER BY id")]
    assert actions == ["create", "price", "returned_after_edit", "update"]
    as_(edge, "accountant")
    changes = call(edge, "GET", "/api/review-queue").json()["items"][0]["changes"]
    assert changes["old"]["weight"] == 100 and changes["old"]["price_per_unit"] == "10.00"
    assert changes["new"]["weight"] == 150


def test_a_review_resets_the_baseline(edge):
    eid = priced_then_edited(edge, (150,))
    as_(edge, "accountant")
    call(edge, "POST", f"/api/exits/{eid}/confirm")
    as_(edge, "clerk")
    call(edge, "PUT", f"/api/exits/{eid}", cbody(weight=170))
    changes = call(edge, "GET", f"/api/exits/{eid}").json()["changes"]
    assert changes["old"]["weight"] == 150 and changes["new"]["weight"] == 170


def test_an_accountant_put_that_leaves_the_queue_is_logged(edge):
    eid = priced_then_edited(edge, (150,))
    as_(edge, "accountant")
    r = call(edge, "PUT", f"/api/exits/{eid}", body(chamber_number=CH, weight=150, price_per_unit="11"))
    assert r.status_code == 200 and r.json()["review_status"] == "none" and "changes" not in r.json()
    actions = [a[0] for a in sql(edge, "SELECT action FROM audit_log WHERE record_type='exit' ORDER BY id")]
    assert actions[-1] == "reviewed_by_edit"
    assert call(edge, "GET", "/api/review-queue/count").json() == {"count": 0}


def test_queue_and_exit_list_load_changes_without_one_query_per_row(edge):
    for _ in range(4):
        priced_then_edited(edge, (150,))
    audit_selects: list[str] = []

    @event.listens_for(edge.app.state.engine, "before_cursor_execute")
    def count_queries(_conn, _cursor, statement, *_rest):
        if "FROM audit_log" in statement and statement.lstrip().upper().startswith("SELECT"):
            audit_selects.append(statement)

    as_(edge, "accountant")
    audit_selects.clear()  # the login above may read nothing from audit_log, but start clean
    items = call(edge, "GET", "/api/review-queue?page_size=50").json()["items"]
    assert len(items) == 4 and all("changes" in i for i in items)
    assert len(audit_selects) == 1
    audit_selects.clear()
    listed = call(edge, "GET", "/api/exits?review_status=awaiting_edited").json()["items"]
    assert len(listed) == 4 and all("changes" in i for i in listed)
    assert len(audit_selects) == 1


def test_a_clerk_setting_the_weight_back_after_an_accountant_correction_shows_as_a_change(edge):
    eid = priced_then_edited(edge, ())
    as_(edge, "accountant")
    r = call(edge, "PUT", f"/api/exits/{eid}", body(chamber_number=CH, weight=130, price_per_unit="10"))
    assert r.status_code == 200 and r.json()["review_status"] == "none"
    as_(edge, "clerk")
    assert call(edge, "PUT", f"/api/exits/{eid}", cbody(weight=100)).status_code == 200
    as_(edge, "accountant")
    changes = call(edge, "GET", "/api/review-queue").json()["items"][0]["changes"]
    assert changes["old"]["weight"] == 130 and changes["new"]["weight"] == 100


def test_exit_rows_carry_created_by_so_the_screen_can_offer_own_actions(edge):
    """The Exits screen shows edit/delete only on a clerk's own rows; created_by is an id, not money."""
    me = as_(edge, "clerk")
    eid = call(edge, "POST", "/api/exits", cbody(weight=60)).json()["id"]
    mine = next(i for i in call(edge, "GET", "/api/exits").json()["items"] if i["id"] == eid)
    assert mine["created_by"] == me
    assert "price_per_unit" not in mine
