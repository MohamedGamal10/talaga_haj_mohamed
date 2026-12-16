"""Seeding helpers shared by the report tests (tickets #29 to #34). Rows go in by SQL on the test database,
exits that need the review workflow go in through the API."""
from __future__ import annotations

from tests.helpers import call, login_as
from tests.test_exits import sql


def seed_names(client, sellers=1, types=1, buyers=1) -> None:
    """Sellers, Potato types and Buyers with ids 1..n (use on the `empty` fixture)."""
    for table, n in (("seller", sellers), ("potato_type", types), ("buyer", buyers)):
        for i in range(1, n + 1):
            extra = ", name_normalized" if table == "potato_type" else ""
            sql(client, f"INSERT INTO {table} (id, name{extra}) VALUES (?, ?{', ?' if extra else ''})",
                (i, f"{table} {i}", *([f"{table} {i}"] if extra else [])))


def give_types_one_name(client, where: str = "1=1", name: str = "same") -> None:
    """Make Potato types share a name, as a database from before the unique-name rule (#26) can: drops the
    unique index first. Reports group by type id, so they must keep such types apart."""
    sql(client, "DROP INDEX IF EXISTS uq_potato_type_name_normalized")
    sql(client, f"UPDATE potato_type SET name = ?, name_normalized = ? WHERE {where}", (name, name))


def add_entry(client, *, weight, sacks=1, seller=1, ptype=1, chamber=1, day="2026-03-01") -> None:
    sql(client, "INSERT INTO entry (seller_id, potato_type_id, weight, sacks_count, chamber_number, date, uuid)"
                " VALUES (?,?,?,?,?,?, lower(hex(randomblob(16))))", (seller, ptype, weight, sacks, chamber, day))


def add_priced_exit(client, *, weight, price, sacks=1, seller=1, ptype=1, buyer=1, chamber=1, day="2026-03-05") -> None:
    """A priced exit by SQL (total = weight x price, stored raw, like the API does)."""
    sql(client, "INSERT INTO exit (buyer_id, seller_id, potato_type_id, weight, price_per_unit, total_price, sacks_count,"
                " chamber_number, date, uuid) VALUES (?,?,?,?,?,?,?,?,?, lower(hex(randomblob(16))))",
        (buyer, seller, ptype, weight, price, weight * price, sacks, chamber, day))


def add_awaiting_exit(client, *, weight, sacks=1, seller=1, ptype=1, buyer=1, chamber=1, day="2026-03-05") -> int:
    """A clerk's exit through the API: no price, waits in the Review queue. Leaves the client signed in as the clerk."""
    client.cookies.clear()
    login_as(client, "clerk")
    r = call(client, "POST", "/api/exits", {"buyer_id": buyer, "seller_id": seller, "potato_type_id": ptype,
                                            "weight": weight, "sacks_count": sacks, "chamber_number": chamber,
                                            "date": day})
    assert r.status_code == 201, r.text
    assert r.json()["review_status"] == "awaiting"
    return r.json()["id"]


def as_role(client, role: str) -> None:
    client.cookies.clear()
    login_as(client, role)
