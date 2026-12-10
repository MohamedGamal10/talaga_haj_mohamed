"""The Alembic baseline must describe the legacy database exactly, so the real
potato_storage.db (built by db.create_all(), never by Alembic) can be stamped."""
import sqlite3
from pathlib import Path

from app.migrations import current_revision, stamp, upgrade
from tests.conftest import PARITY

BASELINE = "0001_legacy_baseline"


def describe(db: Path) -> dict:
    """Tables, columns (name, type, not null, default, pk), foreign keys and unique indexes."""
    con = sqlite3.connect(db)
    try:
        tables = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        out = {}
        for t in tables:
            cols = [(c[1], c[2].upper(), c[3], c[4], c[5]) for c in con.execute(f"PRAGMA table_info('{t}')")]
            fks = sorted((f[3], f[2], f[4]) for f in con.execute(f"PRAGMA foreign_key_list('{t}')"))
            uniques = sorted(
                tuple(c[2] for c in con.execute(f"PRAGMA index_info('{i[1]}')"))
                for i in con.execute(f"PRAGMA index_list('{t}')") if i[2]
            )
            out[t] = {"columns": cols, "foreign_keys": fks, "unique": uniques}
        return out
    finally:
        con.close()


def test_baseline_builds_exactly_the_legacy_schema(tmp_path):
    from_alembic = tmp_path / "alembic.db"
    upgrade(f"sqlite:///{from_alembic.as_posix()}", BASELINE)

    from_legacy = tmp_path / "legacy.db"
    con = sqlite3.connect(from_legacy)
    con.executescript((PARITY / "schema.sql").read_text(encoding="utf-8"))
    con.close()

    assert describe(from_alembic) == describe(from_legacy)


def test_a_legacy_database_can_be_stamped_at_the_baseline(legacy_db):
    db = legacy_db("real_anonymized")
    url = f"sqlite:///{db.as_posix()}"
    assert current_revision(url) is None  # the legacy alembic_version table is empty

    stamp(url, BASELINE)

    assert current_revision(url) == BASELINE
    con = sqlite3.connect(db)
    assert con.execute("SELECT count(*) FROM entry").fetchone()[0] == 8  # data untouched
    con.close()
