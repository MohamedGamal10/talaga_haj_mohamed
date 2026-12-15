"""Revision 0003: sessions table, deactivated flag, case-insensitive usernames, record versions."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from app.cli import main
from app.migrations import current_revision, downgrade, head_revision, upgrade
from tests.conftest import FIXTURES
from tests.test_migrate import run_migrate, stock, table_rows

PREVIOUS = "0002_clerk_workflow_and_audit"
THIS = "0003_sessions_deactivation_versions"


def url(db: Path) -> str:
    return f"sqlite:///{db.as_posix()}"


def at_0002(legacy_db, fixture: str) -> Path:
    db = legacy_db(fixture)
    assert run_migrate_to(db, PREVIOUS)
    return db


def run_migrate_to(db: Path, revision: str) -> bool:
    from app.migrations import BASELINE, stamp
    stamp(url(db), BASELINE)
    upgrade(url(db), revision)
    return current_revision(url(db)) == revision


@pytest.mark.parametrize("fixture", FIXTURES)
def test_upgrade_keeps_data_and_sets_every_version_to_one(legacy_db, fixture, monkeypatch):
    db = at_0002(legacy_db, fixture)
    counts = {t: len(table_rows(db, t)) for t in ("entry", "exit", "users")}
    before_stock = stock(db, by_chamber=True)

    assert run_migrate(db, monkeypatch) == 0

    assert current_revision(url(db)) == head_revision()  # at least this revision; later ones follow
    assert {t: len(table_rows(db, t)) for t in counts} == counts
    assert stock(db, by_chamber=True) == before_stock
    for table in ("entry", "exit"):
        assert {r[0] for r in table_rows(db, table, "version")} <= {1}
    assert {r[0] for r in table_rows(db, "users", "deactivated")} <= {0}
    assert table_rows(db, "user_session") == []


def test_a_username_differing_only_in_case_cannot_be_inserted(legacy_db, monkeypatch):
    db = legacy_db("empty")
    run_migrate(db, monkeypatch)
    con = sqlite3.connect(db)
    try:
        con.execute("INSERT INTO users (full_name, username, password_hash, role) VALUES ('A', 'Ahmed', 'x', 'clerk')")
        with pytest.raises(sqlite3.IntegrityError):
            con.execute("INSERT INTO users (full_name, username, password_hash, role) VALUES ('B', 'ahmed', 'x', 'clerk')")
    finally:
        con.close()


def test_upgrade_refuses_clashing_usernames_names_them_and_changes_nothing(legacy_db, monkeypatch, capsys):
    db = at_0002(legacy_db, "empty")
    con = sqlite3.connect(db)
    con.executemany("INSERT INTO users (full_name, username, password_hash, role) VALUES ('N', ?, 'x', 'clerk')",
                    [("Sara",), ("sara",), ("other",)])
    con.commit()
    con.close()

    assert run_migrate(db, monkeypatch) != 0

    out = capsys.readouterr()
    assert "Sara" in out.out + out.err and "sara" in out.out + out.err
    assert current_revision(url(db)) == PREVIOUS
    con = sqlite3.connect(db)
    names = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    cols = [r[1] for r in con.execute("PRAGMA table_info('users')")]
    con.close()
    assert "user_session" not in names and "deactivated" not in cols


@pytest.mark.parametrize("fixture", FIXTURES)
def test_downgrade_to_0002_works(legacy_db, fixture, monkeypatch):
    db = at_0002(legacy_db, fixture)
    before_stock = stock(db, by_chamber=True)
    entries = table_rows(db, "entry")
    run_migrate(db, monkeypatch)

    downgrade(url(db), PREVIOUS)

    assert current_revision(url(db)) == PREVIOUS
    assert table_rows(db, "entry") == entries
    assert stock(db, by_chamber=True) == before_stock
    con = sqlite3.connect(db)
    assert "version" not in [r[1] for r in con.execute("PRAGMA table_info('entry')")]
    assert "user_session" not in {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    con.close()
    from tests.conftest import rename_duplicate_types, restore_duplicate_types
    twins = rename_duplicate_types(db)  # edge_cases' twin types would stop revision 0004
    upgrade(url(db), "head")  # and it can go up again
    restore_duplicate_types(db, twins)
