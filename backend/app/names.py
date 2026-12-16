"""Name comparison: two spellings of the same Arabic name are the same name (GLOSSARY, ticket #26).

`normalize_name` is only for comparing and for the unique index; the original spelling is what is stored
and shown."""
from __future__ import annotations

import re
import sqlite3
from collections.abc import Sequence

_LETTERS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي"})
# tatweel (U+0640), Arabic diacritics (U+064B-U+065F, U+0670) and Quranic marks (U+06D6-U+06ED)
_STRIPPED = re.compile("[\u0640\u064b-\u065f\u0670\u06d6-\u06ed]")
_SPACES = re.compile(r"\s+")


def normalize_name(name: str) -> str:
    name = _STRIPPED.sub("", name).translate(_LETTERS)
    return _SPACES.sub(" ", name).strip()


def duplicate_type_groups(con: sqlite3.Connection) -> list[list[tuple[int, str]]]:
    """Potato types whose names normalize to the same name, as groups of (id, original name).
    Works on a plain sqlite3 connection so it can run before anything is migrated."""
    if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='potato_type'").fetchone():
        return []
    groups: dict[str, list[tuple[int, str]]] = {}
    for type_id, name in con.execute("SELECT id, name FROM potato_type ORDER BY id"):
        groups.setdefault(normalize_name(name), []).append((type_id, name))
    return [g for g in groups.values() if len(g) > 1]


def describe_duplicates(groups: Sequence[Sequence[tuple[int, str]]]) -> str:
    return "; ".join(" / ".join(f"{i}: {n}" for i, n in g) for g in groups)
