"""Read the audit log (Admin only)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.auth.deps import DbSession
from app.models import AuditLog, User
from app.permissions import require

router = APIRouter(prefix="/audit-log", tags=["audit-log"], dependencies=[Depends(require("view", "audit_log"))])


class AuditLineOut(BaseModel):
    id: int
    at: datetime
    user_id: int | None
    username: str | None
    action: str
    record_type: str
    record_id: int | None
    old_values: Any
    new_values: Any


class AuditPage(BaseModel):
    items: list[AuditLineOut]
    total: int
    page: int
    page_size: int


@router.get("")
def list_audit_log(db: DbSession, user_id: int | None = None, record_type: str | None = None,
                   date_from: date | None = None, date_to: date | None = None,
                   page: Annotated[int, Query(ge=1)] = 1,
                   page_size: Annotated[int, Query(ge=1, le=200)] = 50) -> AuditPage:
    """Newest first. date_to covers the whole day."""
    where = []
    if user_id is not None:
        where.append(AuditLog.user_id == user_id)
    if record_type:
        where.append(AuditLog.record_type == record_type)
    if date_from:
        where.append(AuditLog.at >= datetime.combine(date_from, time.min))
    if date_to:
        where.append(AuditLog.at < datetime.combine(date_to + timedelta(days=1), time.min))
    total = db.scalar(select(func.count()).select_from(AuditLog).where(*where)) or 0
    query = (select(AuditLog, User.username).join(User, User.id == AuditLog.user_id, isouter=True)
             .where(*where).order_by(AuditLog.id.desc()).limit(page_size).offset((page - 1) * page_size))
    items = [AuditLineOut(id=a.id, at=a.at, user_id=a.user_id, username=name, action=a.action,
                          record_type=a.record_type, record_id=a.record_id,
                          old_values=a.old_values, new_values=a.new_values)
             for a, name in db.execute(query)]
    return AuditPage(items=items, total=total, page=page, page_size=page_size)
