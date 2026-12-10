"""ORM models. Only what the code reads so far; the other tables join as their routers arrive.

Column names and types match the migrated schema (alembic revisions 0001 + 0002)."""
from __future__ import annotations

import uuid as uuid_lib
from datetime import UTC, datetime
from datetime import date as date_type

from typing import Any

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

def utcnow() -> datetime:
    """Naive UTC, the format the legacy rows use ('2025-05-12 18:50:23.407915')."""
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100))
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_login: Mapped[datetime | None] = mapped_column(DateTime)
    must_change_password: Mapped[bool] = mapped_column(Boolean, server_default=text("0"), default=False)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"))
    action: Mapped[str] = mapped_column(String(40))
    record_type: Mapped[str] = mapped_column(String(40))
    record_id: Mapped[int | None] = mapped_column(Integer)
    old_values: Mapped[Any | None] = mapped_column(JSON)
    new_values: Mapped[Any | None] = mapped_column(JSON)


class PotatoType(Base):
    __tablename__ = "potato_type"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))


class Seller(Base):
    __tablename__ = "seller"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(20))


class Buyer(Base):
    __tablename__ = "buyer"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(20))


# --- Exit (ticket #9). Matches revision 0002: date-only, nullable prices, review_status. ---
import uuid as _uuid  # noqa: E402
from datetime import date as _date  # noqa: E402

from sqlalchemy import CheckConstraint, Date, Float, Numeric, Text  # noqa: E402


class Exit(Base):
    __tablename__ = "exit"
    __table_args__ = (CheckConstraint("source IN ('server', 'offline')", name="ck_exit_source"),
                      CheckConstraint("review_status IN ('none', 'awaiting', 'awaiting_edited')", name="ck_exit_review_status"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    buyer_id: Mapped[int] = mapped_column(Integer, ForeignKey("buyer.id", ondelete="RESTRICT"), index=True)
    seller_id: Mapped[int] = mapped_column(Integer, ForeignKey("seller.id", ondelete="RESTRICT"), index=True)
    potato_type_id: Mapped[int] = mapped_column(Integer, ForeignKey("potato_type.id", ondelete="RESTRICT"), index=True)
    weight: Mapped[float] = mapped_column(Float)
    # Money columns come back as floats (SQLite has no exact numeric); the API layer converts to Decimal.
    price_per_unit: Mapped[float | None] = mapped_column(Numeric(14, 4, asdecimal=False))
    total_price: Mapped[float | None] = mapped_column(Numeric(14, 4, asdecimal=False))
    sacks_count: Mapped[int] = mapped_column(Integer)
    chamber_number: Mapped[int] = mapped_column(Integer)
    date: Mapped[_date] = mapped_column(Date, index=True)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, default=lambda: str(_uuid.uuid4()))
    source: Mapped[str] = mapped_column(String(10), default="server", server_default="server")
    review_status: Mapped[str] = mapped_column(String(20), default="none", server_default="none", index=True)


class Entry(Base):
    """Goods in (دخول). Matches the migrated `entry` table (revisions 0001 + 0002)."""
    __tablename__ = "entry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    seller_id: Mapped[int] = mapped_column(Integer, ForeignKey("seller.id", ondelete="RESTRICT"))
    potato_type_id: Mapped[int] = mapped_column(Integer, ForeignKey("potato_type.id", ondelete="RESTRICT"))
    weight: Mapped[float] = mapped_column(Float)
    sacks_count: Mapped[int] = mapped_column(Integer)
    truck_number: Mapped[str | None] = mapped_column(String(20))
    chamber_number: Mapped[int] = mapped_column(Integer)
    date: Mapped[date_type] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)
    uuid: Mapped[str] = mapped_column(String(36), unique=True, default=lambda: str(uuid_lib.uuid4()))
    created_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    source: Mapped[str] = mapped_column(String(10), default="server", server_default="server")
