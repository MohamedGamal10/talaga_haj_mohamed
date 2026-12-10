"""Exits (list, get, add, edit, delete) and the stock lookup used by the exit form."""
from __future__ import annotations

import math
from datetime import date
from decimal import Decimal
from typing import Annotated as A
from typing import Any

from fastapi import Depends, Query, Response
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import Select, func, select

from app.auth.deps import DbSession, protected_router
from app.errors import (CHAMBER_POSITIVE, NOT_FOUND, PRICE_POSITIVE, SACKS_POSITIVE, WEIGHT_POSITIVE, AppError)
from app.exits_service import ExitData, create_exit, delete_exit, money, update_exit
from app.models import Buyer, Exit, PotatoType, Seller, User
from app.permissions import RoleSchemas, ensure, require
from app.routers.reference_data import Page
from app.stock import stock_for

router = protected_router(prefix="/exits", tags=["exits"])
stock_router = protected_router(prefix="/stock", tags=["stock"])


class ExitIn(BaseModel):
    buyer_id: int
    seller_id: int
    potato_type_id: int
    weight: float
    price_per_unit: Decimal | None = None
    sacks_count: int
    chamber_number: int
    date: date
    notes: str | None = None
    override_stock: bool = False

    @field_validator("weight")
    @classmethod
    def _weight(cls, v: float) -> float:
        if not math.isfinite(v) or v <= 0:
            raise ValueError(WEIGHT_POSITIVE)
        return v

    @field_validator("sacks_count")
    @classmethod
    def _sacks(cls, v: int) -> int:
        if v <= 0:
            raise ValueError(SACKS_POSITIVE)
        return v

    @field_validator("chamber_number")
    @classmethod
    def _chamber(cls, v: int) -> int:
        if v <= 0:
            raise ValueError(CHAMBER_POSITIVE)
        return v

    @field_validator("price_per_unit")
    @classmethod
    def _price(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and (not v.is_finite() or v <= 0):
            raise ValueError(PRICE_POSITIVE)
        return v

    @field_validator("notes")
    @classmethod
    def _notes(cls, v: str | None) -> str | None:
        return (v.strip() or None) if isinstance(v, str) else v

    def data(self) -> ExitData:
        return ExitData(**self.model_dump(exclude={"override_stock"}))


class ExitClerkOut(BaseModel):
    """What a clerk sees (ticket #10 uses it): no price, no total, no stock."""
    model_config = ConfigDict(from_attributes=True)
    id: int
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
    review_status: str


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


def _view(user: User, row: Any, warnings: list[str] | None = None) -> dict[str, Any]:
    exit_, buyer, seller, ptype = row
    flat = {c.key: getattr(exit_, c.key) for c in Exit.__table__.columns}
    flat.update(buyer_name=buyer, seller_name=seller, potato_type_name=ptype)
    out = SCHEMAS.dump(user, flat)
    if warnings is not None:
        out["warnings"] = warnings
    return out


def _one(db: Any, exit_id: int) -> Any:
    row = db.execute(_query().where(Exit.id == exit_id)).first()
    if row is None:
        raise AppError(404, *NOT_FOUND)
    return row


@router.get("")
def list_exits(db: DbSession, user: A[User, Depends(require("view", "exit"))],
               buyer_id: int | None = None, seller_id: int | None = None, potato_type_id: int | None = None,
               chamber_number: int | None = None, date_from: date | None = None, date_to: date | None = None,
               review_status: str | None = None,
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
    return Page(items=[_view(user, r) for r in rows], total=total, page=page, page_size=page_size)


@router.get("/{exit_id}")
def get_exit(exit_id: int, db: DbSession, user: A[User, Depends(require("view", "exit"))]) -> dict[str, Any]:
    return _view(user, _one(db, exit_id))


@router.post("", status_code=201)
def add_exit(data: ExitIn, db: DbSession, user: A[User, Depends(require("add", "exit"))]) -> dict[str, Any]:
    outcome = create_exit(db, user, data.data(), override_stock=data.override_stock)
    db.commit()
    return _view(user, _one(db, outcome.exit.id), outcome.warnings)


@router.put("/{exit_id}")
def edit_exit(exit_id: int, data: ExitIn, db: DbSession,
              user: A[User, Depends(require("edit", "exit"))]) -> dict[str, Any]:
    row = db.get(Exit, exit_id)
    if row is None:
        raise AppError(404, *NOT_FOUND)
    ensure(user, "edit", "exit", row)
    outcome = update_exit(db, user, row, data.data(), override_stock=data.override_stock)
    db.commit()
    return _view(user, _one(db, exit_id), outcome.warnings)


@router.delete("/{exit_id}", status_code=204)
def remove_exit(exit_id: int, db: DbSession, user: A[User, Depends(require("delete", "exit"))]) -> Response:
    row = db.get(Exit, exit_id)
    if row is None:
        raise AppError(404, *NOT_FOUND)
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
