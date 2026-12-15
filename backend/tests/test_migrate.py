"""Seam 2: the `migrate` command turns a legacy database into the current schema without
losing anything. Each test builds a legacy-shaped DB from parity/schema.sql + a fixture and runs
the command through its entry point, then looks only at the resulting database."""
from __future__ import annotations

import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from app.cli import main
from app.migrations import BACKEND, current_revision, head_revision, upgrade
from tests.conftest import FIXTURES, PARITY

TABLES = ("users", "potato_type", "seller", "buyer", "entry", "exit")


def run_migrate(db: Path, monkeypatch, strict: bool = False) -> int:
    """The migrate command. edge_cases holds two Potato types with one name, which `migrate` refuses; unless
    `strict`, test setup renames the twin first and puts the name back (and drops the index) afterwards."""
    from tests.conftest import rename_duplicate_types, restore_duplicate_types
    twins = [] if strict else rename_duplicate_types(db)
    monkeypatch.setenv("TALAGA_DATABASE_URL", f"sqlite:///{db.as_posix()}")
    monkeypatch.delenv("TALAGA_BACKUP_DIR", raising=False)
    code = main(["migrate"])
    restore_duplicate_types(db, twins)
    return code


def rows(db: Path, sql: str, *args) -> list[tuple]:
    con = sqlite3.connect(db)
    try:
        return con.execute(sql, args).fetchall()
    finally:
        con.close()


def table_rows(db: Path, table: str, columns: str = "*") -> list[tuple]:
    return rows(db, f'SELECT {columns} FROM "{table}" ORDER BY id')


def stock(db: Path, by_chamber: bool) -> dict:
    """Net weight and sacks per seller x type (x chamber), from entries minus exits."""
    chamber = ", chamber_number" if by_chamber else ""
    sql = f"""SELECT seller_id, potato_type_id{chamber}, SUM(w), SUM(s) FROM (
        SELECT seller_id, potato_type_id, chamber_number, weight w, sacks_count s FROM entry
        UNION ALL
        SELECT seller_id, potato_type_id, chamber_number, -weight, -sacks_count FROM "exit")
        GROUP BY seller_id, potato_type_id{chamber}"""
    return {r[:-2]: r[-2:] for r in rows(db, sql)}


@pytest.fixture(params=FIXTURES)
def fixture_name(request) -> str:
    return request.param


@pytest.fixture
def migrated(legacy_db, fixture_name, monkeypatch):
    """(before, after) database files: a copy of the legacy DB and the migrated DB."""
    db = legacy_db(fixture_name)
    before = db.with_name("before.db")
    src, dst = sqlite3.connect(db), sqlite3.connect(before)
    src.backup(dst)
    src.close()
    dst.close()
    assert run_migrate(db, monkeypatch) == 0
    return before, db


def test_row_counts_and_original_values_are_unchanged(migrated):
    before, after = migrated
    for table in TABLES:
        assert len(table_rows(after, table)) == len(table_rows(before, table)), table
    for table, columns in (("potato_type", "id, name"), ("seller", "*"), ("buyer", "*")):
        assert table_rows(after, table, columns) == table_rows(before, table, columns)
    entry = "id, seller_id, potato_type_id, weight, sacks_count, truck_number, chamber_number, notes"
    exit_ = ("id, buyer_id, seller_id, potato_type_id, weight, price_per_unit, total_price, sacks_count, "
             "chamber_number, notes")
    assert table_rows(after, "entry", entry) == table_rows(before, "entry", entry)
    assert table_rows(after, "exit", exit_) == table_rows(before, "exit", exit_)
    cols = "id, full_name, username, password_hash, created_at, last_login"
    assert table_rows(after, "users", cols) == table_rows(before, "users", cols)


def test_stored_totals_keep_their_exact_legacy_values(migrated):
    # 333.33 x 7.77 was stored as 2589.9741 by the legacy app; it must not be rounded to 2589.97
    before, after = migrated
    old = [r[0] for r in rows(before, 'SELECT total_price FROM "exit" ORDER BY id')]
    assert [r[0] for r in rows(after, 'SELECT total_price FROM "exit" ORDER BY id')] == old


