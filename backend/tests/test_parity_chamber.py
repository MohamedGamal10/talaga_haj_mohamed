"""Chamber list parity (ticket #33): /api/reports/chambers equals the legacy `chambers` list in every chamber golden."""
from __future__ import annotations

import pytest

from tests.conftest import FIXTURES
from tests.parity_endpoints import goldens
from tests.parity_endpoints.chamber import ENDPOINT, skip_reason

CASES = [pytest.param(f, g, id=f"{f}:{sorted(g['params'].items())}")
         for f in FIXTURES for g in goldens(f) if g["path"] == "/reports/chamber"]


@pytest.mark.parametrize("fixture,golden", CASES)
def test_chambers_list_matches_legacy(shared_client, fixture, golden):
    c = shared_client(fixture)
    assert c.get("/api/reports/chambers").json() == golden["context"]["chambers"]


def test_chamber_less_goldens_are_skipped_with_a_reason():
    assert skip_reason({}) and skip_reason({"chamber": 1}) is None
    assert ENDPOINT.skip_reason is skip_reason


def test_exit_only_chamber_is_listed(shared_client):
    c = shared_client("edge_cases")
    assert 7 in c.get("/api/reports/chambers").json()
