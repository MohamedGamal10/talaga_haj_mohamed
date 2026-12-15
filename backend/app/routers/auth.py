"""Sign in, sign out, who am I, change my password, and the CSRF token."""
from __future__ import annotations

import secrets
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func
from pydantic import BaseModel, Field

from app.audit import record
from app.auth.ratelimit import keys_for, normalize_username
from app.auth.cookies import CSRF_COOKIE, SESSION_COOKIE
from app.auth.deps import DbSession, current_user, end_sessions, now_of
from app.auth.passwords import (MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH, burn_time, hash_password,
                                verify_password)
from app.auth.tokens import new_csrf_token, sign, unsign
from app.config import Settings
from app.errors import USER_DEACTIVATED, AppError, too_many_attempts
from app.models import User, UserSession, utcnow

router = APIRouter(prefix="/auth", tags=["auth"])

SESSION_SECONDS = 12 * 3600  # a normal sign-in: until the browser closes, and 12 hours at most
REMEMBER_SECONDS = 30 * 24 * 3600


class UserOut(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    must_change_password: bool


class LoginIn(BaseModel):
    username: str = Field(max_length=80)
    password: str = Field(max_length=MAX_PASSWORD_LENGTH * 2)
    remember_me: bool = False
    next: str | None = Field(default=None, max_length=2000)


class LoginOut(BaseModel):
    user: UserOut
    next: str


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=MAX_PASSWORD_LENGTH * 2)
    new_password: str = Field(max_length=MAX_PASSWORD_LENGTH * 2)


def safe_next(value: str | None) -> str:
    """Only a path inside this app: one leading slash, no `//`, no backslash, no control characters."""
    if (not value or not value.startswith("/") or value.startswith("//") or "\\" in value
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        return "/"
    return value


def _user_out(user: User) -> UserOut:
    return UserOut(id=user.id, username=user.username, full_name=user.full_name, role=user.role,
                   must_change_password=user.must_change_password)


def _rate_keys(request: Request, scope: str, username: str):
    return keys_for(scope, username, request.client.host if request.client else "")


def _cookie_args(settings: Settings) -> dict:
    return {"httponly": True, "samesite": "lax", "secure": settings.cookie_secure, "path": "/"}


def _start_session(request: Request, response: Response, db: DbSession, user: User, remember: bool) -> None:
    """Stores a Session row (added to the caller's transaction) and sets the cookie that carries its id.
    Also cleans up: this user's ended and expired Sessions, and everyone's expired for more than a day."""
    settings: Settings = request.app.state.settings
    now = now_of(request)
    lifetime = REMEMBER_SECONDS if remember else SESSION_SECONDS
    db.query(UserSession).filter(UserSession.user_id == user.id,
                                 (UserSession.ended_at.is_not(None)) | (UserSession.expires_at <= now)
                                 ).delete(synchronize_session=False)
    db.query(UserSession).filter(UserSession.expires_at <= now - timedelta(days=1)).delete(synchronize_session=False)
    sid = secrets.token_urlsafe(32)
    db.add(UserSession(id=sid, user_id=user.id, created_at=now, last_seen_at=now,
                       expires_at=now + timedelta(seconds=lifetime)))
    token = sign(settings.secret_key, "session", {"sid": sid})
    # remember me: a persistent cookie; otherwise a browser-session cookie (no max-age)
    response.set_cookie(SESSION_COOKIE, token, max_age=lifetime if remember else None, **_cookie_args(settings))


def _set_csrf_cookie(request: Request, response: Response) -> str:
    settings: Settings = request.app.state.settings
    token = new_csrf_token(settings.secret_key)
    args = {**_cookie_args(settings), "httponly": False}  # the SPA must read it to echo it in a header
    response.set_cookie(CSRF_COOKIE, token, **args)
    return token


@router.get("/csrf")
def csrf(request: Request, response: Response) -> dict[str, str]:
    """Hands out a CSRF token (also as the csrf_token cookie). Call before the first non-GET, e.g. login."""
    return {"csrf_token": _set_csrf_cookie(request, response)}


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: DbSession) -> LoginOut:
    state = request.app.state
    username = body.username.strip()
    keys = _rate_keys(request, "login", username)
    wait = state.rate_limiter.attempt(keys)  # counted up front, cleared on success
    if wait:  # refused even when the password is right: guessing must not get a free last try
        raise too_many_attempts(wait)
    user = db.query(User).filter(func.lower(User.username) == normalize_username(username)).one_or_none()
    if user is None:
        burn_time()
        ok = False
    else:
        ok = verify_password(user.password_hash, body.password)
    if not ok or user is None:
        record(db, None, "login_failed", "user", None, new={"username": username})  # no owner: it must not pin the account
        db.commit()  # the failure is logged even though the request ends in an error
        raise AppError(401, "invalid_credentials", "اسم المستخدم أو كلمة المرور غير صحيحة")
    if user.deactivated:  # only someone who knows the password learns this
        record(db, None, "login_failed", "user", None, new={"username": username, "reason": "deactivated"})
        db.commit()
        raise AppError(403, *USER_DEACTIVATED)
    state.rate_limiter.succeed(keys[0], keys[1:])
    user.last_login = utcnow()
    record(db, user, "login", "user", user.id, new={"username": user.username})
    _start_session(request, response, db, user, body.remember_me)
    db.commit()
    _set_csrf_cookie(request, response)  # a fresh token for the new session
    return LoginOut(user=_user_out(user), next=safe_next(body.next))