def test_dates_become_date_only_without_changing_the_day(migrated):
    before, after = migrated
    for table in ("entry", "exit"):
        old = [r[0][:10] for r in table_rows(before, table, "date")]
        new = [r[0] for r in table_rows(after, table, "date")]
        assert new == old
        assert all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) for d in new)


def test_stock_per_seller_type_and_chamber_is_unchanged(migrated):
    before, after = migrated
    assert stock(after, by_chamber=False) == stock(before, by_chamber=False)
    assert stock(after, by_chamber=True) == stock(before, by_chamber=True)


def test_stock_matches_the_legacy_golden_reports(migrated, fixture_name):
    """Compares every golden seller report (per seller, no dates), chamber report (per chamber, and
    per chamber + seller). The goldens hold no Seller x Type x Chamber figure, so that one is covered
    by the pre-migration SQL comparison above."""
    _, after = migrated
    golden = json.loads((PARITY / "golden" / f"{fixture_name}.json").read_text(encoding="utf-8"))["reports"]
    per_type, per_chamber = stock(after, by_chamber=False), stock(after, by_chamber=True)
    by_name: dict[tuple, float] = {}  # (seller, type NAME) -> remaining weight; legacy groups by name
    for (seller, type_id), (weight, _sacks) in per_type.items():
        (name,) = rows(after, "SELECT name FROM potato_type WHERE id=?", type_id)[0]
        by_name[(seller, name)] = by_name.get((seller, name), 0) + weight

    seller_reports = [r for r in golden if r["path"] == "/reports/seller" and set(r["params"]) == {"seller_id"}]
    chamber_reports = [r for r in golden if r["path"] == "/reports/chamber" and set(r["params"]) <= {"chamber", "seller_id"}
                       and "chamber" in r["params"]]
    sellers = rows(after, "SELECT id FROM seller")
    chambers = {c for (_s, _t, c) in per_chamber}
    # every seller has a golden report, and every chamber with stock rows has one with and without a seller
    assert len(seller_reports) == len(sellers)
    assert {r["params"]["chamber"] for r in chamber_reports} >= chambers
    assert len(chamber_reports) >= len(chambers) * (1 + len(sellers))

    compared = 0
    for report in seller_reports:
        seller = report["params"]["seller_id"]
        for name, summary in report["context"]["potato_summary"].items():
            assert by_name.get((seller, name), 0) == pytest.approx(summary["remaining_weight"]), (seller, name)
            compared += 1
    for report in chamber_reports:
        ctx, chamber = report["context"], report["params"]["chamber"]
        seller = report["params"].get("seller_id")
        net = sum(w for (s, _t, c), (w, _) in per_chamber.items() if c == chamber and seller in (None, s))
        assert net == pytest.approx(ctx["total_entry_weight"] - ctx["total_exit_weight"]), (chamber, seller)
        compared += 1
    assert compared >= len(seller_reports) + len(chamber_reports) - (len(seller_reports) if fixture_name == "empty" else 0)


def test_real_data_still_has_3600_kg_sponta_and_900_kg_kara(legacy_db, monkeypatch):
    db = legacy_db("real_anonymized")
    assert run_migrate(db, monkeypatch) == 0
    per_type = rows(db, """SELECT t.name, SUM(w) FROM (
        SELECT potato_type_id, weight w FROM entry UNION ALL SELECT potato_type_id, -weight FROM "exit") x
        JOIN potato_type t ON t.id = x.potato_type_id GROUP BY t.name""")
    assert dict(per_type) == {"سبونتا": 3600.0, "كارا": 900.0}


def test_viewers_become_clerks_and_admin_must_change_password(migrated):
    before, after = migrated
    old_roles = dict(rows(before, "SELECT username, role FROM users"))
    new = {u: (r, m) for u, r, m in rows(after, "SELECT username, role, must_change_password FROM users")}
    for username, role in old_roles.items():
        assert new[username][0] == ("clerk" if role == "viewer" else role)
        assert new[username][1] == (1 if username == "admin" else 0)
    assert "viewer" not in {r for r, _ in new.values()}


