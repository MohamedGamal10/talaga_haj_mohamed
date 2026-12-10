"""Clerk workflow, audit log, UUIDs, date-only dates, RESTRICT foreign keys.

Entry/Exit get created_by, updated_at, uuid (unique) and source; Exit gets
review_status and its price columns become nullable (a clerk's exit has no
price yet). Users get must_change_password and the role `viewer` becomes
`clerk`. Every foreign key becomes ON DELETE RESTRICT, dates become date-only,
every date and foreign key column gets an index, and audit_log is added.

created_by is nullable: legacy rows get the user named `admin`, and if no such
user exists (a database whose admin was deleted) they keep NULL instead of the
migration failing halfway.

Revision ID: 0002_clerk_workflow_and_audit
Revises: 0001_legacy_baseline
"""
import uuid

import sqlalchemy as sa
from alembic import op

revision = "0002_clerk_workflow_and_audit"
down_revision = "0001_legacy_baseline"
branch_labels = None
depends_on = None

# Lets batch mode find and replace the legacy FKs, which have no names.
NAMING = {"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"}
ENTRY_FKS = {"seller_id": "seller", "potato_type_id": "potato_type", "created_by": "users"}
EXIT_FKS = {"buyer_id": "buyer", "seller_id": "seller", "potato_type_id": "potato_type", "created_by": "users"}
ENTRY_INDEXES = ("date", "seller_id", "potato_type_id", "created_by")
EXIT_INDEXES = ("date", "buyer_id", "seller_id", "potato_type_id", "created_by", "review_status")
PRICE_TYPE = sa.Numeric(14, 4)  # SQLite keeps legacy values like 2589.9741 exactly as stored


def _fk_violations(bind) -> list:
    return bind.execute(sa.text("PRAGMA foreign_key_check")).fetchall()


def _refuse_bad_dates(bind) -> None:
    for table in ("entry", "exit"):
        bad = bind.execute(sa.text(
            f'SELECT id FROM "{table}" WHERE "date" IS NULL OR length("date") < 10 '
            f'OR date(substr("date", 1, 10)) IS NOT substr("date", 1, 10)')).fetchall()
        if bad:
            raise RuntimeError(f"{table} rows {[r[0] for r in bad]} have a date that is not YYYY-MM-DD...; fix them first")


def _fill_new_columns_and_trim_dates(bind, table: str) -> None:
    """Plain ADD COLUMNs plus the data fill, so the rebuild below can make them NOT NULL."""
    op.add_column(table, sa.Column("uuid", sa.String(36)))
    op.add_column(table, sa.Column("created_by", sa.Integer()))
    for (row_id,) in bind.execute(sa.text(f'SELECT id FROM "{table}"')).fetchall():
        bind.execute(sa.text(f'UPDATE "{table}" SET uuid = :u WHERE id = :i'), {"u": str(uuid.uuid4()), "i": row_id})
    # Legacy datetimes are Cairo midnight (or a time on the same day): keep the calendar date as written.
    bind.execute(sa.text(f'UPDATE "{table}" SET "date" = substr("date", 1, 10)'))
    bind.execute(sa.text(f'UPDATE "{table}" SET created_by = (SELECT id FROM users WHERE username = \'admin\')'))


