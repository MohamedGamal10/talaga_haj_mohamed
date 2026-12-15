"""Report parity (ticket #29): every golden of every implemented report, on its fixture, against the API.

Add a report by adding tests/parity_endpoints/<name>.py (see its __init__ docstring); nothing here changes."""
from __future__ import annotations

from typing import Any

import pytest

from tests.conftest import FIXTURES
from tests.helpers import call, login_as
from tests.parity_endpoints import LEGACY_PATHS, discover, goldens

ENDPOINTS = discover()
CASES = [pytest.param(fixture, g, id=f"{fixture}:{g['path']}:{sorted(g['params'].items())}")
         for fixture in FIXTURES for g in goldens(fixture) if g["path"] in ENDPOINTS]


def test_overall_is_discovered_and_paths_are_known():
    assert "/reports" in ENDPOINTS and set(ENDPOINTS) <= set(LEGACY_PATHS)


@pytest.mark.parametrize("fixture,golden", CASES)
def test_figures_match_legacy(shared_client, fixture, golden):
    endpoint = ENDPOINTS[golden["path"]]
    endpoint.skip_if_unsupported(golden["params"])
    client = shared_client(fixture)
    if endpoint.fetch is not None:
        endpoint.compare(golden["context"], endpoint.fetch(client, golden["params"]))
        return
    r = call(client, "GET", endpoint.api_path + _query(endpoint.api_params(golden["params"])))
    assert r.status_code == 200, r.text
    endpoint.compare(golden["context"], r.json())


_ID_CACHE: dict[tuple, list[int]] = {}


def cached_all_ids(fixture: str, client, path: str, params: dict[str, Any]) -> list[int]:
    """all_ids for the read-only shared client of `fixture`, paged once per (fixture, path, params)."""
    key = (fixture, path, tuple(sorted(params.items())))
    if key not in _ID_CACHE:
        _ID_CACHE[key] = all_ids(client, path, params)
    return _ID_CACHE[key]


def all_ids(client, path: str, params: dict[str, Any]) -> list[int]:
    """Every id from a list endpoint, paging through all pages (200 rows cap)."""
    ids: list[int] = []
    page = 1
    while True:
        r = call(client, "GET", path + _query({**params, "page": page, "page_size": 200}))
        assert r.status_code == 200, r.text
        body = r.json()
        ids += [item["id"] for item in body["items"]]
        if len(ids) >= body["total"] or not body["items"]:
            assert len(ids) == body["total"]
            return ids
        page += 1


@pytest.mark.parametrize("fixture,golden", [c for c in CASES if ENDPOINTS[c.values[1]["path"]].compare_rows])
def test_row_ids_match_legacy(shared_client, fixture, golden):
    endpoint = ENDPOINTS[golden["path"]]
    endpoint.skip_if_unsupported(golden["params"])
    client = shared_client(fixture)
    params = endpoint.list_params(golden["params"])
    for key, path in (("entries", "/api/entries"), ("exits", "/api/exits")):
        if key in golden["context"]:
            legacy_ids = sorted(r["id"] for r in golden["context"][key])
            assert sorted(cached_all_ids(fixture, client, path, params)) == legacy_ids, (key, golden["params"])


def _query(params: dict[str, Any]) -> str:
    return "?" + "&".join(f"{k}={v}" for k, v in params.items()) if params else ""


def test_all_ids_pages_through_every_page(client_for):
    from tests.reports_helpers import add_entry, seed_names
    c = client_for("empty")
    seed_names(c)
    for _ in range(250):
        add_entry(c, weight=1)
    login_as(c, "accountant")
    assert len(all_ids(c, "/api/entries", {})) == 250  # more than one page of 200