def test_existing_rows_get_created_by_admin_uuid_source_and_review_status(migrated):
    _, after = migrated
    (admin_id,) = rows(after, "SELECT id FROM users WHERE username='admin'")[0]
    for table in ("entry", "exit"):
        data = rows(after, f'SELECT created_by, uuid, source, updated_at FROM "{table}"')
        assert {r[0] for r in data} <= {admin_id}
        assert all(r[1] and len(r[1]) == 36 for r in data)
        assert len({r[1] for r in data}) == len(data)
        assert {r[2] for r in data} <= {"server"}
        assert all(r[3] for r in data)
    assert {r[0] for r in rows(after, 'SELECT review_status FROM "exit"')} <= {"none"}


def test_indexes_exist_on_dates_and_foreign_keys(migrated):
    _, after = migrated
    for table in ("entry", "exit", "audit_log"):
        indexed = {tuple(c[2] for c in rows(after, f"PRAGMA index_info('{i[1]}')"))
                   for i in rows(after, f"PRAGMA index_list('{table}')")}
        needed = {fk[3] for fk in rows(after, f"PRAGMA foreign_key_list('{table}')")}
        needed |= {"date"} if table != "audit_log" else {"at"}
        for column in needed:
            assert any(cols[:1] == (column,) for cols in indexed), (table, column)


def test_exit_price_columns_are_nullable_and_audit_log_exists(migrated):
    _, after = migrated
    info = {c[1]: c for c in rows(after, "PRAGMA table_info('exit')")}
    assert info["price_per_unit"][3] == 0 and info["total_price"][3] == 0
    cols = [c[1] for c in rows(after, "PRAGMA table_info('audit_log')")]
    assert cols == ["id", "at", "user_id", "action", "record_type", "record_id", "old_values", "new_values"]


def test_foreign_keys_are_consistent_and_deleting_in_use_parents_is_refused(migrated):
    _, after = migrated
    con = sqlite3.connect(after)
    con.execute("PRAGMA foreign_keys=ON")
    try:
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []
        for table, used_by in (("seller", "entry"), ("potato_type", "entry"), ("buyer", "exit"),
                               ("seller", "exit"), ("potato_type", "exit")):
            column = f"{table}_id"
            used = con.execute(f'SELECT DISTINCT {column} FROM "{used_by}"').fetchall()
            for (pk,) in used[:1]:
                with pytest.raises(sqlite3.IntegrityError):
                    con.execute(f"DELETE FROM {table} WHERE id=?", (pk,))
        if table_rows(after, "entry"):
            with pytest.raises(sqlite3.IntegrityError):
                con.execute("DELETE FROM users WHERE username='admin'")
        # an unused parent can still be deleted
        con.execute("INSERT INTO seller (name) VALUES ('unused')")
        con.execute("DELETE FROM seller WHERE name='unused'")
    finally:
        con.close()


def test_a_backup_with_the_pre_migration_data_is_written_first(legacy_db, fixture_name, monkeypatch):
    from tests.conftest import rename_duplicate_types
    db = legacy_db(fixture_name)
    rename_duplicate_types(db)  # the command refuses twin type names; the backup holds this state
    expected = {t: table_rows(db, t) for t in TABLES}
    assert run_migrate(db, monkeypatch, strict=True) == 0
    backups = list((db.parent / "backups").glob("*.db"))
    assert len(backups) == 1
    assert {t: table_rows(backups[0], t) for t in TABLES} == expected  # legacy shape, untouched data
    assert "created_by" not in [c[1] for c in rows(backups[0], "PRAGMA table_info('entry')")]


def test_rerunning_changes_nothing_and_makes_no_new_backup(legacy_db, fixture_name, monkeypatch, capsys):
    db = legacy_db(fixture_name)
    assert run_migrate(db, monkeypatch) == 0
    snapshot = {t: table_rows(db, t) for t in (*TABLES, "audit_log")}
    assert run_migrate(db, monkeypatch) == 0
    assert {t: table_rows(db, t) for t in (*TABLES, "audit_log")} == snapshot
    assert len(list((db.parent / "backups").glob("*.db"))) == 1
    assert current_revision(f"sqlite:///{db.as_posix()}") == head_revision()
    assert "nothing to do" in capsys.readouterr().out


