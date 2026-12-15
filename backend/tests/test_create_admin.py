"""Seam 3: `create-admin` through its entry point. The password arrives on stdin (not a terminal)."""
from __future__ import annotations

import io
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.cli import main
from app.main import create_app
from app.migrations import migrate
from tests.conftest import make_settings


def run(db, monkeypatch, *args, password="a-long-password\na-long-password\n") -> int:
    monkeypatch.setenv("TALAGA_DATABASE_URL", f"sqlite:///{db.as_posix()}")
    monkeypatch.setattr("sys.stdin", io.StringIO(password))
    return main(["create-admin", *args])


@pytest.fixture
def empty_db(legacy_db, monkeypatch):
    db = legacy_db("empty")
    con = sqlite3.connect(db)
    con.execute("DELETE FROM users")  # a database with no accounts at all
    con.commit()
    con.close()
    migrate(make_settings(db))
    return db


def roles(db):
    con = sqlite3.connect(db)
    try:
        return con.execute("SELECT username, role, must_change_password FROM users ORDER BY id").fetchall()
    finally:
        con.close()


def test_creates_an_admin_who_can_sign_in(empty_db, monkeypatch):
    assert run(empty_db, monkeypatch, "--username", "owner", "--full-name", "الحاج") == 0

    assert roles(empty_db) == [("owner", "admin", 0)]  # no forced change: they typed the password themselves
    with TestClient(create_app(make_settings(empty_db))) as client:
        token = client.get("/api/auth/csrf").json()["csrf_token"]
        r = client.post("/api/auth/login", json={"username": "owner", "password": "a-long-password"},
                        headers={"X-CSRF-Token": token})
        assert r.status_code == 200
        assert r.json()["user"]["role"] == "admin" and r.json()["user"]["full_name"] == "الحاج"
        assert r.json()["user"]["must_change_password"] is False


def test_a_second_admin_is_refused_without_force_and_allowed_with_it(empty_db, monkeypatch, capsys):
    assert run(empty_db, monkeypatch, "--username", "owner", "--full-name", "A") == 0
    assert run(empty_db, monkeypatch, "--username", "second", "--full-name", "B") == 1
    assert "already exists" in capsys.readouterr().err
    assert [r[0] for r in roles(empty_db)] == ["owner"]

    assert run(empty_db, monkeypatch, "--username", "second", "--full-name", "B", "--force") == 0
    assert [r[0] for r in roles(empty_db)] == ["owner", "second"]


def test_mismatched_or_short_passwords_create_nothing(empty_db, monkeypatch, capsys):
    assert run(empty_db, monkeypatch, "--username", "o", "--full-name", "A", password="long-enough-1\nother-long-1\n") == 1
    assert "do not match" in capsys.readouterr().err
    assert run(empty_db, monkeypatch, "--username", "o", "--full-name", "A", password="short\nshort\n") == 1
    assert "at least" in capsys.readouterr().err
    assert roles(empty_db) == []


def test_a_taken_username_is_refused(legacy_db, monkeypatch, capsys):
    db = legacy_db("real_anonymized")
    migrate(make_settings(db))
    assert run(db, monkeypatch, "--username", "clerk", "--full-name", "X", "--force") == 1
    assert "taken" in capsys.readouterr().err


def test_a_database_that_was_never_migrated_says_so(tmp_path, monkeypatch, capsys):
    assert run(tmp_path / "new.db", monkeypatch, "--username", "o", "--full-name", "A") == 1
    assert "migrate" in capsys.readouterr().err


def test_a_password_over_128_characters_is_refused(empty_db, monkeypatch, capsys):
    long = "x" * 129
    assert run(empty_db, monkeypatch, "--username", "o", "--full-name", "A", password=f"{long}\n{long}\n") == 1
    assert "at most 128" in capsys.readouterr().err
    assert roles(empty_db) == []


def test_force_creates_an_admin_on_a_migrated_copy_who_can_sign_in(legacy_db, monkeypatch):
    db = legacy_db("real_anonymized")
    migrate(make_settings(db))
    assert run(db, monkeypatch, "--username", "owner", "--full-name", "A", "--force") == 0
    with TestClient(create_app(make_settings(db))) as client:
        token = client.get("/api/auth/csrf").json()["csrf_token"]
        r = client.post("/api/auth/login", json={"username": "owner", "password": "a-long-password"},
                        headers={"X-CSRF-Token": token})
        assert r.status_code == 200 and r.json()["user"]["role"] == "admin"
