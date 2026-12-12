"""Creating, editing and deleting Exits, with the stock check and the review queue. Routers stay thin.

  * resolve_pricing()  decides price, total and review status from who is calling.
  * check_stock()      the stock rule; what the refusal reveals is decided by can(user, "view", "stock").
  * changes_for()      what changed since the last review, for a whole page of exits in one query.

Money is stored as sent (price) and as the raw product (total), like legacy; it is rounded half-up to
2 places only on output (money()).
Functions flush and record audit lines but never commit: the router commits, so the exit and its
audit lines are saved together or not at all."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import record
from app.common import check_references, check_version
from app.errors import FORBIDDEN, INSUFFICIENT_STOCK, NOT_IN_QUEUE, PRICE_REQUIRED, STOCK_SACKS_WARNING, AppError
from app.models import QUEUED, AuditLog, Exit, ReviewStatus, User
from app.permissions import RULES, can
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
    price_per_unit: float | None  # as sent
    total_price: float | None  # the raw product weight x price, not rounded
    review_status: ReviewStatus


@dataclass
class Outcome:
    exit: Exit
    warnings: list[str] = field(default_factory=list)


def resolve_pricing(user: User, data: ExitData, existing: Exit | None) -> Pricing:
    """Price, total and review status for a create (existing is None) or an edit."""
    if not can(user, "price", "exit"):
        # The clerk path (ADR 0002): no price may be sent; the exit waits in the review queue.
        if data.price_per_unit is not None:
            raise AppError(403, *FORBIDDEN)
        if existing is None or existing.price_per_unit is None:
            return Pricing(None, None, ReviewStatus.AWAITING)
        kept = existing.price_per_unit  # the price per kg is kept, the total follows the new weight
        return Pricing(kept, data.weight * kept, ReviewStatus.AWAITING_EDITED)
    if data.price_per_unit is None:
        raise AppError(422, *PRICE_REQUIRED)
    price = float(data.price_per_unit)
    return Pricing(price, data.weight * price, ReviewStatus.NONE)  # priced by an Accountant or Admin: skips the queue


def snapshot(row: Exit) -> dict[str, Any]:
    """JSON-safe view of an exit for the audit log."""
    return {"buyer_id": row.buyer_id, "seller_id": row.seller_id, "potato_type_id": row.potato_type_id,
            "weight": row.weight, "price_per_unit": str(money(row.price_per_unit)) if row.price_per_unit is not None else None,
            "total_price": str(money(row.total_price)) if row.total_price is not None else None,
            "sacks_count": row.sacks_count, "chamber_number": row.chamber_number, "date": row.date.isoformat(),
            "notes": row.notes, "review_status": row.review_status}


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
    row.price_per_unit, row.total_price, row.review_status = pricing.price_per_unit, pricing.total_price, pricing.review_status.value


def _log_override(db: Session, user: User, row: Exit, data: ExitData, overridden: Stock) -> None:
    record(db, user, "stock_override", "exit", row.id,
           new={"requested_weight": data.weight, "available_weight": overridden.weight,
                "available_sacks": overridden.sacks})


def create_exit(db: Session, user: User, data: ExitData, *, override_stock: bool = False) -> Outcome:
    check_references(db, seller_id=data.seller_id, buyer_id=data.buyer_id, potato_type_id=data.potato_type_id)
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


def update_exit(db: Session, user: User, row: Exit, data: ExitData, version: int, *, override_stock: bool = False) -> Outcome:
    check_version(row, version)
    check_references(db, seller_id=data.seller_id, buyer_id=data.buyer_id, potato_type_id=data.potato_type_id)
    pricing = resolve_pricing(user, data, row)
    warnings, overridden = check_stock(db, user, data, exclude_exit_id=row.id, override_stock=override_stock)
    old = snapshot(row)
    was = ReviewStatus(row.review_status)
    _apply(row, data, pricing)
    db.flush()
    record(db, user, _update_action(was, pricing.review_status), "exit", row.id, old=old, new=snapshot(row))
    if overridden is not None:
        _log_override(db, user, row, data, overridden)
    return Outcome(row, warnings)


def _update_action(was: ReviewStatus, now: ReviewStatus) -> str:
    """Review events get their own audit action (story 64); other edits are plain updates."""
    if was is ReviewStatus.NONE and now is ReviewStatus.AWAITING_EDITED:
        return "returned_after_edit"
    if was in QUEUED and now is ReviewStatus.NONE:
        return "reviewed_by_edit"
    return "update"


def delete_exit(db: Session, user: User, row: Exit) -> None:
    record(db, user, "delete", "exit", row.id, old=snapshot(row))
    db.delete(row)


# Audit actions that mark a review: the snapshot after one of them is what "changed since review" compares to.
# A direct "update" counts too: an Accountant or Admin editing an already reviewed exit accepts its new state.
REVIEW_ACTIONS = ("price", "confirm", "reviewed_by_edit", "update")
_MONEY = {"price_per_unit", "total_price"}


def price_exit(db: Session, user: User, row: Exit, price_per_unit: Decimal, version: int) -> Exit:
    """The Accountant prices a queued exit: sets the price, computes the total, leaves the queue."""
    check_version(row, version)
    if row.review_status not in QUEUED:
        raise AppError(409, *NOT_IN_QUEUE)
    old = snapshot(row)
    price = float(price_per_unit)
    row.price_per_unit, row.total_price = price, row.weight * price
    row.review_status = ReviewStatus.NONE.value
    db.flush()
    record(db, user, "price", "exit", row.id, old=old, new=snapshot(row))
    return row


def confirm_exit(db: Session, user: User, row: Exit, version: int) -> Exit:
    """The Accountant accepts an edited exit as it is (price per kg kept): it leaves the queue."""
    check_version(row, version)
    if row.review_status not in QUEUED:
        raise AppError(409, *NOT_IN_QUEUE)
    if row.price_per_unit is None:
        raise AppError(422, *PRICE_REQUIRED)  # never priced: there is nothing to confirm
    old = snapshot(row)
    row.review_status = ReviewStatus.NONE.value
    db.flush()
    record(db, user, "confirm", "exit", row.id, old=old, new=snapshot(row))
    return row


def changes_for(db: Session, user: User, rows: list[Exit]) -> dict[int, dict[str, Any]]:
    """For exits edited after their last review: {exit id: {"old": state at that review, "new": now}}.
    One query for all `rows` (a page). Whoever may not price gets no money fields in it."""
    edited = {r.id: r for r in rows if r.review_status == ReviewStatus.AWAITING_EDITED}
    if not edited:
        return {}
    # The baseline is the latest state an Accountant or Admin accepted: a review action (or direct edit) by
    # someone who may price, whose new review status is reviewed.
    pricers = [role for role in RULES["exit"] if RULES["exit"][role].get("price")]
    last = (select(func.max(AuditLog.id)).join(User, User.id == AuditLog.user_id)
            .where(AuditLog.record_type == "exit", AuditLog.record_id.in_(list(edited)),
                   AuditLog.action.in_(REVIEW_ACTIONS), User.role.in_(pricers),
                   AuditLog.new_values["review_status"].as_string() == ReviewStatus.NONE.value)
            .group_by(AuditLog.record_id))
    hide = set() if can(user, "price", "exit") else _MONEY

    def visible(values: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in values.items() if k not in hide}

    out: dict[int, dict[str, Any]] = {}
    for line in db.scalars(select(AuditLog).where(AuditLog.id.in_(last))):
        if line.record_id is not None and isinstance(line.new_values, dict):
            out[line.record_id] = {"old": visible(line.new_values), "new": visible(snapshot(edited[line.record_id]))}
    return out
