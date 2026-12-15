"""Potato-type report (legacy /reports/potato_type): movement and Stock of one Potato type, or of all.
Difference 3: filters and groups by type id, never by name."""
from __future__ import annotations

from pydantic import BaseModel
from sqlalchemy import select

from app.auth.deps import DbSession
from app.models import PotatoType
from app.reports.common import ReportFilter, TypeRef, entry_figures, exit_figures
from app.reports.router import router
from app.stock import stock_by_potato_type, stock_for_filters


class PotatoTypeRow(BaseModel):
    potato_type: TypeRef
    entry_weight: float
    entry_sacks: int
    exit_weight: float
    exit_sacks: int
    remaining_weight: float
    remaining_sacks: int


class PotatoTypeOut(BaseModel):
    total_entry_weight: float
    total_entry_sacks: int
    total_exit_weight: float
    total_exit_sacks: int
    remaining_weight: float
    remaining_sacks: int
    awaiting_count: int
    awaiting_weight: float
    potato_types: list[PotatoTypeRow]


@router.get("/potato-type")
def potato_type_report(db: DbSession, potato_type_id: int | None = None) -> PotatoTypeOut:
    f = ReportFilter(potato_type_id=potato_type_id)
    entries, exits = entry_figures(db, f), exit_figures(db, f)
    stock = stock_for_filters(db, potato_type_id=potato_type_id)
    by_type = stock_by_potato_type(db)
    if potato_type_id is not None:
        by_type = {t: s for t, s in by_type.items() if t == potato_type_id}
    names = dict(db.execute(select(PotatoType.id, PotatoType.name).where(PotatoType.id.in_(by_type))).all()) if by_type else {}
    rows = [PotatoTypeRow(potato_type=TypeRef(id=t, name=names[t]), entry_weight=s.entry_weight, entry_sacks=s.entry_sacks,
                          exit_weight=s.exit_weight, exit_sacks=s.exit_sacks, remaining_weight=s.weight,
                          remaining_sacks=s.sacks) for t, s in sorted(by_type.items(), key=lambda kv: (names[kv[0]], kv[0]))]
    return PotatoTypeOut(total_entry_weight=entries.weight, total_entry_sacks=entries.sacks,
                         total_exit_weight=exits.weight, total_exit_sacks=exits.sacks,
                         remaining_weight=stock.weight, remaining_sacks=stock.sacks,
                         awaiting_count=exits.awaiting_count, awaiting_weight=exits.awaiting_weight, potato_types=rows)