@router.post("/logout")
def logout(request: Request, response: Response, db: DbSession) -> dict[str, bool]:
    """Ends only this device's Session. Works without a valid one too (it just clears the cookie)."""
    settings: Settings = request.app.state.settings
    payload = unsign(settings.secret_key, "session", request.cookies.get(SESSION_COOKIE))
    sid = payload.get("sid") if payload else None
    session = db.get(UserSession, sid) if isinstance(sid, str) else None
    if session is not None and session.ended_at is None:
        session.ended_at = now_of(request)
        record(db, session.user_id, "logout", "user", session.user_id)
        db.commit()
    response.delete_cookie(SESSION_COOKIE, **_cookie_args(settings))
    return {"ok": True}


@router.get("/me")
def me(user: Annotated[User, Depends(current_user)]) -> UserOut:
    return _user_out(user)


@router.post("/change-password")
def change_password(body: ChangePasswordIn, request: Request, response: Response, db: DbSession,
                    user: Annotated[User, Depends(current_user)]) -> UserOut:
    state = request.app.state
    keys = _rate_keys(request, "change-password", user.username)
    wait = state.rate_limiter.attempt(keys)
    if wait:
        raise too_many_attempts(wait)
    if not verify_password(user.password_hash, body.current_password):
        record(db, user, "change_password_failed", "user", user.id)
        db.commit()  # logged even though the request ends in an error
        raise AppError(422, "invalid_current_password", "كلمة المرور الحالية غير صحيحة")
    state.rate_limiter.succeed(keys[0], keys[1:])
    new = body.new_password
    if len(new) < MIN_PASSWORD_LENGTH:
        raise AppError(422, "password_too_short",
                       f"كلمة المرور الجديدة قصيرة جداً (الحد الأدنى {MIN_PASSWORD_LENGTH} أحرف)")
    if len(new) > MAX_PASSWORD_LENGTH:
        raise AppError(422, "password_too_long",
                       f"كلمة المرور الجديدة طويلة جداً (الحد الأقصى {MAX_PASSWORD_LENGTH} حرفاً)")
    if new == body.current_password:
        raise AppError(422, "password_unchanged", "يجب أن تختلف كلمة المرور الجديدة عن الحالية")
    user.password_hash = hash_password(new)
    user.must_change_password = False
    end_sessions(db, user.id, now_of(request), except_id=request.state.session.id)  # this device stays signed in
    record(db, user, "change_password", "user", user.id)
    db.commit()
    return _user_out(user)
