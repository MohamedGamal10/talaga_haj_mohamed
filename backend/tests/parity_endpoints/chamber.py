"""Chamber report parity: legacy /reports/chamber vs /api/reports/chamber.

No differences apply to this report (it has no prices and no per-type rows). The API requires a Chamber, so a
legacy golden with none chosen is skipped with a stated reason. The `chambers` list is checked in
tests/test_parity_chamber.py against /api/reports/chambers."""
from __future__ import annotations

from typing import Any

from tests.parity_endpoints import Endpoint, same_count, same_weight

PARAMS = {"chamber": "chamber_number", "seller_id": "seller_id"}


def skip_reason(legacy: dict[str, Any]) -> str | None:
    if "chamber" not in legacy:
        return "legacy shows an empty page when no chamber is chosen; the API requires chamber_number (422)"
    return None


def compare(legacy: dict[str, Any], body: dict[str, Any]) -> None:
    same_weight("total_entry_weight", legacy["total_entry_weight"], body["total_entry_weight"])
    same_weight("total_exit_weight", legacy["total_exit_weight"], body["total_exit_weight"])
    same_count("total_entry_sacks", legacy["total_entry_sacks"], body["total_entry_sacks"])
    same_count("total_exit_sacks", legacy["total_exit_sacks"], body["total_exit_sacks"])


ENDPOINT = Endpoint(legacy_path="/reports/chamber", api_path="/api/reports/chamber", params=PARAMS, compare=compare,
                    skip_reason=skip_reason)
