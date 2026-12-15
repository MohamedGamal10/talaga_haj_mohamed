"""Chamber report (legacy /reports/chamber) and the list of Chamber numbers."""
from __future__ import annotations

from pydantic import BaseModel
from sqlalchemy import select

from app.auth.deps import DbSession
from app.models import Entry, Exit
from app.reports.common import ReportFilter, entry_figures, exit_figures
from app.reports.router import router


class ChamberOut(BaseModel):
    chamber_number: int
    total_entry_weight: float
    total_exit_weight: float
    total_entry_sacks: int
    total_exit_sacks: int
    awaiting_count: int
    awaiting_weight: float


@router.get("/chamber")
def chamber_report(db: DbSession, chamber_number: int, seller_id: int | None = None) -> ChamberOut:
    f = ReportFilter(chamber_number=chamber_number, seller_id=seller_id)
    entries, exits = entry_figures(db, f), exit_figures(db, f)
    return ChamberOut(chamber_number=chamber_number, total_entry_weight=entries.weight, total_exit_weight=exits.weight,
                      total_entry_sacks=entries.sacks, total_exit_sacks=exits.sacks,
                      awaiting_count=exits.awaiting_count, awaiting_weight=exits.awaiting_weight)


@router.get("/chambers")
def chambers(db: DbSession) -> list[int]:
    """Sorted, distinct Chamber numbers that have entries or exits."""
    union = select(Entry.chamber_number).union(select(Exit.chamber_number)).subquery()
    return list(db.scalars(select(union.c.chamber_number).where(union.c.chamber_number.is_not(None))
                           .order_by(union.c.chamber_number)))
