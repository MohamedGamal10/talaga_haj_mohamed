"""Exits (list, get, add, edit, delete) and the stock lookup used by the exit form."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Annotated as A
from typing import Any

from fastapi import Depends, Query, Response
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import Select, func, select

from app.auth.deps import DbSession, protected_router
from app.common import Chamber, Page, Price, Sacks, Weight, get_or_404
from app.exits_service import (ExitData, changes_for, confirm_exit, create_exit, delete_exit, money, price_exit,
                               update_exit)
from app.models import QUEUED, Buyer, Exit, PotatoType, ReviewStatus, Seller, User
from app.permissions import RoleSchemas, ensure, require
from app.stock import stock_for

router = protected_router(prefix="/exits", tags=["exits"])
stock_router = protected_router(prefix="/stock", tags=["stock"])
queue_router = protected_router(prefix="/review-queue", tags=["review-queue"])


class ExitIn(BaseModel):
    buyer_id: int
    seller_id: int
    potato_type_id: int
    weight: Weight
    price_per_unit: Price | None = None
    sacks_count: Sacks
    chamber_number: Chamber
    date: date
    notes: str | None = None
    override_stock: bool = False

    @field_validator("notes")
    @classmethod
    def _notes(cls, v: str | None) -> str | None:
        return (v.strip() or None) if isinstance(v, str) else v

    def data(self) -> ExitData:
        return ExitData(**self.model_dump(exclude={"override_stock"}))


class ExitEdit(ExitIn):
    version: int  # the version the user loaded (ADR 0004)

    def data(self) -> ExitData:
        return ExitData(**self.model_dump(exclude={"override_stock", "version"}))


class ExitClerkOut(BaseModel):
    """What a clerk sees (ticket #10 uses it): no price, no total, no stock."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    version: int
    buyer_id: int
    buyer_name: str
    seller_id: int
    seller_name: str
    potato_type_id: int
    potato_type_name: str
    weight: float
    sacks_count: int
    chamber_number: int
    date: date
    notes: str | None
    review_status: ReviewStatus
    created_by: int | None


class ExitOut(ExitClerkOut):
    price_per_unit: Decimal | None
    total_price: Decimal | None

    @field_validator("price_per_unit", "total_price", mode="before")
    @classmethod
    def _two_places(cls, v: Any) -> Decimal | None:
        return money(v)


SCHEMAS = RoleSchemas(full=ExitOut, clerk=ExitClerkOut)


def _query() -> Select[Any]:
    return (select(Exit, Buyer.name, Seller.name, PotatoType.name)  # type: ignore[return-value]
            .join(Buyer, Buyer.id == Exit.buyer_id).join(Seller, Seller.id == Exit.seller_id)
            .join(PotatoType, PotatoType.id == Exit.potato_type_id))


def _views(db: Any, user: User, rows: Sequence[Any], warnings: list[str] | None = None) -> list[dict[str, Any]]:
    """Output dicts for a page of (Exit, buyer, seller, type) rows; `changes` is loaded in one query."""
    changes = changes_for(db, user, [r[0] for r in rows])
    out = []
    for exit_, buyer, seller, ptype in rows:
        flat = {c.key: getattr(exit_, c.key) for c in Exit.__table__.columns}
        flat.update(buyer_name=buyer, seller_name=seller, potato_type_name=ptype)
        item = SCHEMAS.dump(user, flat)
        if warnings is not None:
            item["warnings"] = warnings
        if exit_.id in changes:
            item["changes"] = changes[exit_.id]
        out.append(item)
    return out


def _one(db: Any, user: User, exit_id: int, warnings: list[str] | None = None) -> dict[str, Any]:
    row = db.execute(_query().where(Exit.id == exit_id)).first()
    if row is None:
        get_or_404(db, Exit, exit_id)  # raises the 404
    return _views(db, user, [row], warnings)[0]


@router.get("")
def list_exits(db: DbSession, user: A[User, Depends(require("view", "exit"))],
               buyer_id: int | None = None, seller_id: int | None = None, potato_type_id: int | None = None,
               chamber_number: int | None = None, date_from: date | None = None, date_to: date | None = None,
               review_status: ReviewStatus | None = None,
               page: A[int, Query(ge=1)] = 1, page_size: A[int, Query(ge=1, le=200)] = 50) -> Page[dict[str, Any]]:
    filters = []
    for column, value in ((Exit.buyer_id, buyer_id), (Exit.seller_id, seller_id), (Exit.potato_type_id, potato_type_id),
                          (Exit.chamber_number, chamber_number), (Exit.review_status, review_status)):
        if value is not None:
            filters.append(column == value)
    if date_from is not None:
        filters.append(Exit.date >= date_from)
    if date_to is not None:
        filters.append(Exit.date <= date_to)
    total = db.scalar(select(func.count()).select_from(Exit).where(*filters)) or 0
    rows = db.execute(_query().where(*filters).order_by(Exit.date.desc(), Exit.id.desc())
                      .limit(page_size).offset((page - 1) * page_size)).all()
    return Page(items=_views(db, user, rows), total=total, page=page, page_size=page_size)


class PriceIn(BaseModel):
    price_per_unit: Price
    version: int


class ConfirmIn(BaseModel):
    version: int


@queue_router.get("")
def review_queue(db: DbSession, user: A[User, Depends(require("review", "exit"))],
                 page: A[int, Query(ge=1)] = 1, page_size: A[int, Query(ge=1, le=200)] = 50) -> Page[dict[str, Any]]:
    """Exits waiting for the Accountant (عمليات تحتاج مراجعة), oldest first."""
    where = Exit.review_status.in_(QUEUED)
    total = db.scalar(select(func.count()).select_from(Exit).where(where)) or 0
    rows = db.execute(_query().where(where).order_by(Exit.date, Exit.id)
                      .limit(page_size).offset((page - 1) * page_size)).all()
    return Page(items=_views(db, user, rows), total=total, page=page, page_size=page_size)


@queue_router.get("/count")
def review_queue_count(db: DbSession, _user: A[User, Depends(require("review", "exit"))]) -> dict[str, int]:
    return {"count": db.scalar(select(func.count()).select_from(Exit).where(Exit.review_status.in_(QUEUED))) or 0}


@router.post("/{exit_id}/price")
def price_queued_exit(exit_id: int, data: PriceIn, db: DbSession,
                      user: A[User, Depends(require("review", "exit"))]) -> dict[str, Any]:
    price_exit(db, user, get_or_404(db, Exit, exit_id), data.price_per_unit, data.version)
    db.commit()
    return _one(db, user, exit_id)


@router.post("/{exit_id}/confirm")
def confirm_queued_exit(exit_id: int, data: ConfirmIn, db: DbSession, user: A[User, Depends(require("review", "exit"))]) -> dict[str, Any]:
    confirm_exit(db, user, get_or_404(db, Exit, exit_id), data.version)
    db.commit()
    return _one(db, user, exit_id)


@router.get("/{exit_id}")
def get_exit(exit_id: int, db: DbSession, user: A[User, Depends(require("view", "exit"))]) -> dict[str, Any]:
    return _one(db, user, exit_id)


@router.post("", status_code=201)
def add_exit(data: ExitIn, db: DbSession, user: A[User, Depends(require("add", "exit"))]) -> dict[str, Any]:
    outcome = create_exit(db, user, data.data(), override_stock=data.override_stock)
    db.commit()
    return _one(db, user, outcome.exit.id, outcome.warnings)


@router.put("/{exit_id}")
def edit_exit(exit_id: int, data: ExitEdit, db: DbSession,
              user: A[User, Depends(require("edit", "exit"))]) -> dict[str, Any]:
    row = get_or_404(db, Exit, exit_id)
    ensure(user, "edit", "exit", row)
    outcome = update_exit(db, user, row, data.data(), data.version, override_stock=data.override_stock)
    db.commit()
    return _one(db, user, exit_id, outcome.warnings)


@router.delete("/{exit_id}", status_code=204)
def remove_exit(exit_id: int, db: DbSession, user: A[User, Depends(require("delete", "exit"))]) -> Response:
    row = get_or_404(db, Exit, exit_id)
    ensure(user, "delete", "exit", row)
    delete_exit(db, user, row)
    db.commit()
    return Response(status_code=204)


@stock_router.get("")
def stock_lookup(db: DbSession, _user: A[User, Depends(require("view", "stock"))],
                 seller_id: int, potato_type_id: int, chamber_number: int,
                 exclude_exit_id: int | None = None) -> dict[str, float | int]:
    s = stock_for(db, seller_id, potato_type_id, chamber_number, exclude_exit_id)
    return {"weight": s.weight, "sacks": s.sacks}
