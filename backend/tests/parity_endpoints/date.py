"""Date report parity: legacy /reports/date vs /api/reports/date, with its named adjustments.

Legacy name `operation_type` is `operation` in the API; `start_date`/`end_date` are `date_from`/`date_to`.
Each adjustment takes the API body and returns a copy; it touches only the fields of its own difference
(REWRITE_PLAN.md "Deliberate differences from the legacy reports"). Tests: tests/test_parity_date.py."""
from __future__ import annotations

import copy
from typing import Any

from tests.parity_endpoints import Endpoint, same_count, same_money, same_weight

PARAMS = {"operation_type": "operation", "start_date": "date_from", "end_date": "date_to"}
ROW_PARAMS = {"start_date": "date_from", "end_date": "date_to"}  # the lists have no `operation`


def difference_4_null_prices(body: dict[str, Any]) -> dict[str, Any]:
    """Legacy shows an average of 0 when nothing is priced; the API says null. Fields touched: avg_price."""
    out = copy.deepcopy(body)
    if out["avg_price"] is None and out["operation"] == "exits":
        out["avg_price"] = 0
    return out


def compare(legacy: dict[str, Any], body: dict[str, Any]) -> None:
    new = difference_4_null_prices(body)
    assert legacy["operation_type"] == new["operation"]
    same_weight("total_weight", legacy["total_weight"], new["total_weight"])
    same_count("total_sacks", legacy["total_sacks"], new["total_sacks"])
    if legacy["operation_type"] == "exits":
        same_money("total_sales", legacy["total_sales"], new["total_sales"])
        same_money("avg_price", legacy["avg_price"], new["avg_price"])


ENDPOINT = Endpoint(
    legacy_path="/reports/date", api_path="/api/reports/date", params=PARAMS, compare=compare, row_params=ROW_PARAMS,
    adjustments={"difference_4": difference_4_null_prices})
