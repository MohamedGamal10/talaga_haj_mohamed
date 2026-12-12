from alembic import context
from app.db import make_engine

config = context.config


def run_migrations_online() -> None:
    url = config.get_main_option("sqlalchemy.url")
    if not url:
        from app.config import Settings

        url = Settings().database_url
    engine = make_engine(url)
    with engine.connect() as connection:
        if connection.dialect.name == "sqlite":
            # Table rebuilds need FK enforcement off; it cannot change once a transaction has begun.
            # Use the raw DBAPI connection: the engine's begin hook would open BEGIN IMMEDIATE first,
            # and the pragma is a no-op inside a transaction.
            connection.connection.dbapi_connection.execute("PRAGMA foreign_keys=OFF")
        # render_as_batch: SQLite can only change constraints by rebuilding a table.
        context.configure(connection=connection, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()
            if connection.dialect.name == "sqlite":
                # SQLite DDL through pysqlite is not transactional, so a failure here cannot undo the
                # rebuilds. The recovery is the pre-migration backup, which `migrate` reports on failure.
                broken = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
                if broken:
                    raise RuntimeError(f"migration left foreign key violations: {broken[:5]}")
    engine.dispose()


run_migrations_online()
