import pytest

from app.main import create_app
from tests.conftest import FIXTURES, make_settings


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
                    "INSERT INTO entry (seller_id, potato_type_id, weight, sacks_count, chamber_number, date, uuid)"
                    " VALUES (9999, 1, 10, 1, 1, '2026-01-01', 'u-1')"
                )
        engine.dispose()


def test_refuses_to_start_without_a_secret_key(legacy_db, monkeypatch):
    monkeypatch.delenv("TALAGA_SECRET_KEY", raising=False)
    monkeypatch.setenv("TALAGA_TESTING", "true")  # no environment switch can skip the check

    with pytest.raises(RuntimeError, match="TALAGA_SECRET_KEY"):
        create_app(make_settings(legacy_db("empty"), secret_key=""))


def test_debug_is_off_unless_asked_for(legacy_db, monkeypatch):
    monkeypatch.delenv("TALAGA_DEBUG", raising=False)

    assert create_app(make_settings(legacy_db("empty"))).debug is False
