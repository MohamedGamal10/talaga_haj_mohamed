"""Date report (legacy /reports/date): entries or exits over a date range."""
from __future__ import annotations

from datetime import date as Date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.auth.deps import DbSession
from app.filters import ReportFilter
from app.reports.common import entry_figures, exit_figures
from app.reports.router import router


class DateReportOut(BaseModel):
    operation: Literal["entries", "exits"]
    total_weight: float
    total_sacks: int
    # exits only (None in the entries report); sales and prices come from priced exits only
    total_sales: Decimal | None = None
    avg_price: Decimal | None = None
    awaiting_count: int | None = None
    awaiting_weight: float | None = None


@router.get("/date")
def date_report(db: DbSession, operation: Literal["entries", "exits"] | None = None,
                date_from: Date | None = None, date_to: Date | None = None) -> DateReportOut:
    # missing -> None -> entries; an empty or unknown value fails validation (422)
    f = ReportFilter(date_from=date_from, date_to=date_to)
    if operation in (None, "entries"):
        e = entry_figures(db, f)
        return DateReportOut(operation="entries", total_weight=e.weight, total_sacks=e.sacks)
    x = exit_figures(db, f)
    return DateReportOut(operation="exits", total_weight=x.weight, total_sacks=x.sacks, total_sales=x.sales,
                         avg_price=x.avg_price, awaiting_count=x.awaiting_count, awaiting_weight=x.awaiting_weight)
