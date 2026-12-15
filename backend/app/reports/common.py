"""Pieces every report shares. All figures are aggregated in SQL over all matching rows.

Rules (spec #27):
  * exit weight and sacks include exits awaiting review; sales and prices use priced exits only
    (review_status none); average = priced sales / priced weight; prices are None when nothing is priced;
  * money and percentages: Decimal, half-up to 2 places (`money`, `percent`); weights stay raw;
  * grouping is by Potato type id, never by name; rows carry `TypeRef`."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.exits_service import TWO_PLACES, money
from app.filters import ReportFilter, where_for
from app.models import QUEUED, Entry, Exit, PotatoType, ReviewStatus



class TypeRef(BaseModel):
    id: int
    name: str


class AwaitingOut(BaseModel):
    """Exits waiting in the Review queue, in every report that shows them (the weight is part of the exit totals)."""
    awaiting_count: int
    awaiting_weight: float


def ordered_types(db: Session, type_ids: Iterable[int]) -> list[TypeRef]:
    """TypeRef of each id, ordered by (name, id). One query; reports group by id, never by name."""
    ids = set(type_ids)
    if not ids:
        return []
    names = dict(db.execute(select(PotatoType.id, PotatoType.name).where(PotatoType.id.in_(ids))).all())
    return [TypeRef(id=t, name=names[t]) for t in sorted(ids, key=lambda t: (names[t], t))]


# priced exits (review_status none) are the only ones with a price: sales and prices use them alone
PRICED = Exit.review_status == ReviewStatus.NONE.value


def priced_sales_sum():
    """SQL: the sum of total_price over priced exits (0.0 when none)."""
    return func.coalesce(func.sum(case((PRICED, Exit.total_price), else_=0.0)), 0.0)


def exact(value: Any) -> Decimal:
    """A float SUM as the Decimal it should be: float addition leaves noise around 1e-12 (57.145 can come
    back as 57.144999999999996), so round that away at 6 places before any half-up rounding to 2 places."""
    return Decimal(str(round(float(value), 6)))


def money_sum(value: Any) -> Decimal:
    """A summed amount, half-up to 2 places, robust against float summation noise."""
    return exact(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def percent(part: Decimal | float, total: Decimal | float) -> Decimal | None:
    """part / total as a percentage, half-up to 2 places; None when the total is not positive."""
    total_d = Decimal(str(total))
    if total_d <= 0:
        return None
    return (Decimal(str(part)) / total_d * 100).quantize(TWO_PLACES, rounding="ROUND_HALF_UP")


@dataclass(frozen=True)
class EntryFigures:
    weight: float
    sacks: int
    count: int


@dataclass(frozen=True)
class ExitFigures:
    weight: float  # every exit, awaiting review included
    sacks: int
    count: int
    sales: Decimal  # priced exits only, 2 places
    avg_price: Decimal | None
    highest_price: Decimal | None
    lowest_price: Decimal | None
    awaiting_count: int
    awaiting_weight: float


def entry_figures(db: Session, f: ReportFilter) -> EntryFigures:
    row = db.execute(select(func.coalesce(func.sum(Entry.weight), 0.0), func.coalesce(func.sum(Entry.sacks_count), 0),
                            func.count()).where(*where_for(Entry, f))).one()
    return EntryFigures(float(row[0]), int(row[1]), int(row[2]))


def exit_figures(db: Session, f: ReportFilter) -> ExitFigures:
    queued = Exit.review_status.in_([s.value for s in QUEUED])
    row = db.execute(select(
        func.coalesce(func.sum(Exit.weight), 0.0).label("weight"),
        func.coalesce(func.sum(Exit.sacks_count), 0).label("sacks"),
        func.count().label("operations"),
        priced_sales_sum().label("sales"),
        func.coalesce(func.sum(case((PRICED, Exit.weight), else_=0.0)), 0.0).label("priced_weight"),
        func.max(case((PRICED, Exit.price_per_unit))).label("high"),
        func.min(case((PRICED, Exit.price_per_unit))).label("low"),
        func.coalesce(func.sum(case((queued, 1), else_=0)), 0).label("awaiting_count"),
        func.coalesce(func.sum(case((queued, Exit.weight), else_=0.0)), 0.0).label("awaiting_weight"),
    ).where(*where_for(Exit, f))).one()
    sales = money_sum(row.sales)
    avg = None
    if exact(row.priced_weight) > 0:
        avg = (exact(row.sales) / exact(row.priced_weight)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    return ExitFigures(float(row.weight), int(row.sacks), int(row.operations), sales, avg,
                       money(row.high), money(row.low), int(row.awaiting_count), float(row.awaiting_weight))