def test_backup_dir_is_configurable(legacy_db, monkeypatch, tmp_path):
    db = legacy_db("empty")
    target = tmp_path / "elsewhere"
    monkeypatch.setenv("TALAGA_BACKUP_DIR", str(target))
    monkeypatch.setenv("TALAGA_DATABASE_URL", f"sqlite:///{db.as_posix()}")
    assert main(["migrate"]) == 0
    assert len(list(target.glob("*.db"))) == 1


def test_a_database_with_rows_but_no_admin_keeps_created_by_null(legacy_db, monkeypatch):
    db = legacy_db("edge_cases")
    con = sqlite3.connect(db)
    con.execute("UPDATE users SET username='boss'")  # nobody is called admin any more
    con.commit()
    con.close()
    assert run_migrate(db, monkeypatch) == 0
    assert {r[0] for r in rows(db, "SELECT created_by FROM entry")} == {None}
    assert {r[0] for r in rows(db, 'SELECT created_by FROM "exit"')} == {None}
    assert rows(db, "SELECT must_change_password FROM users") == [(0,)]


def test_a_fresh_empty_database_migrates_to_head_without_a_backup(tmp_path, monkeypatch):
    db = tmp_path / "new.db"
    assert run_migrate(db, monkeypatch) == 0
    assert current_revision(f"sqlite:///{db.as_posix()}") == head_revision()
    assert not (tmp_path / "backups").exists()


def test_a_legacy_database_with_orphan_rows_is_refused_before_any_change(legacy_db, monkeypatch, capsys):
    db = legacy_db("real_anonymized")
    con = sqlite3.connect(db)
    con.execute("DELETE FROM seller WHERE id=2")  # legacy never enforced foreign keys
    con.commit()
    con.close()
    before = {t: table_rows(db, t) for t in TABLES}
    assert run_migrate(db, monkeypatch) == 1
    assert "foreign key" in capsys.readouterr().err
    assert {t: table_rows(db, t) for t in TABLES} == before
    assert "created_by" not in [c[1] for c in rows(db, "PRAGMA table_info('entry')")]


def test_downgrade_restores_the_legacy_shape_and_data(legacy_db, fixture_name, monkeypatch):
    from alembic import command

    from app.migrations import alembic_config

    db = legacy_db(fixture_name)
    # the time of day (a few edge-case rows carry 23:59:59) is not kept, the day is
    day_only = {"entry": "id, seller_id, weight, substr(date, 1, 10), notes",
                "exit": "id, buyer_id, weight, price_per_unit, total_price, substr(date, 1, 10), notes"}
    before = {t: table_rows(db, t, cols) for t, cols in day_only.items()}
    assert run_migrate(db, monkeypatch) == 0
    command.downgrade(alembic_config(f"sqlite:///{db.as_posix()}"), "0001_legacy_baseline")
    assert {t: table_rows(db, t, cols) for t, cols in day_only.items()} == before
    for table in ("entry", "exit"):  # legacy can parse them again
        assert all(len(r[0]) == 26 for r in table_rows(db, table, "date"))
    assert "must_change_password" not in [c[1] for c in rows(db, "PRAGMA table_info('users')")]
    assert "clerk" not in {r[0] for r in rows(db, "SELECT role FROM users")}


def test_downgrade_refuses_while_unpriced_exits_exist(legacy_db, monkeypatch):
    db = legacy_db("real_anonymized")
    assert run_migrate(db, monkeypatch) == 0
    con = sqlite3.connect(db)
    con.execute('UPDATE "exit" SET price_per_unit=NULL, total_price=NULL, review_status=\'awaiting\' WHERE id=1')
    con.commit()
    con.close()
    from alembic import command

    from app.migrations import alembic_config
    with pytest.raises(RuntimeError, match="no price"):
        command.downgrade(alembic_config(f"sqlite:///{db.as_posix()}"), "0001_legacy_baseline")


