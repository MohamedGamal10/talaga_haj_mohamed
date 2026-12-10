"""Entries (دخول): list with filters and paging, add, edit, delete. Role rules come from app.permissions."""
from __future__ import annotations

from datetime import date, datetime
from typing import Annotated as A

from fastapi import Depends, Query, Response
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import func, select

from app.audit import record
from app.auth.deps import DbSession, protected_router
from app.errors import (CHAMBER_POSITIVE, NOT_FOUND, SACKS_POSITIVE, UNKNOWN_POTATO_TYPE, UNKNOWN_SELLER,
                        WEIGHT_POSITIVE, AppError)
from app.models import Entry, PotatoType, Seller, User
from app.permissions import ensure, require
from app.routers.reference_data import Page

router = protected_router(prefix="/entries", tags=["entries"])


class EntryIn(BaseModel):
    seller_id: int
    potato_type_id: int
    weight: float
    sacks_count: int
    truck_number: str | None = None
    chamber_number: int
    date: date
    notes: str | None = None

    @field_validator("weight")
    @classmethod
    def _weight(cls, v: float) -> float:
        if not v > 0 or v == float("inf"):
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

    @field_validator("truck_number")
    @classmethod
    def _truck(cls, v: str | None) -> str | None:
        return (v.strip() or None) if v else None


class EntryOut(BaseModel):
    """No money or stock fields exist on an Entry, so every role gets the same shape."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    seller_id: int
    potato_type_id: int
    weight: float
    sacks_count: int
    truck_number: str | None
    chamber_number: int
    date: date
    notes: str | None
    uuid: str
    created_by: int | None
    updated_at: datetime
    source: str


def _snapshot(row: Entry) -> dict:
    return EntryOut.model_validate(row).model_dump(mode="json")


def _load(db, entry_id: int) -> Entry:
    row = db.get(Entry, entry_id)
    if row is None:
        raise AppError(404, *NOT_FOUND)
    return row


def _check_references(db, data: EntryIn) -> None:
    if db.get(Seller, data.seller_id) is None:
        raise AppError(422, "validation_error", UNKNOWN_SELLER)
    if db.get(PotatoType, data.potato_type_id) is None:
        raise AppError(422, "validation_error", UNKNOWN_POTATO_TYPE)


@router.get("")
def list_entries(db: DbSession, _user: A[User, Depends(require("view", "entry"))],
                 page: A[int, Query(ge=1)] = 1, page_size: A[int, Query(ge=1, le=200)] = 50,
                 seller_id: int | None = None, potato_type_id: int | None = None,
                 chamber_number: int | None = None, date_from: date | None = None,
                 date_to: date | None = None) -> Page[EntryOut]:
    # Dates are stored date-only, so "date_to" covering the whole day is just <=.
    query = select(Entry)
    for column, value in ((Entry.seller_id, seller_id), (Entry.potato_type_id, potato_type_id),
                          (Entry.chamber_number, chamber_number)):
        if value is not None:
            query = query.where(column == value)
    if date_from is not None:
        query = query.where(Entry.date >= date_from)
    if date_to is not None:
        query = query.where(Entry.date <= date_to)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(Entry.date.desc(), Entry.id.desc())
                      .limit(page_size).offset((page - 1) * page_size)).all()
    return Page(items=[EntryOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size)


@router.post("", status_code=201)
def add_entry(data: EntryIn, db: DbSession, user: A[User, Depends(require("add", "entry"))]) -> EntryOut:
    _check_references(db, data)
    row = Entry(**data.model_dump(), created_by=user.id)
    db.add(row)
    db.flush()
    record(db, user, "create", "entry", row.id, new=_snapshot(row))
    db.commit()
    return EntryOut.model_validate(row)


@router.put("/{entry_id}")
def edit_entry(entry_id: int, data: EntryIn, db: DbSession,
               user: A[User, Depends(require("edit", "entry"))]) -> EntryOut:
    row = _load(db, entry_id)
    ensure(user, "edit", "entry", row)
    _check_references(db, data)
    old = _snapshot(row)
    for key, value in data.model_dump().items():
        setattr(row, key, value)
    db.flush()
    record(db, user, "update", "entry", row.id, old=old, new=_snapshot(row))
    db.commit()
    return EntryOut.model_validate(row)


@router.delete("/{entry_id}", status_code=204)
def delete_entry(entry_id: int, db: DbSession, user: A[User, Depends(require("delete", "entry"))]) -> Response:
    row = _load(db, entry_id)
    ensure(user, "delete", "entry", row)
    record(db, user, "delete", "entry", row.id, old=_snapshot(row))
    db.delete(row)
    db.commit()
    return Response(status_code=204)
