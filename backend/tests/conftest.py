"""Test harness: every API test runs against a fresh SQLite file built from the
legacy schema (parity/schema.sql) plus one parity fixture, the same data the
legacy goldens were captured on."""
from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.migrations import migrate

ROOT = Path(__file__).resolve().parents[2]
PARITY = ROOT / "parity"
FIXTURES = ("real_anonymized", "edge_cases", "empty")


def build_legacy_db(path: Path, fixture: str) -> Path:
    """A database shaped exactly like legacy/instance/potato_storage.db, holding `fixture`."""
    con = sqlite3.connect(path)
    try:
        con.executescript((PARITY / "schema.sql").read_text(encoding="utf-8"))
        con.executescript((PARITY / "fixtures" / f"{fixture}.sql").read_text(encoding="utf-8"))
        con.commit()
    finally:
        con.close()
    return path


def make_settings(db: Path, **overrides) -> Settings:
    values = {"database_url": f"sqlite:///{db.as_posix()}", "secret_key": "test-secret",
              "cookie_secure": False}  # the test client talks plain http
    values.update(overrides)
    return Settings(_env_file=None, **values)


@pytest.fixture
def legacy_db(tmp_path: Path) -> Callable[[str], Path]:
    def _make(fixture: str = "real_anonymized") -> Path:
        return build_legacy_db(tmp_path / f"{fixture}.db", fixture)

    return _make


@pytest.fixture
def client_for(legacy_db) -> Iterator[Callable[[str], TestClient]]:
    """client_for("edge_cases") -> a TestClient on a fresh DB with that fixture, migrated to head.

    Pass clock=... to control time (session expiry, login rate limit)."""
    opened: list[TestClient] = []

    def _make(fixture: str = "real_anonymized", clock=None, **settings) -> TestClient:
        db_settings = make_settings(legacy_db(fixture), **settings)
        migrate(db_settings)
        client = TestClient(create_app(db_settings, **({"clock": clock} if clock else {})))
        client.__enter__()
        opened.append(client)
        return client

    yield _make
    for client in opened:
        client.__exit__(None, None, None)
