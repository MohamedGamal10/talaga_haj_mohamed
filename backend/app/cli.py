"""Command line for running the app's one-off jobs: python -m app.cli <command>.

Settings come from TALAGA_* env vars / backend/.env, like the server. Add a command by
registering a function in COMMANDS."""
from __future__ import annotations

import argparse
import getpass
import json
import sys
from collections.abc import Callable, Sequence

from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.auth.ratelimit import normalize_username
from app.auth.passwords import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH, hash_password
from app.config import Settings
from app.db import make_engine, make_sessionmaker
from app.migrations import migrate
from app.models import User, utcnow
from app.permissions import ACTIVE_ADMINS, ADMIN


def has_usable_admin(settings: Settings) -> bool:
    """An Admin who can sign in: role admin and an Argon2 hash, not deactivated."""
    engine = make_engine(settings.database_url)
    try:
        with make_sessionmaker(engine)() as db:
            hashes = db.scalars(select(User.password_hash).where(*ACTIVE_ADMINS))
            return any(h.startswith("$argon2") for h in hashes)
    finally:
        engine.dispose()


def cmd_migrate(settings: Settings, _args: argparse.Namespace) -> int:
    result = migrate(settings)
    if result.backup is None and result.before == result.after:
        print(f"Already at {result.after}; nothing to do.")
    elif result.fresh:
        print(f"New database created at {result.after}.")
    else:
        if result.backup:
            print(f"Backup written: {result.backup}")
        print(f"Migrated {result.before or 'legacy database'} -> {result.after}")
    if not has_usable_admin(settings):
        print("No Admin with a usable password exists (old passwords are not accepted). "
              "Run: python -m app.cli create-admin --username NAME --full-name \"NAME\" "
              "(add --force if the database already holds users).")
    return 0


def read_new_password() -> str:
    """Typed twice at a terminal; piped in as two lines when stdin is not a terminal (scripts, tests)."""
    if sys.stdin.isatty():
        first, second = getpass.getpass("Password: "), getpass.getpass("Password again: ")
    else:
        first, second = sys.stdin.readline().rstrip("\r\n"), sys.stdin.readline().rstrip("\r\n")
    if first != second:
        raise ValueError("the two passwords do not match")
    if len(first) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"the password must be at least {MIN_PASSWORD_LENGTH} characters")
    if len(first) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"the password must be at most {MAX_PASSWORD_LENGTH} characters")
    return first


def cmd_create_admin(settings: Settings, args: argparse.Namespace) -> int:
    username, full_name = args.username.strip(), args.full_name.strip()
    if not username or not full_name:
        raise ValueError("--username and --full-name must not be empty")
    engine = make_engine(settings.database_url)
    try:
        with make_sessionmaker(engine)() as db:
            try:
                admins = db.scalar(select(func.count()).select_from(User).where(*ACTIVE_ADMINS))
                taken = db.scalar(select(func.count()).select_from(User).where(func.lower(User.username) == normalize_username(username)))
            except OperationalError as exc:
                raise RuntimeError("the database is not set up yet; run the migrate command first") from exc
            if admins and not args.force:
                raise RuntimeError("an Admin already exists; use --force to add another one")
            if taken:
                raise RuntimeError(f"the username {username!r} is already taken")
            password = read_new_password()
            db.add(User(username=username, full_name=full_name, role=ADMIN, password_hash=hash_password(password),
                        must_change_password=False, created_at=utcnow()))
            db.commit()
    finally:
        engine.dispose()
    print(f"Admin {username!r} created.")
    return 0


def cmd_openapi(settings: Settings, _args: argparse.Namespace) -> int:
    """Print the API's OpenAPI document as JSON (the frontend generates its types from it). Needs no database."""
    from app.main import create_app

    app = create_app(settings.model_copy(update={"database_url": "sqlite://", "secret_key": settings.secret_key or "openapi",
                                                  "frontend_dist": None}))
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    print(json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def _migrate_args(_parser: argparse.ArgumentParser) -> None:
    pass


def _create_admin_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--username", required=True)
    parser.add_argument("--full-name", required=True)
    parser.add_argument("--force", action="store_true", help="create another Admin even though one exists")


# name -> (help text, function, adds its arguments to the sub-parser)
COMMANDS: dict[str, tuple[str, Callable[[Settings, argparse.Namespace], int], Callable[[argparse.ArgumentParser], None]]] = {
    "migrate": ("Back up the database, then upgrade it to the latest revision", cmd_migrate, _migrate_args),
    "openapi": ("Print the OpenAPI document as JSON", cmd_openapi, _migrate_args),
    "create-admin": ("Create the first Admin (the password is asked for twice)", cmd_create_admin, _create_admin_args),
}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, (help_text, _, add_args) in COMMANDS.items():
        add_args(sub.add_parser(name, help=help_text))
    args = parser.parse_args(argv)
    try:
        return COMMANDS[args.command][1](Settings(), args)
    except Exception as exc:  # a clear one-line failure, not a traceback, for the person at the console
        print(f"{args.command} failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
