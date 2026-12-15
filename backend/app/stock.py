"""Stock for one Seller x Potato type x Chamber: entries minus exits, in SQL.

Exits awaiting review count (the goods have left). `exclude_exit_id` leaves one exit out, for
re-checking an edit against everything except that exit's own old amount."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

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


def _filtered(model, stmt, *, seller_id, potato_type_id, chamber_number, up_to):
    """The one filter set Stock is summed over (entries and exits alike)."""
    for col, val in ((model.seller_id, seller_id), (model.potato_type_id, potato_type_id),
                     (model.chamber_number, chamber_number)):
        if val is not None:
            stmt = stmt.where(col == val)
    return stmt.where(model.date <= up_to) if up_to is not None else stmt


def stock_for_filters(db: Session, *, seller_id: int | None = None, potato_type_id: int | None = None,
                      chamber_number: int | None = None, up_to: date | None = None,
                      exclude_exit_id: int | None = None) -> Stock:
    """Stock summed over any filter set: each of Seller, Potato type and Chamber is optional (None = all),
    and `up_to` (inclusive, date-only) leaves out later operations. One SQL query."""
    f = {"seller_id": seller_id, "potato_type_id": potato_type_id, "chamber_number": chamber_number, "up_to": up_to}

    def total(model, col, zero, *extra):
        return _filtered(model, select(func.coalesce(func.sum(col), zero)).where(*extra), **f).scalar_subquery()

    out_extra = (Exit.id != exclude_exit_id,) if exclude_exit_id is not None else ()
    row = db.execute(select(total(Entry, Entry.weight, 0.0), total(Entry, Entry.sacks_count, 0),
                            total(Exit, Exit.weight, 0.0, *out_extra), total(Exit, Exit.sacks_count, 0, *out_extra))).one()
    return Stock(weight=round(float(row[0]) - float(row[2]), 4), sacks=int(row[1]) - int(row[3]))


@dataclass(frozen=True)
class TypeStock:
    """Stock of one Potato type with the amounts it comes from (entries in, exits out, awaiting ones included)."""
    entry_weight: float
    entry_sacks: int
    exit_weight: float
    exit_sacks: int

    @property
    def weight(self) -> float:
        return round(self.entry_weight - self.exit_weight, 4)

    @property
    def sacks(self) -> int:
        return self.entry_sacks - self.exit_sacks


def stock_by_potato_type(db: Session, *, seller_id: int | None = None, chamber_number: int | None = None,
                         up_to: date | None = None) -> dict[int, TypeStock]:
    """The same Stock as stock_for_filters, one figure per Potato type id (every type with an entry or an
    exit), in two grouped queries. Same filters, same 4-place rounding."""
    f = {"seller_id": seller_id, "potato_type_id": None, "chamber_number": chamber_number, "up_to": up_to}
    parts: dict[int, dict[str, Any]] = {}
    for model, kind in ((Entry, "entry"), (Exit, "exit")):
        stmt = _filtered(model, select(model.potato_type_id, func.sum(model.weight), func.sum(model.sacks_count))
                         .group_by(model.potato_type_id), **f)
        for type_id, weight, sacks in db.execute(stmt):
            parts.setdefault(type_id, {})[kind] = (float(weight), int(sacks))
    return {t: TypeStock(*p.get("entry", (0.0, 0)), *p.get("exit", (0.0, 0))) for t, p in parts.items()}


def stock_for(db: Session, seller_id: int, potato_type_id: int, chamber_number: int,
              exclude_exit_id: int | None = None) -> Stock:
    return stock_for_filters(db, seller_id=seller_id, potato_type_id=potato_type_id,
                             chamber_number=chamber_number, exclude_exit_id=exclude_exit_id)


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
