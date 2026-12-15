"""Pieces every report shares. All figures are aggregated in SQL over all matching rows.

Rules (spec #27):
  * exit weight and sacks include exits awaiting review; sales and prices use priced exits only
    (review_status none); average = priced sales / priced weight; prices are None when nothing is priced;
  * money and percentages: Decimal, half-up to 2 places (`money`, `percent`); weights stay raw;
  * grouping is by Potato type id, never by name; rows carry `TypeRef`."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.exits_service import TWO_PLACES, money
from app.models import QUEUED, Entry, Exit, ReviewStatus


class TypeRef(BaseModel):
    id: int
    name: str


@dataclass(frozen=True)
class ReportFilter:
    """The filters a report takes, with the names and meaning of the entries and exits lists.
    Dates are inclusive and date-only, so `date_to` covers the whole day. A report fills in only the
    fields it accepts. `buyer_id` only applies to exits."""
    seller_id: int | None = None
    buyer_id: int | None = None
    potato_type_id: int | None = None
    chamber_number: int | None = None
    date_from: date | None = None
    date_to: date | None = None


def where_for(model: Any, f: ReportFilter) -> list[Any]:
    """SQL conditions of `f` on Entry or Exit."""
    conditions: list[Any] = []
    for column, value in ((model.seller_id, f.seller_id), (model.potato_type_id, f.potato_type_id),
                          (model.chamber_number, f.chamber_number)):
        if value is not None:
            conditions.append(column == value)
    if f.buyer_id is not None and model is Exit:
        conditions.append(Exit.buyer_id == f.buyer_id)
    if f.date_from is not None:
        conditions.append(model.date >= f.date_from)
    if f.date_to is not None:
        conditions.append(model.date <= f.date_to)
    return conditions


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
    priced = Exit.review_status == ReviewStatus.NONE.value
    queued = Exit.review_status.in_([s.value for s in QUEUED])
    row = db.execute(select(
        func.coalesce(func.sum(Exit.weight), 0.0), func.coalesce(func.sum(Exit.sacks_count), 0), func.count(),
        func.coalesce(func.sum(case((priced, Exit.total_price), else_=0.0)), 0.0),
        func.coalesce(func.sum(case((priced, Exit.weight), else_=0.0)), 0.0),
        func.max(case((priced, Exit.price_per_unit))), func.min(case((priced, Exit.price_per_unit))),
        func.coalesce(func.sum(case((queued, 1), else_=0)), 0),
        func.coalesce(func.sum(case((queued, Exit.weight), else_=0.0)), 0.0),
    ).where(*where_for(Exit, f))).one()
    weight, sacks, count, sales, priced_weight, high, low, awaiting_count, awaiting_weight = row
    avg = None
    if float(priced_weight) > 0:
        avg = (Decimal(str(sales)) / Decimal(str(priced_weight))).quantize(TWO_PLACES, rounding="ROUND_HALF_UP")
    return ExitFigures(float(weight), int(sacks), int(count), money(sales) or Decimal("0.00"), avg,
                       money(high), money(low), int(awaiting_count), float(awaiting_weight))
