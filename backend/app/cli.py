"""Command line for running the app's one-off jobs: python -m app.cli <command>.

Settings come from TALAGA_* env vars / backend/.env, like the server. Add a command by
registering a function in COMMANDS."""
from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence

from app.config import Settings
from app.migrations import migrate


def cmd_migrate(settings: Settings) -> int:
    result = migrate(settings)
    if result.backup is None and result.before == result.after:
        print(f"Already at {result.after}; nothing to do.")
    elif result.fresh:
        print(f"New database created at {result.after}.")
    else:
        if result.backup:
            print(f"Backup written: {result.backup}")
        print(f"Migrated {result.before or 'legacy database'} -> {result.after}")
    return 0


COMMANDS: dict[str, tuple[str, Callable[[Settings], int]]] = {
    "migrate": ("Back up the database, then upgrade it to the latest revision", cmd_migrate),
}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, (help_text, _) in COMMANDS.items():
        sub.add_parser(name, help=help_text)
    args = parser.parse_args(argv)
    try:
        return COMMANDS[args.command][1](Settings())
    except Exception as exc:  # a clear one-line failure, not a traceback, for the person at the console
        print(f"{args.command} failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
