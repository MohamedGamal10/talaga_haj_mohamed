"""The shared audit recorder. Every add / edit / delete / sensitive action calls record().

record() only adds a row to the caller's session: the caller's commit saves it together with the
change, and a rollback (or an error before commit) discards both."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog, User


def record(db: Session, user: User | int | None, action: str, record_type: str,
           record_id: int | None = None, *, old: Any = None, new: Any = None) -> AuditLog:
    """`user` may be a User, an id, or None (e.g. a failed login for an unknown name).
    `old` / `new` are JSON-serialisable (dict, list, ...) and are stored and returned as they are."""
    line = AuditLog(user_id=user.id if isinstance(user, User) else user, action=action,
                    record_type=record_type, record_id=record_id, old_values=old, new_values=new)
    db.add(line)
    return line
