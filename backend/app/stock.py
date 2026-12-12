"""Stock for one Seller x Potato type x Chamber: entries minus exits, in SQL.

Exits awaiting review count (the goods have left). `exclude_exit_id` leaves one exit out, for
re-checking an edit against everything except that exit's own old amount."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import record
from app.errors import FORBIDDEN, INSUFFICIENT_STOCK_ENTRY, STOCK_SACKS_WARNING, AppError
from app.models import Entry, Exit, User
from app.permissions import can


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


def check_entry_change(db: Session, user: User, row: Entry, *, new: dict | None, override_stock: bool) -> tuple[list[str], dict | None]:
    """The Stock rule for changing or deleting an Entry (`new` is None for a delete): the weight that
    leaves the place the entry is in must not push that place below zero. Same shape as the exit check:
    weight over stock is a 409 (figures only for who may view stock), only the Admin may override it,
    sacks only warn. Returns (warnings, overridden figures or None); the caller logs the override."""
    if override_stock and not can(user, "override_stock", "entry"):
        raise AppError(403, *FORBIDDEN)
    same_place = new is not None and (new["seller_id"], new["potato_type_id"], new["chamber_number"]) == (
        row.seller_id, row.potato_type_id, row.chamber_number)
    kept_w = new["weight"] if same_place and new else 0.0
    kept_s = new["sacks_count"] if same_place and new else 0
    leaving_w, leaving_s = row.weight - kept_w, row.sacks_count - kept_s
    if leaving_w <= 0 and leaving_s <= 0:
        return [], None
    now = stock_for(db, row.seller_id, row.potato_type_id, row.chamber_number)
    left = Stock(weight=round(now.weight - leaving_w, 4), sacks=now.sacks - leaving_s)
    warnings: list[str] = []
    overridden: dict | None = None
    if leaving_w > 0 and left.weight < 0:
        if not override_stock:
            figures: dict[str, object] | None = ({"available_weight": now.weight, "available_sacks": now.sacks}
                                                 if can(user, "view", "stock") else None)
            raise AppError(409, *INSUFFICIENT_STOCK_ENTRY, extra=figures)
        overridden = {"available_weight": now.weight, "available_sacks": now.sacks,
                      "weight_after": left.weight, "sacks_after": left.sacks}
    if leaving_s > 0 and left.sacks < 0:
        warnings.append(STOCK_SACKS_WARNING)
    return warnings, overridden


def log_entry_override(db: Session, user: User, entry_id: int, overridden: dict) -> None:
    record(db, user, "stock_override", "entry", entry_id, new=overridden)
