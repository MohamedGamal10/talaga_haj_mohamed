"""Entries (دخول): list with filters and paging, add, edit, delete. Role rules come from app.permissions."""
from __future__ import annotations

from datetime import date, datetime
from typing import Annotated as A

from fastapi import Depends, Query, Response
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import func, select

from app.audit import record
from app.auth.deps import DbSession, protected_router
from app.common import Chamber, Page, Sacks, Weight, check_references, check_version, get_or_404
from app.models import Entry, User
from app.permissions import ensure, require
from app.stock import check_entry_change, log_entry_override

router = protected_router(prefix="/entries", tags=["entries"])


class EntryIn(BaseModel):
    seller_id: int
    potato_type_id: int
    weight: Weight
    sacks_count: Sacks
    truck_number: str | None = None
    chamber_number: Chamber
    date: date
    notes: str | None = None
    override_stock: bool = False  # Admin only; used when editing

    @field_validator("truck_number")
    @classmethod
    def _truck(cls, v: str | None) -> str | None:
        return (v.strip() or None) if v else None


class EntryEdit(EntryIn):
    version: int  # the version the user loaded (ADR 0004)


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
    version: int
    created_by: int | None
    updated_at: datetime
    source: str
    warnings: list[str] = []


def _snapshot(row: Entry) -> dict:
    return EntryOut.model_validate(row).model_dump(mode="json", exclude={"warnings", "version"})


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


@router.get("/{entry_id}")
def get_entry(entry_id: int, db: DbSession, _user: A[User, Depends(require("view", "entry"))]) -> EntryOut:
    """One Entry as it is now (the frontend reloads a record into its form after a stale_version)."""
    return EntryOut.model_validate(get_or_404(db, Entry, entry_id))


@router.post("", status_code=201)
def add_entry(data: EntryIn, db: DbSession, user: A[User, Depends(require("add", "entry"))]) -> EntryOut:
    check_references(db, seller_id=data.seller_id, potato_type_id=data.potato_type_id)
    row = Entry(**data.model_dump(exclude={"override_stock"}), created_by=user.id)
    db.add(row)
    db.flush()
    record(db, user, "create", "entry", row.id, new=_snapshot(row))
    db.commit()
    return EntryOut.model_validate(row)


@router.put("/{entry_id}")
def edit_entry(entry_id: int, data: EntryEdit, db: DbSession,
               user: A[User, Depends(require("edit", "entry"))]) -> EntryOut:
    row = get_or_404(db, Entry, entry_id)
    ensure(user, "edit", "entry", row)
    check_version(row, data.version)
    check_references(db, seller_id=data.seller_id, potato_type_id=data.potato_type_id)
    fields = data.model_dump(exclude={"override_stock", "version"})
    warnings, overridden = check_entry_change(db, user, row, new=fields, override_stock=data.override_stock)
    old = _snapshot(row)
    for key, value in fields.items():
        setattr(row, key, value)
    db.flush()
    record(db, user, "update", "entry", row.id, old=old, new=_snapshot(row))
    if overridden is not None:
        log_entry_override(db, user, row.id, overridden)
    db.commit()
    return EntryOut.model_validate(row).model_copy(update={"warnings": warnings})


@router.delete("/{entry_id}", status_code=204)
def delete_entry(entry_id: int, db: DbSession, user: A[User, Depends(require("delete", "entry"))],
                 override_stock: bool = False) -> Response:
    row = get_or_404(db, Entry, entry_id)
    ensure(user, "delete", "entry", row)
    _warnings, overridden = check_entry_change(db, user, row, new=None, override_stock=override_stock)
    if overridden is not None:
        log_entry_override(db, user, row.id, overridden)
    record(db, user, "delete", "entry", row.id, old=_snapshot(row))
    db.delete(row)
    db.commit()
    return Response(status_code=204)
