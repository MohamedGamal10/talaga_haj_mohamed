"""Seller report (legacy /reports/seller). Entries and sales use the date range; remaining is the Seller's
Stock up to `date_to` (all time without it), headline and per type (difference 2, REWRITE_PLAN.md)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import func, select

from app.auth.deps import DbSession
from app.models import Entry, Exit, PotatoType
from app.reports.common import ReportFilter, TypeRef, entry_figures, exit_figures, where_for
from app.reports.router import router
from app.stock import stock_by_potato_type, stock_for_filters


class EntryStats(BaseModel):
    total_weight: float
    total_sacks: int


class ExitStats(BaseModel):
    total_weight: float
    total_sacks: int
    total_sales: Decimal  # priced exits only


class Remaining(BaseModel):
    weight: float
    sacks: int


class SellerTypeRow(BaseModel):
    potato_type: TypeRef
    entry_weight: float
    entry_sacks: int
    entry_operations: int
    exit_weight: float
    exit_sacks: int
    exit_operations: int
    remaining_weight: float  # Stock up to date_to, not range entries minus range exits
    remaining_sacks: int


class SellerOut(BaseModel):
    entry_stats: EntryStats
    exit_stats: ExitStats
    remaining: Remaining
    awaiting_count: int
    awaiting_weight: float
    potato_types: list[SellerTypeRow]


def _by_type(db, model, f: ReportFilter) -> dict[int, tuple[float, int, int]]:
    stmt = (select(model.potato_type_id, func.sum(model.weight), func.sum(model.sacks_count), func.count())
            .where(*where_for(model, f)).group_by(model.potato_type_id))
    return {t: (float(w), int(s), int(n)) for t, w, s, n in db.execute(stmt)}


@router.get("/seller")
def seller_report(db: DbSession, seller_id: int | None = None, date_from: date | None = None,
                  date_to: date | None = None) -> SellerOut:
    f = ReportFilter(seller_id=seller_id, date_from=date_from, date_to=date_to)
    entries, exits = entry_figures(db, f), exit_figures(db, f)
    stock = stock_for_filters(db, seller_id=seller_id, up_to=date_to)
    ins, outs = _by_type(db, Entry, f), _by_type(db, Exit, f)
    stocks = stock_by_potato_type(db, seller_id=seller_id, up_to=date_to)
    type_ids = set(ins) | set(outs) | set(stocks)  # types with stock but no operation in range keep a row
    names = dict(db.execute(select(PotatoType.id, PotatoType.name).where(PotatoType.id.in_(type_ids))).all()) if type_ids else {}
    rows = []
    for t in sorted(type_ids, key=lambda t: (names[t], t)):
        ew, es, en = ins.get(t, (0.0, 0, 0))
        xw, xs, xn = outs.get(t, (0.0, 0, 0))
        left = stocks.get(t)
        rows.append(SellerTypeRow(potato_type=TypeRef(id=t, name=names[t]), entry_weight=ew, entry_sacks=es,
                                  entry_operations=en, exit_weight=xw, exit_sacks=xs, exit_operations=xn,
                                  remaining_weight=left.weight if left else 0.0, remaining_sacks=left.sacks if left else 0))
    return SellerOut(entry_stats=EntryStats(total_weight=entries.weight, total_sacks=entries.sacks),
                     exit_stats=ExitStats(total_weight=exits.weight, total_sacks=exits.sacks, total_sales=exits.sales),
                     remaining=Remaining(weight=stock.weight, sacks=stock.sacks),
                     awaiting_count=exits.awaiting_count, awaiting_weight=exits.awaiting_weight, potato_types=rows)
