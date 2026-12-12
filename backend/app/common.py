"""Pieces shared by several routers: Page, get_or_404, the input validators, the reference check."""
from __future__ import annotations

import math
from decimal import Decimal
from collections.abc import Callable
from typing import Annotated, Any, Generic, TypeVar

from pydantic import AfterValidator, BaseModel
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.errors import (CHAMBER_POSITIVE, NOT_FOUND, PRICE_POSITIVE, SACKS_POSITIVE, STALE_VERSION, UNKNOWN_BUYER, UNKNOWN_POTATO_TYPE,
                        UNKNOWN_SELLER, WEIGHT_POSITIVE, AppError)
from app.models import Buyer, PotatoType, Seller

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


def get_or_404(db: Session, model: type[T], record_id: int) -> T:
    row = db.get(model, record_id)
    if row is None:
        raise AppError(404, *NOT_FOUND)
    return row


def _weight(v: float) -> float:
    if not math.isfinite(v) or v <= 0:
        raise ValueError(WEIGHT_POSITIVE)
    return v


def _sacks(v: int) -> int:
    if v <= 0:
        raise ValueError(SACKS_POSITIVE)
    return v


def _chamber(v: int) -> int:
    if v <= 0:  # deliberate difference from legacy, which accepted negative chambers
        raise ValueError(CHAMBER_POSITIVE)
    return v


def _price(v: Decimal) -> Decimal:
    if not v.is_finite() or v <= 0:
        raise ValueError(PRICE_POSITIVE)
    return v


Weight = Annotated[float, AfterValidator(_weight)]
Sacks = Annotated[int, AfterValidator(_sacks)]
Chamber = Annotated[int, AfterValidator(_chamber)]
Price = Annotated[Decimal, AfterValidator(_price)]


def check_references(db: Session, *, seller_id: int | None = None, buyer_id: int | None = None,
                     potato_type_id: int | None = None) -> None:
    """422 unless every given id exists."""
    checks: list[tuple[type[Any], int | None, tuple[str, str]]] = [
        (Seller, seller_id, UNKNOWN_SELLER), (Buyer, buyer_id, UNKNOWN_BUYER),
        (PotatoType, potato_type_id, UNKNOWN_POTATO_TYPE)]
    for model, value, error in checks:
        if value is not None and db.get(model, value) is None:
            raise AppError(422, *error)


def used_by(column_name: str, models: tuple[type[Any], ...]) -> Callable[[Session, int], bool]:
    """A check "does any row of these models point at this id through `column_name`" (EXISTS queries)."""
    def check(db: Session, record_id: int) -> bool:
        return any(db.scalar(select(exists().where(getattr(model, column_name) == record_id))) for model in models)

    return check


def check_version(row: Any, version: int) -> None:
    """Refuse (409 stale_version) an edit, price or confirm made on an out-of-date copy of the record
    (ADR 0004), then bump the version. Call it after the write lock is held, before any change."""
    if row.version != version:
        raise AppError(409, *STALE_VERSION)
    row.version = version + 1