def test_the_module_entry_point_works(legacy_db, tmp_path):
    db = legacy_db("real_anonymized")
    env = {"TALAGA_DATABASE_URL": f"sqlite:///{db.as_posix()}", "PATH": "", "SYSTEMROOT": "C:/Windows"}
    done = subprocess.run([sys.executable, "-m", "app.cli", "migrate"], cwd=BACKEND, env=env,
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "Backup written" in done.stdout
    assert current_revision(f"sqlite:///{db.as_posix()}") == head_revision()


def test_a_database_with_only_some_legacy_tables_is_refused_with_nothing_changed(tmp_path, monkeypatch, capsys):
    db = tmp_path / "odd.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE seller (id INTEGER PRIMARY KEY, name VARCHAR(100) NOT NULL, phone VARCHAR(20))")
    con.commit()
    con.close()
    assert run_migrate(db, monkeypatch) == 1
    err = capsys.readouterr().err
    assert "only some of the legacy tables" in err and "users" in err
    assert not (tmp_path / "backups").exists()
    assert [r[0] for r in rows(db, "SELECT name FROM sqlite_master")] == ["seller"]


def test_a_legacy_database_with_no_users_rows_is_still_stamped_and_migrated(legacy_db, monkeypatch):
    db = legacy_db("empty")
    con = sqlite3.connect(db)
    con.execute("DELETE FROM users")
    con.commit()
    con.close()
    assert run_migrate(db, monkeypatch) == 0
    assert current_revision(f"sqlite:///{db.as_posix()}") == head_revision()


def test_a_fresh_database_says_it_was_created_at_head(tmp_path, monkeypatch, capsys):
    assert run_migrate(tmp_path / "new.db", monkeypatch) == 0
    out = capsys.readouterr().out
    assert "New database created" in out and "legacy" not in out


def test_a_failed_migration_names_the_backup(legacy_db, monkeypatch, capsys):
    import app.migrations as migrations

    def boom(url, revision="head"):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(migrations, "upgrade", boom)
    db = legacy_db("real_anonymized")
    assert run_migrate(db, monkeypatch) == 1
    err = capsys.readouterr().err
    backup = next((db.parent / "backups").glob("*.db"))
    assert "disk on fire" in err and str(backup) in err


def test_legacy_users_of_a_migrated_copy_cannot_sign_in(migrated):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.conftest import make_settings

    _, db = migrated
    usernames = [r[0] for r in rows(db, "SELECT username FROM users")]
    guesses = ("admin", "parity-admin", "parity-viewer", "123456")  # incl. the known legacy passwords
    with TestClient(create_app(make_settings(db))) as client:
        for username in usernames:
            for password in guesses:
                token = client.get("/api/auth/csrf").json()["csrf_token"]
                r = client.post("/api/auth/login", json={"username": username, "password": password},
                                headers={"X-CSRF-Token": token})
                assert r.status_code == 401, (username, password)


def test_migrate_tells_the_operator_to_create_an_admin_when_none_is_usable(legacy_db, monkeypatch, capsys):
    db = legacy_db("real_anonymized")  # its admin has a legacy hash, so no usable Admin
    assert run_migrate(db, monkeypatch) == 0
    assert "create-admin" in capsys.readouterr().out
    assert run_migrate(db, monkeypatch) == 0  # also when already at head
    assert "create-admin" in capsys.readouterr().out


def test_migrate_stays_quiet_about_create_admin_when_an_argon2_admin_exists(legacy_db, monkeypatch, capsys):
    from app.auth.passwords import hash_password

    db = legacy_db("real_anonymized")
    assert run_migrate(db, monkeypatch) == 0
    con = sqlite3.connect(db)
    con.execute("UPDATE users SET password_hash=? WHERE role='admin'", (hash_password("a-long-password"),))
    con.commit()
    con.close()
    capsys.readouterr()
    assert run_migrate(db, monkeypatch) == 0
    assert "create-admin" not in capsys.readouterr().out
