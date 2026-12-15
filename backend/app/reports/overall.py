"""Overall report (legacy /reports): totals, sales, prices and the remaining Stock per Potato type."""
from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel

from app.auth.deps import DbSession
from app.filters import ReportFilter
from app.reports.common import AwaitingOut, TypeRef, entry_figures, exit_figures, ordered_types, percent
from app.reports.router import router
from app.stock import stock_by_potato_type


class OverallTypeRow(BaseModel):
    potato_type: TypeRef
    remaining_weight: float
    entry_sacks: int
    exit_sacks: int
    remaining_sacks: int
    percentage: Decimal | None  # share of the total remaining weight; None when that total is <= 0


class OverallOut(AwaitingOut):
    total_entry_weight: float
    total_exit_weight: float
    total_entry_sacks: int
    total_exit_sacks: int
    total_sales: Decimal
    avg_price: Decimal | None
    highest_price: Decimal | None
    lowest_price: Decimal | None
    potato_types: list[OverallTypeRow]


@router.get("/overall")
def overall(db: DbSession) -> OverallOut:
    f = ReportFilter()
    entries, exits = entry_figures(db, f), exit_figures(db, f)
    stock = stock_by_potato_type(db)
    total = sum(Decimal(str(s.weight)) for s in stock.values())
    rows = []
    for ref in ordered_types(db, stock):
        s = stock[ref.id]
        rows.append(OverallTypeRow(potato_type=ref, remaining_weight=s.weight, entry_sacks=s.entry_sacks,
                                   exit_sacks=s.exit_sacks, remaining_sacks=s.sacks, percentage=percent(s.weight, total)))
    return OverallOut(total_entry_weight=entries.weight, total_exit_weight=exits.weight, total_entry_sacks=entries.sacks,
                      total_exit_sacks=exits.sacks, total_sales=exits.sales, avg_price=exits.avg_price,
                      highest_price=exits.highest_price, lowest_price=exits.lowest_price,
                      awaiting_count=exits.awaiting_count, awaiting_weight=exits.awaiting_weight, potato_types=rows)
