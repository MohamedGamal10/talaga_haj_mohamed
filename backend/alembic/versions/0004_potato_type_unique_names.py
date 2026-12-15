"""Potato type names are unique after normalization (ticket #26).

Adds potato_type.name_normalized (filled from name) with a unique index. The upgrade refuses a
database whose types already collide, before it changes anything; `app.cli migrate` checks the same
thing earlier still, before its backup.

Revision ID: 0004_potato_type_unique_names
Revises: 0003_sessions_deactivation_versions
"""
import re

import sqlalchemy as sa
from alembic import op

revision = "0004_potato_type_unique_names"
down_revision = "0003_sessions_deactivation_versions"
branch_labels = None
depends_on = None

# Frozen copy of app.names.normalize_name as of this revision.
_LETTERS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي"})
_STRIPPED = re.compile("[\u0640\u064b-\u065f\u0670\u06d6-\u06ed]")
_SPACES = re.compile(r"\s+")


def _normalize(name: str) -> str:
    return _SPACES.sub(" ", _STRIPPED.sub("", name).translate(_LETTERS)).strip()


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT id, name FROM potato_type ORDER BY id")).fetchall()
    seen: dict[str, list[str]] = {}
    for type_id, name in rows:
        seen.setdefault(_normalize(name), []).append(f"{type_id}: {name}")
    clashes = [" / ".join(v) for v in seen.values() if len(v) > 1]
    if clashes:
        raise RuntimeError("Potato types with the same name: " + "; ".join(clashes)
                           + ". Rename or remove all but one of each, then migrate again.")

    op.add_column("potato_type", sa.Column("name_normalized", sa.String(100), nullable=False,
                                           server_default=""))
    for type_id, name in rows:
        bind.execute(sa.text("UPDATE potato_type SET name_normalized = :n WHERE id = :i"),
                     {"n": _normalize(name), "i": type_id})
    op.create_index("uq_potato_type_name_normalized", "potato_type", ["name_normalized"], unique=True)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_potato_type_name_normalized")
    with op.batch_alter_table("potato_type", recreate="always") as batch:
        batch.drop_column("name_normalized")