def _rebuild(bind, table: str, fks: dict[str, str], is_exit: bool) -> None:
    # Batch mode copies a changed column through CAST(... AS DATE), and SQLite's numeric cast
    # turns '2025-05-12' into 2025. Park the date-only text and put it back after the rebuild.
    bind.execute(sa.text(f'CREATE TEMP TABLE _dates_{table} AS SELECT id, "date" FROM "{table}"'))
    with op.batch_alter_table(table, recreate="always", naming_convention=NAMING) as batch:
        batch.alter_column("date", existing_type=sa.DateTime(), type_=sa.Date(), existing_nullable=False)
        batch.alter_column("uuid", existing_type=sa.String(36), nullable=False)
        batch.add_column(sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")))
        batch.add_column(sa.Column("source", sa.String(10), nullable=False, server_default="server"))
        batch.create_unique_constraint(f"uq_{table}_uuid", ["uuid"])
        batch.create_check_constraint(f"ck_{table}_source", "source IN ('server', 'offline')")
        if is_exit:
            batch.add_column(sa.Column("review_status", sa.String(20), nullable=False, server_default="none"))
            batch.create_check_constraint("ck_exit_review_status", "review_status IN ('none', 'awaiting', 'awaiting_edited')")
            batch.alter_column("price_per_unit", existing_type=sa.Float(), type_=PRICE_TYPE, nullable=True)
            batch.alter_column("total_price", existing_type=sa.Float(), type_=PRICE_TYPE, nullable=True)
        for column, parent in fks.items():
            name = f"fk_{table}_{column}_{parent}"
            if column != "created_by":  # created_by has no FK yet
                batch.drop_constraint(name, type_="foreignkey")
            batch.create_foreign_key(name, parent, [column], ["id"], ondelete="RESTRICT")
    bind.execute(sa.text(f'UPDATE "{table}" SET "date" = (SELECT d."date" FROM _dates_{table} d WHERE d.id = "{table}".id)'))
    bind.execute(sa.text(f"DROP TABLE _dates_{table}"))


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite" and (bad := _fk_violations(bind)):
        raise RuntimeError(f"foreign key violations in the database, fix them before migrating: {bad[:5]}")
    _refuse_bad_dates(bind)

    for table in ("entry", "exit"):
        _fill_new_columns_and_trim_dates(bind, table)

    bind.execute(sa.text("UPDATE users SET role = 'clerk' WHERE role = 'viewer'"))
    op.add_column("users", sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.text("0")))
    bind.execute(sa.text("UPDATE users SET must_change_password = 1 WHERE username = 'admin'"))

    _rebuild(bind, "entry", ENTRY_FKS, is_exit=False)
    _rebuild(bind, "exit", EXIT_FKS, is_exit=True)

    for column in ENTRY_INDEXES:
        op.create_index(f"ix_entry_{column}", "entry", [column])
    for column in EXIT_INDEXES:
        op.create_index(f"ix_exit_{column}", "exit", [column])

    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("record_type", sa.String(40), nullable=False),
        sa.Column("record_id", sa.Integer()),
        sa.Column("old_values", sa.JSON()),
        sa.Column("new_values", sa.JSON()),
    )
    op.create_index("ix_audit_log_at", "audit_log", ["at"])
    op.create_index("ix_audit_log_user_id", "audit_log", ["user_id"])
    op.create_index("ix_audit_log_record", "audit_log", ["record_type", "record_id"])


def _restore_baseline(bind, table: str, columns: list[sa.Column], fks: list[sa.ForeignKeyConstraint], date_sql: str) -> None:
    old = f"_{table}_v2"
    op.rename_table(table, old)
    op.create_table(table, *columns, sa.PrimaryKeyConstraint("id"), *fks)
    names = ", ".join(f'"{c.name}"' for c in columns)
    select = names.replace('"date"', date_sql)
    bind.execute(sa.text(f'INSERT INTO "{table}" ({names}) SELECT {select} FROM "{old}"'))
    op.drop_table(old)


def downgrade() -> None:
    bind = op.get_bind()
    if bind.execute(sa.text('SELECT count(*) FROM "exit" WHERE price_per_unit IS NULL OR total_price IS NULL')).scalar():
        raise RuntimeError("Cannot downgrade: some exits have no price yet (clerk exits awaiting review). Price them first.")

    for index in ("ix_audit_log_record", "ix_audit_log_user_id", "ix_audit_log_at"):
        op.drop_index(index, "audit_log")
    op.drop_table("audit_log")

    legacy_date = "substr(\"date\", 1, 10) || ' 00:00:00.000000'"  # the format the legacy app parses
    _restore_baseline(bind, "entry", [
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("seller_id", sa.Integer(), nullable=False),
        sa.Column("potato_type_id", sa.Integer(), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.Column("sacks_count", sa.Integer(), nullable=False),
        sa.Column("truck_number", sa.String(20)),
        sa.Column("chamber_number", sa.Integer(), nullable=False),
        sa.Column("date", sa.DateTime(), nullable=False),
        sa.Column("notes", sa.Text()),
    ], [sa.ForeignKeyConstraint(["seller_id"], ["seller.id"]),
        sa.ForeignKeyConstraint(["potato_type_id"], ["potato_type.id"])], legacy_date)
    _restore_baseline(bind, "exit", [
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("buyer_id", sa.Integer(), nullable=False),
        sa.Column("seller_id", sa.Integer(), nullable=False),
        sa.Column("potato_type_id", sa.Integer(), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.Column("price_per_unit", sa.Float(), nullable=False),
        sa.Column("total_price", sa.Float(), nullable=False),
        sa.Column("sacks_count", sa.Integer(), nullable=False),
        sa.Column("chamber_number", sa.Integer(), nullable=False),
        sa.Column("date", sa.DateTime(), nullable=False),
        sa.Column("notes", sa.Text()),
    ], [sa.ForeignKeyConstraint(["buyer_id"], ["buyer.id"]),
        sa.ForeignKeyConstraint(["seller_id"], ["seller.id"]),
        sa.ForeignKeyConstraint(["potato_type_id"], ["potato_type.id"])], legacy_date)

    # Accountants did not exist before; the legacy app only knows admin and viewer.
    bind.execute(sa.text("UPDATE users SET role = 'viewer' WHERE role IN ('clerk', 'accountant')"))
    with op.batch_alter_table("users", recreate="always") as batch:
        batch.drop_column("must_change_password")
