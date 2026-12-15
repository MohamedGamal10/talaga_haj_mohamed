"""Revision 0004 and the migrate command's refusal: Potato type names must be unique after normalization."""
from __future__ import annotations

import sqlite3

import pytest

from app.migrations import current_revision, downgrade, head_revision, upgrade
from tests.conftest import FIXTURES
from tests.test_migrate import rows, run_migrate, table_rows
from tests.test_migration_0003 import url

THIS = "0004_potato_type_unique_names"
PREVIOUS = "0003_sessions_deactivation_versions"


def test_migrate_refuses_duplicate_types_before_any_change_and_lists_them(legacy_db, monkeypatch, capsys):
    db = legacy_db("edge_cases")
    original = db.read_bytes()

    assert run_migrate(db, monkeypatch, strict=True) == 1

    err = capsys.readouterr().err
    assert "1" in err and "3" in err and err.count("سبونتا") >= 2  # ids and original names
    assert db.read_bytes() == original  # nothing stamped, nothing upgraded
    assert not (db.parent / "backups").exists()  # not even a backup
    assert rows(db, "SELECT * FROM alembic_version") == []  # not stamped


def test_spellings_that_only_normalize_alike_are_listed_too(legacy_db, monkeypatch, capsys):
    db = legacy_db("empty")
    con = sqlite3.connect(db)
    con.execute("INSERT INTO potato_type (name) VALUES ('كارة'), ('كاره'), ('ســبونتا'), ('سبونتا'), ('ليدي')")
    con.commit()
    con.close()
    assert run_migrate(db, monkeypatch, strict=True) == 1
    err = capsys.readouterr().err
    assert "كارة" in err and "كاره" in err and "ســبونتا" in err and "ليدي" not in err


def test_after_the_operator_renames_one_the_migration_goes_through(legacy_db, monkeypatch):
    db = legacy_db("edge_cases")
    assert run_migrate(db, monkeypatch, strict=True) == 1
    con = sqlite3.connect(db)
    con.execute("UPDATE potato_type SET name = 'سبونتا ٢' WHERE id = 3")
    con.commit()
    con.close()
    assert run_migrate(db, monkeypatch, strict=True) == 0
    assert current_revision(url(db)) == head_revision()
    assert dict(rows(db, "SELECT id, name FROM potato_type")) [3] == "سبونتا ٢"  # nothing was merged or renamed by us


def test_a_database_already_at_an_older_revision_is_refused_too(legacy_db, monkeypatch, capsys):
    from app.migrations import BASELINE, stamp
    db = legacy_db("edge_cases")
    stamp(url(db), BASELINE)
    upgrade(url(db), PREVIOUS)
    assert run_migrate(db, monkeypatch, strict=True) == 1
    assert current_revision(url(db)) == PREVIOUS
    assert "3" in capsys.readouterr().err


def test_the_revision_itself_refuses_when_run_directly(legacy_db):
    from app.migrations import BASELINE, stamp
    db = legacy_db("edge_cases")
    stamp(url(db), BASELINE)
    upgrade(url(db), PREVIOUS)
    with pytest.raises(RuntimeError, match="same name"):
        upgrade(url(db), THIS)
    assert current_revision(url(db)) == PREVIOUS


@pytest.mark.parametrize("fixture", [f for f in FIXTURES if f != "edge_cases"])
def test_upgrade_fills_the_normalized_name_and_keeps_data(legacy_db, fixture, monkeypatch):
    db = legacy_db(fixture)
    before = table_rows(db, "potato_type", "id, name")
    assert run_migrate(db, monkeypatch, strict=True) == 0
    assert table_rows(db, "potato_type", "id, name") == before
    names = dict(table_rows(db, "potato_type", "name, name_normalized"))
    assert set(names) == {n for _, n in before}
    assert all(v == v.strip() and "ة" not in v for v in names.values())


def test_the_unique_index_exists_and_downgrade_removes_it_and_the_column(legacy_db, monkeypatch):
    db = legacy_db("real_anonymized")
    assert run_migrate(db, monkeypatch, strict=True) == 0
    con = sqlite3.connect(db)
    assert "uq_potato_type_name_normalized" in {r[1] for r in con.execute("PRAGMA index_list('potato_type')")}
    con.close()
    downgrade(url(db), PREVIOUS)
    con = sqlite3.connect(db)
    assert "name_normalized" not in [r[1] for r in con.execute("PRAGMA table_info('potato_type')")]
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    con.close()
    upgrade(url(db), "head")
    assert current_revision(url(db)) == head_revision()
