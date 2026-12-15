"""Ticket #26: Potato type names are unique after normalization; Seller/Buyer duplicates only warn."""
from __future__ import annotations

import sqlite3
import threading

import pytest

from tests.helpers import call, login_as
from tests.test_auth import db_of

DUPLICATE_TYPE = "code"


@pytest.fixture
def client(client_for):
    c = client_for("empty")
    login_as(c, "accountant")
    return c


def add_type(client, name):
    return call(client, "POST", "/api/potato-types", {"name": name})


# each pair spells the same name two ways
SAME_NAME = [
    ("أحمد", "احمد"), ("إحمد", "احمد"), ("آحمد", "احمد"),   # alef forms
    ("كارة", "كاره"),                                        # ta marbuta
    ("سبونتى", "سبونتي"),                                    # alef maqsura
    ("ســبونتا", "سبونتا"),                                  # tatweel
    ("سُبُونْتَا", "سبونتا"),                                # harakat
    ("  سبونتا   كبيرة ", "سبونتا كبيرة"),                  # outer and double spaces
]


@pytest.mark.parametrize("first,second", SAME_NAME)
def test_second_spelling_of_a_potato_type_is_refused_with_409(client, first, second):
    assert add_type(client, first).status_code == 201
    r = add_type(client, second)
    assert r.status_code == 409
    assert r.json()["code"] == "duplicate_name"
    assert "موجود" in r.json()["detail"]


def test_the_original_spelling_is_stored_and_shown_unchanged(client):
    r = add_type(client, "  كارة   ممتازة ")
    assert r.status_code == 201
    assert r.json()["name"] == "كارة   ممتازة"  # only trimmed, as before
    assert client.get("/api/potato-types").json()["items"][0]["name"] == "كارة   ممتازة"


def test_renaming_to_an_existing_name_is_409_but_renaming_to_itself_is_fine(client):
    a = add_type(client, "كارة").json()["id"]
    b = add_type(client, "سبونتا").json()["id"]
    assert call(client, "PUT", f"/api/potato-types/{b}", {"name": "كاره"}).status_code == 409
    assert call(client, "PUT", f"/api/potato-types/{a}", {"name": "كاره"}).status_code == 200  # same type, new spelling
    assert call(client, "PUT", f"/api/potato-types/{b}", {"name": "سبونتا"}).status_code == 200


def test_the_clerk_adding_a_type_gets_the_same_refusal(client):
    add_type(client, "كارة")
    login_as(client, "clerk")
    assert add_type(client, "كاره").status_code == 409


def test_concurrent_adds_of_the_same_type_name_let_exactly_one_through(client):
    barrier = threading.Barrier(8)
    codes: list[int] = []

    def go():
        barrier.wait()
        codes.append(add_type(client, "ليدي روزيتا").status_code)

    threads = [threading.Thread(target=go) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [201] + [409] * 7
    assert client.get("/api/potato-types").json()["total"] == 1


def test_the_database_itself_refuses_two_types_with_one_normalized_name(client):
    add_type(client, "كارة")
    con = sqlite3.connect(db_of(client))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO potato_type (name, name_normalized) VALUES ('كاره', 'كاره')")
    con.close()


@pytest.mark.parametrize("res", ["sellers", "buyers"])
class TestPeopleOnlyWarn:
    def post(self, client, res, name, phone="0100"):
        return call(client, "POST", f"/api/{res}", {"name": name, "phone": phone})

    def test_a_repeated_name_is_saved_with_a_warning_never_409(self, client, res):
        first = self.post(client, res, "أحمد").json()
        assert first["duplicate_name"] is False and first["same_name_ids"] == []
        second = self.post(client, res, "احمد  ", "0111")
        assert second.status_code == 201
        assert second.json()["duplicate_name"] is True
        assert second.json()["same_name_ids"] == [first["id"]]
        assert client.get(f"/api/{res}").json()["total"] == 2

    def test_a_rename_to_an_existing_name_warns_and_saves(self, client, res):
        a = self.post(client, res, "أحمد").json()["id"]
        b = self.post(client, res, "محمود").json()["id"]
        r = call(client, "PUT", f"/api/{res}/{b}", {"name": "احمد", "phone": None})
        assert r.status_code == 200 and r.json()["name"] == "احمد"
        assert r.json()["duplicate_name"] is True and r.json()["same_name_ids"] == [a]
        again = call(client, "PUT", f"/api/{res}/{a}", {"name": "أحمد", "phone": None})
        assert again.json()["same_name_ids"] == [b]  # not itself

    def test_the_name_check_lets_the_screen_ask_before_saving(self, client, res):
        a = self.post(client, res, "أحمد", "0100").json()["id"]
        hit = client.get(f"/api/{res}/name-check", params={"name": "احمد"}).json()
        assert hit["duplicate"] is True
        assert hit["matches"] == [{"id": a, "name": "أحمد", "phone": "0100"}]
        assert client.get(f"/api/{res}/name-check", params={"name": "غيره"}).json() == {"duplicate": False, "matches": []}
        assert client.get(f"/api/{res}/name-check", params={"name": "احمد", "exclude_id": a}).json()["duplicate"] is False

    def test_the_clerk_may_check_a_name(self, client, res):
        login_as(client, "clerk")
        assert client.get(f"/api/{res}/name-check", params={"name": "x"}).status_code == 200

    def test_plain_lists_carry_no_warning_field(self, client, res):
        self.post(client, res, "أحمد")
        assert "duplicate_name" not in client.get(f"/api/{res}").json()["items"][0]
