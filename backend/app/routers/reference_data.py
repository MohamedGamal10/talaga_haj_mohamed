"""Sellers, Buyers and Potato types: list (paginated), add, edit, delete.

The three resources are identical apart from the phone column and the in-use check, so one factory
builds each router. Every role rule goes through app.permissions."""
from typing import Annotated as A
from typing import Any

from fastapi import Depends, Query, Response
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import func, select

from app.audit import record
from app.auth.deps import DbSession, protected_router
from app.common import Page, get_or_404, used_by
from app.errors import IN_USE_BUYER, IN_USE_POTATO_TYPE, IN_USE_SELLER, NAME_REQUIRED, AppError
from app.models import Buyer, Entry, Exit, PotatoType, Seller, User
from app.permissions import require

def _trimmed(value: str | None) -> str | None:
    value = value.strip() if isinstance(value, str) else value
    return value or None


class NameIn(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError(NAME_REQUIRED)
        return value


class NameAndPhoneIn(NameIn):
    phone: str | None = None

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str | None) -> str | None:
        return _trimmed(value)


class TypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class PersonOut(TypeOut):
    phone: str | None


def make_router(*, prefix: str, resource: str, model: Any, body: type[NameIn], out: type[TypeOut],
                in_use_error: tuple[str, str], in_use) -> Any:
    router = protected_router(prefix=prefix, tags=[prefix.strip("/")])

    def snapshot(row: Any) -> dict[str, Any]:
        return out.model_validate(row).model_dump()

    @router.get("")
    def list_(db: DbSession, _user: A[User, Depends(require("view", resource))],
              page: A[int, Query(ge=1)] = 1, page_size: A[int, Query(ge=1, le=200)] = 50) -> Page[out]:  # type: ignore[valid-type]
        total = db.scalar(select(func.count()).select_from(model)) or 0
        rows = db.scalars(select(model).order_by(model.name, model.id)
                          .limit(page_size).offset((page - 1) * page_size)).all()
        return Page(items=[out.model_validate(r) for r in rows], total=total, page=page, page_size=page_size)

    @router.post("", status_code=201)
    def add(data: body, db: DbSession, user: A[User, Depends(require("add", resource))]) -> out:  # type: ignore[valid-type]
        row = model(**data.model_dump())  # type: ignore[attr-defined]
        db.add(row)
        db.flush()
        record(db, user, "create", resource, row.id, new=snapshot(row))
        db.commit()
        return out.model_validate(row)

    @router.put("/{record_id}")
    def edit(record_id: int, data: body, db: DbSession,  # type: ignore[valid-type]
             user: A[User, Depends(require("edit", resource))]) -> out:  # type: ignore[valid-type]
        row = get_or_404(db, model, record_id)
        old = snapshot(row)
        for key, value in data.model_dump().items():  # type: ignore[attr-defined]
            setattr(row, key, value)
        record(db, user, "update", resource, row.id, old=old, new=snapshot(row))
        db.commit()
        return out.model_validate(row)

    @router.delete("/{record_id}", status_code=204)
    def delete(record_id: int, db: DbSession, user: A[User, Depends(require("delete", resource))]) -> Response:
        row = get_or_404(db, model, record_id)
        if in_use(db, record_id):
            raise AppError(409, *in_use_error)
        record(db, user, "delete", resource, row.id, old=snapshot(row))
        db.delete(row)
        db.commit()
        return Response(status_code=204)

    return router


sellers = make_router(prefix="/sellers", resource="seller", model=Seller, body=NameAndPhoneIn, out=PersonOut,
                      in_use_error=IN_USE_SELLER, in_use=used_by("seller_id", (Entry, Exit)))
buyers = make_router(prefix="/buyers", resource="buyer", model=Buyer, body=NameAndPhoneIn, out=PersonOut,
                     in_use_error=IN_USE_BUYER, in_use=used_by("buyer_id", (Exit,)))
potato_types = make_router(prefix="/potato-types", resource="potato_type", model=PotatoType, body=NameIn,
                           out=TypeOut, in_use_error=IN_USE_POTATO_TYPE,
                           in_use=used_by("potato_type_id", (Entry, Exit)))
