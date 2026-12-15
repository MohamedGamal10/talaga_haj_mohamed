"""The one backend process also serves the built frontend (frontend/dist)."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import make_settings


def make_client(legacy_db, tmp_path, *, with_build: bool = True, **settings) -> TestClient:
    dist = tmp_path / "dist"
    if with_build:
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text('<!doctype html><html lang="ar"><body>APP-SHELL</body></html>', encoding="utf-8")
        (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
        (dist / "assets" / "app.css").write_text("body{}", encoding="utf-8")
        (dist / "assets" / "cairo.woff2").write_bytes(b"wOF2")
    return TestClient(create_app(make_settings(legacy_db("empty"), frontend_dist=dist, **settings)))


def test_root_and_client_routes_return_the_app(legacy_db, tmp_path):
    client = make_client(legacy_db, tmp_path)

    for path in ("/", "/entries", "/exits/12/edit"):
        r = client.get(path)
        assert r.status_code == 200, path
        assert "APP-SHELL" in r.text
        assert r.headers["content-type"].startswith("text/html")
        assert r.headers["cache-control"] == "no-cache"


def test_built_files_have_their_content_types(legacy_db, tmp_path):
    client = make_client(legacy_db, tmp_path)

    js, css, font = (client.get(f"/assets/{n}") for n in ("app.js", "app.css", "cairo.woff2"))
    assert "javascript" in js.headers["content-type"]
    assert css.headers["content-type"].startswith("text/css")
    assert font.headers["content-type"] == "font/woff2"
    assert "immutable" in js.headers["cache-control"]


def test_missing_built_file_is_a_404_not_the_app(legacy_db, tmp_path):
    client = make_client(legacy_db, tmp_path)

    assert client.get("/assets/missing.js").status_code == 404


def test_unknown_api_path_is_json_404(legacy_db, tmp_path):
    client = make_client(legacy_db, tmp_path)

    for path in ("/api/nope", "/api/entries/x/y/z", "/api"):
        r = client.get(path)
        assert r.status_code == 404, path
        assert r.headers["content-type"].startswith("application/json")
        assert r.json()["code"] == "not_found"


def test_api_and_docs_are_not_shadowed(legacy_db, tmp_path):
    client = make_client(legacy_db, tmp_path)

    assert client.get("/api/health").json() == {"status": "ok"}
    assert "/api/health" in client.get("/openapi.json").json()["paths"]


def test_no_traversal_out_of_the_build_folder(legacy_db, tmp_path):
    (tmp_path / "secret.txt").write_text("SECRET", encoding="utf-8")
    client = make_client(legacy_db, tmp_path)

    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt"):
        assert "SECRET" not in client.get(path).text


def test_same_in_offline_mode(legacy_db, tmp_path):
    client = make_client(legacy_db, tmp_path, mode="offline")

    assert "APP-SHELL" in client.get("/entries").text
    assert client.get("/api/nope").json()["code"] == "not_found"


def test_without_a_build_the_api_still_works(legacy_db, tmp_path):
    client = make_client(legacy_db, tmp_path, with_build=False)

    assert client.get("/api/health").status_code == 200
    assert client.get("/entries").status_code == 404


def test_openapi_command_prints_the_apps_document(capsys, client_for):
    import json

    from app.cli import main

    assert main(["openapi"]) == 0

    printed = json.loads(capsys.readouterr().out)
    assert printed == client_for("empty").app.openapi()
