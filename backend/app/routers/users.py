"""Users management, Admin only: list, add, edit, reset password, delete.

Password hashes are never returned and never written to the audit log."""
from datetime import datetime
from typing import Annotated as A
from typing import Literal

from fastapi import Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import column, exists, func, select, table
from sqlalchemy.exc import IntegrityError

from app.audit import record
from app.auth.deps import DbSession, protected_router
from app.auth.passwords import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH, hash_password
from app.errors import NAME_REQUIRED, NOT_FOUND, AppError
from app.models import AuditLog, User
from app.permissions import ADMIN, require
from app.routers.reference_data import Page

USERNAME_TAKEN = ("username_taken", "اسم المستخدم مستخدم بالفعل")
LAST_ADMIN = ("last_admin", "لا يمكن حذف أو تخفيض آخر مدير في النظام")
IN_USE_USER = ("in_use", "لا يمكن حذف المستخدم لأنه سجّل حركات دخول أو خروج أو عمليات في النظام")
USERNAME_REQUIRED = "اسم المستخدم مطلوب"
PASSWORD_TOO_SHORT = f"كلمة المرور قصيرة جداً (الحد الأدنى {MIN_PASSWORD_LENGTH} أحرف)"
PASSWORD_TOO_LONG = f"كلمة المرور طويلة جداً (الحد الأقصى {MAX_PASSWORD_LENGTH} حرفاً)"

Role = Literal["admin", "accountant", "clerk"]


def _password(value: str) -> str:
    if len(value) < MIN_PASSWORD_LENGTH:
        raise ValueError(PASSWORD_TOO_SHORT)
    if len(value) > MAX_PASSWORD_LENGTH:
        raise ValueError(PASSWORD_TOO_LONG)
    return value


class UserEdit(BaseModel):
    full_name: str = Field(max_length=100)
    username: str = Field(max_length=80)
    role: Role

    @field_validator("full_name")
    @classmethod
    def _full_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError(NAME_REQUIRED)
        return value

    @field_validator("username")
    @classmethod
    def _username(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError(USERNAME_REQUIRED)
        return value


class UserCreate(UserEdit):
    password: str

    @field_validator("password")
    @classmethod
    def _check_password(cls, value: str) -> str:
        return _password(value)


class ResetPassword(BaseModel):
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _check_password(cls, value: str) -> str:
        return _password(value)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    username: str
    role: str
    must_change_password: bool
    created_at: datetime | None = None
    last_login: datetime | None = None


router = protected_router(prefix="/users", tags=["users"])


def _snapshot(user: User) -> dict:
    """What the audit log keeps about a user: never the password hash."""
    return {"full_name": user.full_name, "username": user.username, "role": user.role,
            "must_change_password": user.must_change_password}


def _load(db, user_id: int) -> User:
    row = db.get(User, user_id)
    if row is None:
        raise AppError(404, *NOT_FOUND)
    return row


def _username_taken(db, username: str, except_id: int | None = None) -> bool:
    query = select(exists().where(User.username == username))
    if except_id is not None:
        query = select(exists().where(User.username == username, User.id != except_id))
    return bool(db.scalar(query))


def _other_admins(db, user_id: int) -> int:
    return db.scalar(select(func.count()).select_from(User).where(User.role == ADMIN, User.id != user_id)) or 0


def _has_records(db, user_id: int) -> bool:
    for name in ("entry", "exit"):
        t = table(name, column("created_by"))
        if db.scalar(select(exists().where(t.c.created_by == user_id))):
            return True
    # audit lines point at the user too (RESTRICT): such a user is kept for the history
    return bool(db.scalar(select(exists().where(AuditLog.user_id == user_id))))


@router.get("")
def list_users(db: DbSession, _user: A[User, Depends(require("view", "user"))],
               page: A[int, Query(ge=1)] = 1, page_size: A[int, Query(ge=1, le=200)] = 50) -> Page[UserOut]:
    total = db.scalar(select(func.count()).select_from(User)) or 0
    rows = db.scalars(select(User).order_by(User.username, User.id)
                      .limit(page_size).offset((page - 1) * page_size)).all()
    return Page(items=[UserOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size)


@router.post("", status_code=201)
def add_user(data: UserCreate, db: DbSession, admin: A[User, Depends(require("add", "user"))]) -> UserOut:
    if _username_taken(db, data.username):
        raise AppError(409, *USERNAME_TAKEN)
    row = User(full_name=data.full_name, username=data.username, role=data.role,
               password_hash=hash_password(data.password), must_change_password=True)
    db.add(row)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise AppError(409, *USERNAME_TAKEN) from None
    record(db, admin, "create", "user", row.id, new=_snapshot(row))
    db.commit()
    return UserOut.model_validate(row)


@router.put("/{user_id}")
def edit_user(user_id: int, data: UserEdit, db: DbSession,
              admin: A[User, Depends(require("edit", "user"))]) -> UserOut:
    row = _load(db, user_id)
    if _username_taken(db, data.username, except_id=row.id):
        raise AppError(409, *USERNAME_TAKEN)
    if row.role == ADMIN and data.role != ADMIN and _other_admins(db, row.id) == 0:
        raise AppError(409, *LAST_ADMIN)
    old = _snapshot(row)
    row.full_name, row.username, row.role = data.full_name, data.username, data.role
    record(db, admin, "update", "user", row.id, old=old, new=_snapshot(row))
    db.commit()
    return UserOut.model_validate(row)


@router.post("/{user_id}/reset-password", status_code=204)
def reset_password(user_id: int, data: ResetPassword, db: DbSession,
                   admin: A[User, Depends(require("edit", "user"))]) -> Response:
    row = _load(db, user_id)
    old = _snapshot(row)
    row.password_hash = hash_password(data.new_password)
    row.must_change_password = True
    record(db, admin, "reset_password", "user", row.id, old=old, new=_snapshot(row))
    db.commit()
    return Response(status_code=204)


@router.delete("/{user_id}", status_code=204)
def delete_user(user_id: int, db: DbSession, admin: A[User, Depends(require("delete", "user"))]) -> Response:
    row = _load(db, user_id)
    if row.role == ADMIN and _other_admins(db, row.id) == 0:
        raise AppError(409, *LAST_ADMIN)
    if _has_records(db, row.id):
        raise AppError(409, *IN_USE_USER)
    record(db, admin, "delete", "user", row.id, old=_snapshot(row))
    db.delete(row)
    db.commit()
    return Response(status_code=204)
