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
    values = {"database_url": f"sqlite:///{db.as_posix()}", "secret_key": "test-secret", "testing": True}
    values.update(overrides)
    return Settings(**values)


@pytest.fixture
def legacy_db(tmp_path: Path) -> Callable[[str], Path]:
    def _make(fixture: str = "real_anonymized") -> Path:
        return build_legacy_db(tmp_path / f"{fixture}.db", fixture)

    return _make


@pytest.fixture
def client_for(legacy_db) -> Iterator[Callable[[str], TestClient]]:
    """client_for("edge_cases") -> a TestClient on a fresh DB with that fixture."""
    opened: list[TestClient] = []

    def _make(fixture: str = "real_anonymized") -> TestClient:
        client = TestClient(create_app(make_settings(legacy_db(fixture))))
        client.__enter__()
        opened.append(client)
        return client

    yield _make
    for client in opened:
        client.__exit__(None, None, None)
