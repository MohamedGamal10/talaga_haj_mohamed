"""Run Alembic from code (tests, the migrate CLI) without needing alembic.ini on the path."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.engine import make_url

from app.config import Settings
from app.db import make_engine

BACKEND = Path(__file__).resolve().parents[1]


def alembic_config(database_url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option("sqlalchemy.url", database_url)
    return cfg


def upgrade(database_url: str, revision: str = "head") -> None:
    command.upgrade(alembic_config(database_url), revision)


def stamp(database_url: str, revision: str) -> None:
    command.stamp(alembic_config(database_url), revision)


def current_revision(database_url: str) -> str | None:
    engine = make_engine(database_url)
    try:
        with engine.connect() as con:
            return MigrationContext.configure(con).get_current_revision()
    finally:
        engine.dispose()


BASELINE = "0001_legacy_baseline"


def head_revision() -> str:
    head = ScriptDirectory.from_config(alembic_config("sqlite://")).get_current_head()
    assert head is not None
    return head


def database_path(database_url: str) -> Path:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or not url.database:
        raise ValueError(f"migrate only supports a SQLite file database, got {database_url!r}")
    return Path(url.database)


def backup_database(db: Path, backup_dir: Path) -> Path:
    """A consistent snapshot through the SQLite backup API (never a raw file copy)."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp_text = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = backup_dir / f"{db.stem}-pre-migrate-{stamp_text}{db.suffix}"
    n = 1
    while target.exists():
        n += 1
        target = backup_dir / f"{db.stem}-pre-migrate-{stamp_text}-{n}{db.suffix}"
    source = sqlite3.connect(db)
    dest = sqlite3.connect(target)
    try:
        source.backup(dest)
    finally:
        dest.close()
        source.close()
    return target


def _has_table(db: Path, name: str) -> bool:
    con = sqlite3.connect(db)
    try:
        return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None
    finally:
        con.close()


@dataclass
class MigrationResult:
    before: str | None
    after: str
    backup: Path | None  # None when nothing was changed or the database did not exist yet


def migrate(settings: Settings) -> MigrationResult:
    """Bring the database to the latest revision without losing data.

    A legacy database (tables, but nothing recorded in alembic_version) is stamped at the
    baseline first. A snapshot is written before any change; if the database is already
    at head nothing is touched and no snapshot is made."""
    url = settings.database_url
    db = database_path(url)
    head = head_revision()
    before = current_revision(url) if db.exists() else None
    if before == head:
        return MigrationResult(before, head, None)

    backup: Path | None = None
    if db.exists() and db.stat().st_size > 0:
        backup = backup_database(db, settings.backup_dir or db.resolve().parent / "backups")
    if before is None and db.exists() and _has_table(db, "users"):
        stamp(url, BASELINE)
    upgrade(url, "head")
    return MigrationResult(before, head, backup)
