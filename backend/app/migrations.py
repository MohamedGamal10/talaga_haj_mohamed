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
from app.names import describe_duplicates, duplicate_type_groups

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
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = backup_dir / f"{db.stem}-pre-migrate-{timestamp}{db.suffix}"
    attempt = 1
    while target.exists():
        attempt += 1
        target = backup_dir / f"{db.stem}-pre-migrate-{timestamp}-{attempt}{db.suffix}"
    source = sqlite3.connect(db)
    dest = sqlite3.connect(target)
    try:
        source.backup(dest)
    finally:
        dest.close()
        source.close()
    return target


BASELINE_TABLES = ("users", "seller", "buyer", "potato_type", "entry", "exit")


def _existing_baseline_tables(db: Path) -> list[str]:
    con = sqlite3.connect(db)
    try:
        names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        con.close()
    return [t for t in BASELINE_TABLES if t in names]


class MigrationError(RuntimeError):
    pass


def _refuse_duplicate_types(db: Path) -> None:
    """Potato types now have unique names (normalized). Nothing is merged or renamed for the operator:
    a database that already holds two spellings of one name is refused, untouched, with the list."""
    if "potato_type" not in _existing_baseline_tables(db):
        return
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        groups = duplicate_type_groups(con)
    finally:
        con.close()
    if groups:
        raise MigrationError(
            "These Potato types have the same name once spelling differences are ignored (id: name): "
            + describe_duplicates(groups) + ". Rename or remove all but one of each by hand, then run "
            "migrate again. Nothing was changed and no backup was made.")


@dataclass
class MigrationResult:
    before: str | None
    after: str
    backup: Path | None  # None when nothing was changed or the database did not exist yet
    fresh: bool = False  # the database had no tables and was created at head


def migrate(settings: Settings) -> MigrationResult:
    """Bring the database to the latest revision without losing data.

    A legacy database (tables, but nothing recorded in alembic_version) is stamped at the
    baseline first. A snapshot is written before any change; if the database is already
    at head nothing is touched and no snapshot is made."""
    url = settings.database_url
    db = database_path(url)
    head = head_revision()
    if db.exists():
        _refuse_duplicate_types(db)  # first, before anything (even opening it through SQLAlchemy) can change the file
    before = current_revision(url) if db.exists() else None
    if before == head:
        return MigrationResult(before, head, None)

    legacy_tables = _existing_baseline_tables(db) if before is None and db.exists() else []
    if legacy_tables and len(legacy_tables) != len(BASELINE_TABLES):
        missing = [t for t in BASELINE_TABLES if t not in legacy_tables]
        raise MigrationError(
            f"{db} has only some of the legacy tables (missing {', '.join(missing)}) and no recorded "
            "revision, so it is not a database this app can migrate. Nothing was changed.")

    backup: Path | None = None
    if db.exists() and db.stat().st_size > 0:
        backup = backup_database(db, settings.backup_dir or db.resolve().parent / "backups")
    try:
        if legacy_tables:
            stamp(url, BASELINE)
        upgrade(url, "head")
    except Exception as exc:
        # SQLite DDL is not transactional here, so the file may be half migrated.
        where = f" Restore from the backup {backup}." if backup else ""
        raise MigrationError(f"{exc}{where}") from exc
    return MigrationResult(before, head, backup, fresh=before is None and not legacy_tables)


def downgrade(database_url: str, revision: str) -> None:
    command.downgrade(alembic_config(database_url), revision)
