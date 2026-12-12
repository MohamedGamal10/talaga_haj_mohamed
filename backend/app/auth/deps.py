"""The shared "who is calling" dependencies. The role policy (can()) builds on these later.

- current_user: any signed-in user (401 otherwise). Use it only for me / change-password / logout.
- active_user: current_user, and refuses (403 must_change_password) while the password is still the
  one the admin handed out. Every other protected endpoint depends on this one."""
from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.auth.cookies import SESSION_COOKIE
from app.auth.tokens import unsign
from app.config import Settings
from app.errors import MUST_CHANGE_PASSWORD, NOT_AUTHENTICATED, AppError
from app.models import User, UserSession

LAST_SEEN_EVERY = timedelta(minutes=5)


def now_of(request: Request) -> datetime:
    """The app clock (injected in tests) as the naive UTC datetime the tables store."""
    return datetime.fromtimestamp(request.app.state.clock(), UTC).replace(tzinfo=None)


def get_db(request: Request) -> Iterator[Session]:
    # GET/HEAD never write, so they skip the write lock (ADR 0004); everything else holds it from the first statement
    read_only = request.method in ("GET", "HEAD", "OPTIONS")
    session = (request.app.state.read_sessionmaker if read_only else request.app.state.sessionmaker)()
    try:
        yield session
    finally:
        session.close()


DbSession = Annotated[Session, Depends(get_db)]


def current_user(request: Request, db: DbSession) -> User:
    """The signed-in user. The cookie carries only a signed Session id (ADR 0003); a Session that is
    missing, ended or expired, or whose user is gone or deactivated, is refused."""
    settings: Settings = request.app.state.settings
    payload = unsign(settings.secret_key, "session", request.cookies.get(SESSION_COOKIE))
    sid = payload.get("sid") if payload else None
    session = db.get(UserSession, sid) if isinstance(sid, str) else None
    now = now_of(request)
    if session is None or session.ended_at is not None or session.expires_at <= now:
        raise AppError(401, *NOT_AUTHENTICATED)
    user = db.get(User, session.user_id)
    if user is None or user.deactivated:
        raise AppError(401, *NOT_AUTHENTICATED)
    if now - session.last_seen_at >= LAST_SEEN_EVERY:
        _touch(request, db, session, now)
    request.state.session = session
    return user


def _touch(request: Request, db: Session, session: UserSession, now: datetime) -> None:
    """last_seen, at most every 5 minutes. A GET's session is read-only, so it uses a short write session."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        with request.app.state.sessionmaker() as writer:
            writer.query(UserSession).filter(UserSession.id == session.id).update({"last_seen_at": now})
            writer.commit()
    else:
        db.query(UserSession).filter(UserSession.id == session.id).update({"last_seen_at": now})
    session.last_seen_at = now


def active_user(user: Annotated[User, Depends(current_user)]) -> User:
    if user.must_change_password:
        raise AppError(403, *MUST_CHANGE_PASSWORD)
    return user


def end_sessions(db: Session, user_id: int, now: datetime, *, except_id: str | None = None) -> None:
    """Ends every live Session of the user (except one). Shared with the Admin's password reset."""
    query = db.query(UserSession).filter(UserSession.user_id == user_id, UserSession.ended_at.is_(None))
    if except_id is not None:
        query = query.filter(UserSession.id != except_id)
    query.update({"ended_at": now}, synchronize_session=False)


def protected_router(*, dependencies: list[Any] | None = None, **kwargs: Any) -> APIRouter:
    """The router every endpoint outside /api/auth and /api/health should use: signed in (and not
    stuck on a forced password change) by default. A test fails if a route is neither."""
    return APIRouter(dependencies=[Depends(active_user), *(dependencies or [])], **kwargs)
