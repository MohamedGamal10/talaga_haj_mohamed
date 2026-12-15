"""Named adjustment of the date report: difference 4 (null price where legacy shows 0), on the empty fixture,
and that it touches only avg_price. Differences are listed in REWRITE_PLAN.md."""
from __future__ import annotations

from tests.helpers import login_as
from tests.parity_endpoints import date as d
from tests.parity_endpoints import goldens


def test_difference_4_a_report_with_nothing_priced_has_a_null_average(client_for):
    legacy = next(g["context"] for g in goldens("empty") if g["path"] == "/reports/date"
                  and g["params"] == {"operation_type": "exits"})
    assert legacy["avg_price"] == 0 and legacy["total_sales"] == 0
    c = client_for("empty")
    login_as(c, "accountant")
    new = c.get("/api/reports/date", params={"operation": "exits"}).json()
    assert new["avg_price"] is None
    adjusted = d.difference_4_null_prices(new)
    assert adjusted["avg_price"] == 0
    assert {k: v for k, v in adjusted.items() if k != "avg_price"} == {k: v for k, v in new.items() if k != "avg_price"}


def test_difference_4_leaves_the_entries_report_alone(client_for):
    c = client_for("empty")
    login_as(c, "accountant")
    new = c.get("/api/reports/date").json()
    assert d.difference_4_null_prices(new) == new
