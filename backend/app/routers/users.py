"""Users management, Admin only: list, add, edit, reset password, delete.

Password hashes are never returned and never written to the audit log."""
from datetime import datetime
from typing import Annotated as A

from fastapi import Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError

from app.audit import record
from app.auth.deps import DbSession, end_sessions, now_of, protected_router
from app.auth.passwords import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH, hash_password
from app.auth.ratelimit import normalize_username
from app.common import Page, get_or_404, used_by
from app.errors import (DEACTIVATE_LAST_ADMIN, DEACTIVATE_SELF, IN_USE_USER, LAST_ADMIN, NAME_REQUIRED,
                        PASSWORD_TOO_LONG, PASSWORD_TOO_SHORT, USERNAME_REQUIRED, USERNAME_TAKEN, AppError)
from app.models import AuditLog, Entry, Exit, User
from app.permissions import ADMIN, USABLE_ADMINS, Role, is_usable_admin, require


def _password(value: str) -> str:
    if len(value) < MIN_PASSWORD_LENGTH:
        raise ValueError(PASSWORD_TOO_SHORT.format(n=MIN_PASSWORD_LENGTH))
    if len(value) > MAX_PASSWORD_LENGTH:
        raise ValueError(PASSWORD_TOO_LONG.format(n=MAX_PASSWORD_LENGTH))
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
    deactivated: bool = False
    created_at: datetime | None = None
    last_login: datetime | None = None


router = protected_router(prefix="/users", tags=["users"])


def _snapshot(user: User) -> dict:
    """What the audit log keeps about a user: never the password hash."""
    return {"full_name": user.full_name, "username": user.username, "role": user.role,
            "must_change_password": user.must_change_password, "deactivated": user.deactivated}


def _username_taken(db, username: str, except_id: int | None = None) -> bool:
    same = func.lower(User.username) == normalize_username(username)  # letter case does not make a new name
    query = select(exists().where(same))
    if except_id is not None:
        query = select(exists().where(same, User.id != except_id))
    return bool(db.scalar(query))


def _other_admins(db, user_id: int) -> int:
    """Other Admins who can sign in (see is_usable_admin). Counted in the request's write transaction
    (BEGIN IMMEDIATE), so the check and the change it guards cannot interleave with another write."""
    return db.scalar(select(func.count()).select_from(User)
                     .where(*USABLE_ADMINS, User.id != user_id)) or 0


_created_records = used_by("created_by", (Entry, Exit))
_audit_lines = used_by("user_id", (AuditLog,))


def _has_activity(db, user_id: int) -> bool:
    """Entries, exits or audit lines point at the user (RESTRICT): such a user is kept for the history."""
    return _created_records(db, user_id) or _audit_lines(db, user_id)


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
    row = get_or_404(db, User, user_id)
    if _username_taken(db, data.username, except_id=row.id):
        raise AppError(409, *USERNAME_TAKEN)
    if is_usable_admin(row) and data.role != ADMIN and _other_admins(db, row.id) == 0:
        raise AppError(409, *LAST_ADMIN)
    old = _snapshot(row)
    row.full_name, row.username, row.role = data.full_name, data.username, data.role
    record(db, admin, "update", "user", row.id, old=old, new=_snapshot(row))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(409, *USERNAME_TAKEN) from None
    return UserOut.model_validate(row)


@router.post("/{user_id}/reset-password", status_code=204)
def reset_password(user_id: int, data: ResetPassword, request: Request, db: DbSession,
                   admin: A[User, Depends(require("edit", "user"))]) -> Response:
    row = get_or_404(db, User, user_id)
    old = _snapshot(row)
    row.password_hash = hash_password(data.new_password)
    row.must_change_password = True
    end_sessions(db, row.id, now_of(request))  # whoever had the account is signed out everywhere
    record(db, admin, "reset_password", "user", row.id, old=old, new=_snapshot(row))
    db.commit()
    return Response(status_code=204)


@router.post("/{user_id}/deactivate")
def deactivate_user(user_id: int, request: Request, db: DbSession,
                    admin: A[User, Depends(require("edit", "user"))]) -> UserOut:
    """Cuts the user off: no sign-in, all Sessions ended. Their records and history stay."""
    row = get_or_404(db, User, user_id)
    if row.deactivated:
        return UserOut.model_validate(row)  # already done: nothing to change or log
    if row.id == admin.id:
        raise AppError(409, *DEACTIVATE_SELF)
    if is_usable_admin(row) and _other_admins(db, row.id) == 0:  # backstop: the caller is a usable Admin, so
        raise AppError(409, *DEACTIVATE_LAST_ADMIN)              # via the API only the self check above fires
    old = _snapshot(row)
    row.deactivated = True
    end_sessions(db, row.id, now_of(request))
    record(db, admin, "deactivate", "user", row.id, old=old, new=_snapshot(row))
    db.commit()
    return UserOut.model_validate(row)


@router.post("/{user_id}/reactivate")
def reactivate_user(user_id: int, db: DbSession, admin: A[User, Depends(require("edit", "user"))]) -> UserOut:
    row = get_or_404(db, User, user_id)
    if not row.deactivated:
        return UserOut.model_validate(row)
    old = _snapshot(row)
    row.deactivated = False
    record(db, admin, "reactivate", "user", row.id, old=old, new=_snapshot(row))
    db.commit()
    return UserOut.model_validate(row)


@router.delete("/{user_id}", status_code=204)
def delete_user(user_id: int, db: DbSession, admin: A[User, Depends(require("delete", "user"))]) -> Response:
    row = get_or_404(db, User, user_id)
    if is_usable_admin(row) and _other_admins(db, row.id) == 0:
        raise AppError(409, *LAST_ADMIN)
    if _has_activity(db, row.id):
        raise AppError(409, *IN_USE_USER)
    record(db, admin, "delete", "user", row.id, old=_snapshot(row))
    db.delete(row)
    db.commit()
    return Response(status_code=204)
