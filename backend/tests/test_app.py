import pytest

from tests.conftest import FIXTURES


@pytest.mark.parametrize("fixture", FIXTURES)
def test_health_reports_ok_on_each_fixture(client_for, fixture):
    response = client_for(fixture).get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_openapi_docs_are_served(client_for):
    client = client_for("empty")

    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert "/api/health" in schema["paths"]


def test_every_connection_uses_wal_and_enforces_foreign_keys(client_for):
    engine = client_for("edge_cases").app.state.engine

    for _ in range(2):  # a second connection must get the settings too
        with engine.connect() as con:
            assert con.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
            assert con.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
            with pytest.raises(Exception, match="FOREIGN KEY"):
                con.exec_driver_sql(
                    "INSERT INTO entry (seller_id, potato_type_id, weight, sacks_count, chamber_number, date)"
                    " VALUES (9999, 1, 10, 1, 1, '2026-01-01')"
                )
        engine.dispose()


def test_refuses_to_start_without_a_secret_key_outside_tests(legacy_db, monkeypatch):
    from app.config import Settings
    from app.main import create_app

    monkeypatch.delenv("ALOMDA_SECRET_KEY", raising=False)
    db = legacy_db("empty")

    with pytest.raises(RuntimeError, match="ALOMDA_SECRET_KEY"):
        create_app(Settings(_env_file=None, database_url=f"sqlite:///{db.as_posix()}"))


def test_debug_is_off_unless_asked_for(legacy_db, monkeypatch):
    from app.config import Settings
    from app.main import create_app

    monkeypatch.delenv("ALOMDA_DEBUG", raising=False)
    db = legacy_db("empty")
    app = create_app(Settings(_env_file=None, database_url=f"sqlite:///{db.as_posix()}", secret_key="x"))

    assert app.debug is False
