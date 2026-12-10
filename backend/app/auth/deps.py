"""The shared "who is calling" dependencies. The role policy (can()) builds on these later.

- current_user: any signed-in user (401 otherwise). Use it only for me / change-password / logout.
- active_user: current_user, and refuses (403 must_change_password) while the password is still the
  one the admin handed out. Every other protected endpoint depends on this one."""
from __future__ import annotations

import hashlib
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.auth.cookies import SESSION_COOKIE
from app.auth.tokens import unsign
from app.config import Settings
from app.errors import MUST_CHANGE_PASSWORD, NOT_AUTHENTICATED, AppError
from app.models import User

def password_version(password_hash: str) -> str:
    """Changes whenever the password does, so a password change signs every other session out."""
    return hashlib.sha256(password_hash.encode()).hexdigest()[:16]


def get_db(request: Request) -> Iterator[Session]:
    session = request.app.state.sessionmaker()
    try:
        yield session
    finally:
        session.close()


DbSession = Annotated[Session, Depends(get_db)]


def current_user(request: Request, db: DbSession) -> User:
    settings: Settings = request.app.state.settings
    payload = unsign(settings.secret_key, "session", request.cookies.get(SESSION_COOKIE))
    if payload is None or not isinstance(payload.get("exp"), (int, float)) or payload["exp"] <= request.app.state.clock():
        raise AppError(401, *NOT_AUTHENTICATED)
    user = db.get(User, payload.get("uid")) if isinstance(payload.get("uid"), int) else None
    if user is None or payload.get("pv") != password_version(user.password_hash):
        raise AppError(401, *NOT_AUTHENTICATED)
    request.state.session = payload
    return user


def active_user(user: Annotated[User, Depends(current_user)]) -> User:
    if user.must_change_password:
        raise AppError(403, *MUST_CHANGE_PASSWORD)
    return user


def admin_only(user: Annotated[User, Depends(active_user)]) -> User:
    """Admin-only endpoints (the audit log) depend on this. The rule itself lives in app.permissions
    (new code should use permissions.require(action, resource) directly)."""
    from app.permissions import ensure  # late: permissions builds on this module

    ensure(user, "view", "audit_log")
    return user


def protected_router(**kwargs) -> APIRouter:
    """The router every endpoint outside /api/auth and /api/health should use: signed in (and not
    stuck on a forced password change) by default. A test fails if a route is neither."""
    return APIRouter(dependencies=[Depends(active_user)], **kwargs)
