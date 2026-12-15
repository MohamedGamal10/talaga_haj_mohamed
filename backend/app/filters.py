"""The filter set shared by Stock and the reports: one place builds the SQL conditions on Entry or Exit."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from app.models import Exit


@dataclass(frozen=True)
class ReportFilter:
    """The filters a report takes, with the names and meaning of the entries and exits lists.
    Dates are inclusive and date-only, so `date_to` covers the whole day. A report fills in only the
    fields it accepts. `buyer_id` only applies to exits: it is ignored for entries (which have no buyer)."""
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
