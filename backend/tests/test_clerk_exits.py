"""Clerk exits and the review queue (ticket #10, ADR 0002)."""
from __future__ import annotations

from decimal import Decimal

import pytest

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
    q = call(edge, "GET", "/api/exits/review-queue").json()
    assert [i["id"] for i in q["items"]] == [eid]
    assert call(edge, "GET", "/api/exits/review-queue/count").json() == {"count": 1}
    r = call(edge, "POST", f"/api/exits/{eid}/price", {"price_per_unit": "10"})
    assert r.status_code == 200, r.text
    assert r.json()["review_status"] == "none"
    assert Decimal(r.json()["total_price"]) == Decimal("1000.00")
    assert call(edge, "GET", "/api/exits/review-queue/count").json() == {"count": 0}

    as_(edge, "clerk")
    r = call(edge, "PUT", f"/api/exits/{eid}", cbody(weight=150))
    assert r.status_code == 200, r.text
    assert_clean(r)
    assert r.json()["review_status"] == "awaiting_edited"
    assert r.json()["changes"]["old"]["weight"] == 100
    assert r.json()["changes"]["new"]["weight"] == 150

    as_(edge, "accountant")
    q = call(edge, "GET", "/api/exits/review-queue").json()["items"]
    assert q[0]["review_status"] == "awaiting_edited"
    assert q[0]["changes"]["old"]["weight"] == 100 and q[0]["changes"]["new"]["weight"] == 150
    assert Decimal(q[0]["price_per_unit"]) == Decimal("10.00")
    assert Decimal(q[0]["total_price"]) == Decimal("1500.00")
    r = call(edge, "POST", f"/api/exits/{eid}/confirm")
    assert r.status_code == 200 and r.json()["review_status"] == "none"
    assert Decimal(r.json()["total_price"]) == Decimal("1500.00")
    assert call(edge, "GET", "/api/exits/review-queue/count").json() == {"count": 0}
    actions = [a[0] for a in sql(edge, "SELECT action FROM audit_log WHERE record_type='exit' ORDER BY id")]
    assert actions == ["create", "price", "update", "confirm"]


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
    for method, path, b in (("GET", "/api/exits/review-queue", None), ("GET", "/api/exits/review-queue/count", None),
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
    items = call(edge, "GET", "/api/exits/review-queue").json()["items"]
    assert len(items) == 2 and items == sorted(items, key=lambda i: (i["date"], i["id"]))
    assert call(edge, "GET", "/api/exits/review-queue/count").json()["count"] == 2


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
