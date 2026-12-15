"""Parity harness for the reports (ticket #29, spec #27).

One file per report in this folder (overall.py, seller.py, buyer.py, date.py, chamber.py, potato_type.py).
A file exports `ENDPOINT = Endpoint(...)` and nothing else is shared: `discover()` imports every file here, so
adding a report's parity means adding one file here (and one `test_parity_<name>.py` for its adjustment tests).
`tests/test_parity_reports.py` runs, for each fixture and each golden of a discovered endpoint:
    legacy params -> (ENDPOINT.params) -> API call -> compare(legacy context, API body), with the named
    adjustments applied inside `compare`; and the entry/exit row ids against /api/entries and /api/exits.

Tolerances: money and percentages within 0.005 of legacy's raw value, weights within 1e-9, sacks and counts exact.
Fields legacy leaves out are compared only where legacy has them. Goldens are never edited."""
from __future__ import annotations

import importlib
import json
import pkgutil
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from tests.conftest import PARITY

LEGACY_PATHS = ("/reports", "/reports/seller", "/reports/buyer", "/reports/date", "/reports/chamber",
                "/reports/potato_type")
MONEY_TOLERANCE = 0.005
WEIGHT_TOLERANCE = 1e-9


@dataclass(frozen=True)
class Endpoint:
    legacy_path: str  # one of LEGACY_PATHS
    api_path: str  # e.g. "/api/reports/overall"
    # THE per-endpoint params mapping: legacy query-param name -> API param name. A legacy param missing here
    # makes the test fail loudly (no silent dropping). Value translation (e.g. a type name -> ids) is `translate`.
    params: dict[str, str]
    # (legacy context, API JSON body) -> raises AssertionError on a difference that is not an adjustment
    compare: Callable[[dict[str, Any], dict[str, Any]], None]
    # legacy params -> API params, when a name mapping is not enough (default: rename through `params`)
    translate: Callable[[dict[str, Any]], dict[str, Any]] | None = None
    # legacy param name -> /api/entries and /api/exits filter name, for the row-id check (default: `params`)
    row_params: dict[str, str] | None = None
    compare_rows: bool = True
    # (test client, legacy params) -> API body, when one legacy request needs several API calls combined
    # (e.g. a type name that covers several ids). Default: one call with `api_params`.
    fetch: Callable[[Any, dict[str, Any]], dict[str, Any]] | None = None
    # legacy params -> a reason to skip that golden (None = run it), e.g. the API requires a param legacy made optional
    skip_reason: Callable[[dict[str, Any]], str | None] | None = None
    adjustments: dict[str, Callable[..., Any]] = field(default_factory=dict)  # named, for the docs and the tests

    def skip_if_unsupported(self, legacy: dict[str, Any]) -> None:
        import pytest
        reason = self.skip_reason(legacy) if self.skip_reason else None
        if reason:
            pytest.skip(reason)

    def api_params(self, legacy: dict[str, Any]) -> dict[str, Any]:
        if self.translate is not None:
            return self.translate(legacy)
        unknown = set(legacy) - set(self.params)
        assert not unknown, f"{self.legacy_path}: legacy params with no mapping: {sorted(unknown)}"
        return {self.params[k]: v for k, v in legacy.items()}

    def list_params(self, legacy: dict[str, Any]) -> dict[str, Any]:
        mapping = self.params if self.row_params is None else self.row_params
        return {mapping[k]: v for k, v in legacy.items() if k in mapping}


def discover() -> dict[str, Endpoint]:
    """Every report's Endpoint, by legacy path."""
    found: dict[str, Endpoint] = {}
    for info in pkgutil.iter_modules(__path__):
        endpoint = importlib.import_module(f"{__name__}.{info.name}").ENDPOINT
        assert endpoint.legacy_path in LEGACY_PATHS and endpoint.legacy_path not in found, endpoint.legacy_path
        found[endpoint.legacy_path] = endpoint
    return found


def goldens(fixture: str) -> list[dict[str, Any]]:
    return json.loads((PARITY / "golden" / f"{fixture}.json").read_text(encoding="utf-8"))["reports"]


# --- comparison helpers --------------------------------------------------------------------------------

def same_money(label: str, legacy: Any, new: Any) -> None:
    assert abs(float(legacy) - float(new)) <= MONEY_TOLERANCE, (label, legacy, new)


def same_weight(label: str, legacy: Any, new: Any) -> None:
    assert abs(float(legacy) - float(new)) <= WEIGHT_TOLERANCE, (label, legacy, new)


def same_count(label: str, legacy: Any, new: Any) -> None:
    assert int(legacy) == int(new) and float(legacy) == float(new), (label, legacy, new)
