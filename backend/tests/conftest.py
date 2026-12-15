"""Test harness: every API test runs against a fresh SQLite file built from the
legacy schema (parity/schema.sql) plus one parity fixture, the same data the
legacy goldens were captured on."""
from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from sqlalchemy.engine import make_url
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.migrations import migrate
from app.names import duplicate_type_groups, normalize_name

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


def rename_duplicate_types(db: Path) -> list[tuple[int, str]]:
    """Give the later twin of every Potato type with a repeated (normalized) name a temporary distinct name.

    edge_cases holds types 1 and 3, both سبونتا, and the difference-3 tests need them. `migrate` refuses such a
    database and the unique index forbids them, so test setup renames, migrates, then restores_duplicate_types."""
    if not db.exists():
        return []
    con = sqlite3.connect(db)
    try:
        twins = [t for group in duplicate_type_groups(con) for t in group[1:]]
        for type_id, name in twins:
            con.execute("UPDATE potato_type SET name = ? WHERE id = ?", (f"{name} (temp {type_id})", type_id))
        con.commit()
    finally:
        con.close()
    return twins


def restore_duplicate_types(db: Path, twins: list[tuple[int, str]]) -> None:
    """Drop the unique index and put the original names back: a migrated copy as it was before the rule."""
    if not twins:
        return
    con = sqlite3.connect(db)
    try:
        con.execute("DROP INDEX IF EXISTS uq_potato_type_name_normalized")
        for type_id, name in twins:
            con.execute("UPDATE potato_type SET name = ?, name_normalized = ? WHERE id = ?",
                        (name, normalize_name(name), type_id))
        con.commit()
    finally:
        con.close()


def migrate_keeping_duplicate_types(settings: Settings) -> None:
    db = Path(make_url(settings.database_url).database or "")
    twins = rename_duplicate_types(db)
    migrate(settings)
    restore_duplicate_types(db, twins)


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
        migrate_keeping_duplicate_types(db_settings)
        client = TestClient(create_app(db_settings, **({"clock": clock} if clock else {})))
        client.__enter__()
        opened.append(client)
        return client

    yield _make
    for client in opened:
        client.__exit__(None, None, None)


@pytest.fixture(scope="session")
def shared_client(tmp_path_factory) -> Iterator[Callable[[str], TestClient]]:
    """shared_client("edge_cases") -> one TestClient per fixture for the whole run, already signed in as the
    accountant, on a migrated DB. READ-ONLY: use it only for tests that never write (no seeding, no POST/PUT);
    tests that write take `client_for`, which builds a fresh DB each time."""
    from tests.helpers import login_as

    clients: dict[str, TestClient] = {}

    def _get(fixture: str = "real_anonymized") -> TestClient:
        if fixture not in clients:
            db_settings = make_settings(build_legacy_db(tmp_path_factory.mktemp(fixture) / f"{fixture}.db", fixture))
            migrate_keeping_duplicate_types(db_settings)
            client = TestClient(create_app(db_settings))
            client.__enter__()
            login_as(client, "accountant")
            clients[fixture] = client
        return clients[fixture]

    yield _get
    for client in clients.values():
        client.__exit__(None, None, None)
