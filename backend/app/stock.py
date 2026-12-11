"""Stock for one Seller x Potato type x Chamber: entries minus exits, in SQL.

Exits awaiting review count (the goods have left). `exclude_exit_id` leaves one exit out, for
re-checking an edit against everything except that exit's own old amount."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Entry, Exit


@dataclass(frozen=True)
class Stock:
    weight: float  # kg, rounded to 4 places so float sums compare cleanly
    sacks: int


def stock_for(db: Session, seller_id: int, potato_type_id: int, chamber_number: int,
              exclude_exit_id: int | None = None) -> Stock:
    entered = db.execute(select(func.coalesce(func.sum(Entry.weight), 0.0), func.coalesce(func.sum(Entry.sacks_count), 0))
                         .where(Entry.seller_id == seller_id, Entry.potato_type_id == potato_type_id,
                                Entry.chamber_number == chamber_number)).one()
    out = select(func.coalesce(func.sum(Exit.weight), 0.0), func.coalesce(func.sum(Exit.sacks_count), 0)).where(
        Exit.seller_id == seller_id, Exit.potato_type_id == potato_type_id, Exit.chamber_number == chamber_number)
    if exclude_exit_id is not None:
        out = out.where(Exit.id != exclude_exit_id)
    left = db.execute(out).one()
    return Stock(weight=round(float(entered[0]) - float(left[0]), 4), sacks=int(entered[1]) - int(left[1]))
