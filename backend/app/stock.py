"""Stock for one Seller x Potato type x Chamber: entries minus exits, in SQL.

Exits awaiting review count (the goods have left). `exclude_exit_id` leaves one exit out, for
re-checking an edit against everything except that exit's own old amount. `entry` is referenced as
a table object so this module does not depend on the Entry model."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import column, func, select, table
from sqlalchemy.orm import Session

from app.models import Exit

_entry = table("entry", column("seller_id"), column("potato_type_id"), column("chamber_number"),
               column("weight"), column("sacks_count"))


@dataclass(frozen=True)
class Stock:
    weight: float  # kg, rounded to 4 places so float sums compare cleanly
    sacks: int


def stock_for(db: Session, seller_id: int, potato_type_id: int, chamber_number: int,
              exclude_exit_id: int | None = None) -> Stock:
    e = _entry.c
    entered = db.execute(select(func.coalesce(func.sum(e.weight), 0.0), func.coalesce(func.sum(e.sacks_count), 0))
                         .where(e.seller_id == seller_id, e.potato_type_id == potato_type_id,
                                e.chamber_number == chamber_number)).one()
    out = select(func.coalesce(func.sum(Exit.weight), 0.0), func.coalesce(func.sum(Exit.sacks_count), 0)).where(
        Exit.seller_id == seller_id, Exit.potato_type_id == potato_type_id, Exit.chamber_number == chamber_number)
    if exclude_exit_id is not None:
        out = out.where(Exit.id != exclude_exit_id)
    left = db.execute(out).one()
    return Stock(weight=round(float(entered[0]) - float(left[0]), 4), sacks=int(entered[1]) - int(left[1]))
