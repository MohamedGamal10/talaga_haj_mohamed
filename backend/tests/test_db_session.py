"""ADR 0004: a write session holds SQLite's write lock from its first statement."""
from __future__ import annotations

import sqlite3

import pytest
from sqlalchemy import text

from tests.conftest import make_settings
from app.main import create_app
from app.migrations import migrate


@pytest.fixture
def app(legacy_db):
    settings = make_settings(legacy_db("empty"))
    migrate(settings)
    return create_app(settings), settings.database_url.removeprefix("sqlite:///")


def _raw(path: str) -> sqlite3.Connection:
    return sqlite3.connect(path, timeout=0.2)


def test_write_session_blocks_other_writers_after_a_plain_read(app):
    application, path = app
    with application.state.sessionmaker() as db:
        db.execute(text("SELECT count(*) FROM users")).scalar()
        other = _raw(path)
        with pytest.raises(sqlite3.OperationalError, match="locked|busy"):
            other.execute("INSERT INTO potato_type (name) VALUES ('x')")
        db.commit()
        other.execute("INSERT INTO potato_type (name) VALUES ('x')")
        other.commit()
        other.close()


def test_read_session_does_not_block_writers(app):
    application, path = app
    with application.state.read_sessionmaker() as db:
        db.execute(text("SELECT count(*) FROM users")).scalar()
        other = _raw(path)
        other.execute("INSERT INTO potato_type (name) VALUES ('y')")
        other.commit()
        other.close()


def test_rollback_releases_the_lock(app):
    application, path = app
    with application.state.sessionmaker() as db:
        db.execute(text("SELECT 1")).scalar()
        db.rollback()
        other = _raw(path)
        other.execute("INSERT INTO potato_type (name) VALUES ('z')")
        other.commit()
        other.close()
