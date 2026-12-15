"""Server-side sessions, deactivated users, case-insensitive usernames, record versions.

Adds the user_session table (ADR 0003), users.deactivated, a unique index on lower(username),
and an integer version (NOT NULL, 1 for existing rows) on entry and exit (ADR 0004).
The upgrade refuses a database with usernames that differ only in letter case, before it
changes anything.

Revision ID: 0003_sessions_deactivation_versions
Revises: 0002_clerk_workflow_and_audit
"""
import sqlalchemy as sa
from alembic import op

revision = "0003_sessions_deactivation_versions"
down_revision = "0002_clerk_workflow_and_audit"
branch_labels = None
depends_on = None

NAMING = {"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"}


def _refuse_case_clashes(bind) -> None:
    clashes = bind.execute(sa.text(
        "SELECT lower(username) FROM users GROUP BY lower(username) HAVING count(*) > 1")).fetchall()
    if not clashes:
        return
    parts = []
    for (folded,) in clashes:
        names = [r[0] for r in bind.execute(
            sa.text("SELECT username FROM users WHERE lower(username) = :f ORDER BY id"), {"f": folded})]
        parts.append(" / ".join(names))
    raise RuntimeError("Usernames that differ only in letter case: " + "; ".join(parts)
                       + ". Rename or remove all but one of each, then migrate again.")


def upgrade() -> None:
    bind = op.get_bind()
    _refuse_case_clashes(bind)

    op.create_table(
        "user_session",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("ended_at", sa.DateTime()),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_user_session_user_id", "user_session", ["user_id"])

    op.add_column("users", sa.Column("deactivated", sa.Boolean(), nullable=False, server_default=sa.text("0")))
    op.create_index("uq_users_username_lower", "users", [sa.text("lower(username)")], unique=True)

    for table in ("entry", "exit"):
        op.add_column(table, sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")))


def downgrade() -> None:
    op.drop_index("uq_users_username_lower", "users")
    for table in ("exit", "entry"):
        with op.batch_alter_table(table, recreate="always", naming_convention=NAMING) as batch:
            batch.drop_column("version")
    with op.batch_alter_table("users", recreate="always") as batch:
        batch.drop_column("deactivated")
    op.drop_index("ix_user_session_user_id", "user_session")
    op.drop_table("user_session")
