"""Creating, editing and deleting Exits, with the stock check. Routers stay thin and only call this.

Ticket #10 (the clerk's priceless exits and the review queue) extends two seams, without rewriting
the rest:
  * resolve_pricing()  decides price, total and review status from who is calling (today: priced
                       roles only; the clerk path goes here).
  * check_stock()      the stock rule; what the refusal reveals is decided by can(user, "view", "stock").
Functions flush and record audit lines but never commit: the router commits, so the exit and its
audit lines are saved together or not at all."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.audit import record
from app.errors import (FORBIDDEN, INSUFFICIENT_STOCK, PRICE_REQUIRED, STOCK_SACKS_WARNING, UNKNOWN_REFERENCE,
                        AppError)
from app.models import Buyer, Exit, PotatoType, Seller, User
from app.permissions import can
from app.stock import Stock, stock_for

TWO_PLACES = Decimal("0.01")


def money(value: Any) -> Decimal | None:
    """A stored or submitted amount as Decimal with 2 places, half-up (stored floats go through str)."""
    if value is None:
        return None
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


@dataclass
class ExitData:
    buyer_id: int
    seller_id: int
    potato_type_id: int
    weight: float
    sacks_count: int
    chamber_number: int
    date: date
    notes: str | None = None
    price_per_unit: Decimal | None = None


@dataclass
class Pricing:
    price_per_unit: Decimal | None
    total_price: Decimal | None
    review_status: str


@dataclass
class Outcome:
    exit: Exit
    warnings: list[str] = field(default_factory=list)


def resolve_pricing(user: User, data: ExitData, existing: Exit | None) -> Pricing:
    """Price, total and review status for a create (existing is None) or an edit."""
    if not can(user, "price", "exit"):
        raise AppError(403, *FORBIDDEN)  # ticket #10 replaces this with the clerk path
    if data.price_per_unit is None:
        raise AppError(422, *PRICE_REQUIRED)
    price = money(data.price_per_unit)
    assert price is not None
    total = (Decimal(str(data.weight)) * price).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    return Pricing(price, total, "none")  # priced by an Accountant or Admin: skips the review queue


def snapshot(row: Exit) -> dict[str, Any]:
    """JSON-safe view of an exit for the audit log."""
    return {"buyer_id": row.buyer_id, "seller_id": row.seller_id, "potato_type_id": row.potato_type_id,
            "weight": row.weight, "price_per_unit": str(money(row.price_per_unit)) if row.price_per_unit is not None else None,
            "total_price": str(money(row.total_price)) if row.total_price is not None else None,
            "sacks_count": row.sacks_count, "chamber_number": row.chamber_number, "date": row.date.isoformat(),
            "notes": row.notes, "review_status": row.review_status}


def _check_references(db: Session, data: ExitData) -> None:
    if (db.get(Buyer, data.buyer_id) is None or db.get(Seller, data.seller_id) is None
            or db.get(PotatoType, data.potato_type_id) is None):
        raise AppError(422, *UNKNOWN_REFERENCE)


def check_stock(db: Session, user: User, data: ExitData, *, exclude_exit_id: int | None,
                override_stock: bool) -> tuple[list[str], Stock | None]:
    """Returns (warnings, overridden): `overridden` holds the stock figures when the Admin sold past
    the weight in stock, so the caller can log it. Raises 409 when the weight is over stock."""
    if override_stock and not can(user, "override_stock", "exit"):
        raise AppError(403, *FORBIDDEN)
    available = stock_for(db, data.seller_id, data.potato_type_id, data.chamber_number, exclude_exit_id)
    warnings: list[str] = []
    overridden: Stock | None = None
    if round(data.weight, 4) > available.weight:
        if not override_stock:
            # The one switch for what a refusal reveals: whoever may not view stock gets no figures.
            figures: dict[str, object] | None = ({"available_weight": available.weight, "available_sacks": available.sacks}
                       if can(user, "view", "stock") else None)
            raise AppError(409, *INSUFFICIENT_STOCK, extra=figures)
        overridden = available
    if data.sacks_count > available.sacks:
        warnings.append(STOCK_SACKS_WARNING)
    return warnings, overridden


def _apply(row: Exit, data: ExitData, pricing: Pricing) -> None:
    row.buyer_id, row.seller_id, row.potato_type_id = data.buyer_id, data.seller_id, data.potato_type_id
    row.weight, row.sacks_count, row.chamber_number = data.weight, data.sacks_count, data.chamber_number
    row.date, row.notes = data.date, data.notes
    row.price_per_unit = float(pricing.price_per_unit) if pricing.price_per_unit is not None else None
    row.total_price = float(pricing.total_price) if pricing.total_price is not None else None
    row.review_status = pricing.review_status


def _log_override(db: Session, user: User, row: Exit, data: ExitData, overridden: Stock) -> None:
    record(db, user, "stock_override", "exit", row.id,
           new={"requested_weight": data.weight, "available_weight": overridden.weight,
                "available_sacks": overridden.sacks})


def create_exit(db: Session, user: User, data: ExitData, *, override_stock: bool = False) -> Outcome:
    _check_references(db, data)
    pricing = resolve_pricing(user, data, None)
    warnings, overridden = check_stock(db, user, data, exclude_exit_id=None, override_stock=override_stock)
    row = Exit(created_by=user.id)
    _apply(row, data, pricing)
    db.add(row)
    db.flush()
    record(db, user, "create", "exit", row.id, new=snapshot(row))
    if overridden is not None:
        _log_override(db, user, row, data, overridden)
    return Outcome(row, warnings)


def update_exit(db: Session, user: User, row: Exit, data: ExitData, *, override_stock: bool = False) -> Outcome:
    _check_references(db, data)
    pricing = resolve_pricing(user, data, row)
    warnings, overridden = check_stock(db, user, data, exclude_exit_id=row.id, override_stock=override_stock)
    old = snapshot(row)
    _apply(row, data, pricing)
    db.flush()
    record(db, user, "update", "exit", row.id, old=old, new=snapshot(row))
    if overridden is not None:
        _log_override(db, user, row, data, overridden)
    return Outcome(row, warnings)


def delete_exit(db: Session, user: User, row: Exit) -> None:
    record(db, user, "delete", "exit", row.id, old=snapshot(row))
    db.delete(row)
