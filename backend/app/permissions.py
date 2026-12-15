"""The one place role rules live (ADR 0001: three fixed roles).

    can(user, action, resource, record=None) -> bool     the policy
    ensure(user, action, resource, record=None)          the policy, raising 403
    require(action, resource) -> dependency              what a router declares; yields the User
    RoleSchemas(full=..., clerk=...).dump(user, obj)      per-role output (clerk models have no money/stock)

A router never looks at user.role. It declares what it needs:

    @router.post("", dependencies=[Depends(require("add", "seller"))])      # or
    def edit(user: Annotated[User, Depends(require("edit", "seller"))]): ...

Per-record rules (a clerk acting only on their own Entries/Exits): grant the action with a predicate
`(user, record) -> bool` instead of True, e.g. `"edit": own_record`, then call
`ensure(user, "edit", "entry", record)` once the record is loaded. Per-seller / per-chamber limits
are one more predicate inside the same table; routers do not change.

Actions: view, add, edit, delete. Resources are lower-case record types."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, Literal

from fastapi import Depends
from pydantic import BaseModel

from app.auth.deps import active_user
from app.auth.passwords import ARGON2_PREFIX
from app.errors import FORBIDDEN, AppError
from app.models import User

Role = Literal["admin", "accountant", "clerk"]
ADMIN: Role = "admin"
ACCOUNTANT: Role = "accountant"
CLERK: Role = "clerk"

Predicate = Callable[[User, Any], bool]
Grant = bool | Predicate


def own_record(user: User, record: Any) -> bool:
    """For per-record rules: the record was created by this user (Entries and Exits carry created_by)."""
    return record is not None and getattr(record, "created_by", None) == user.id


def own_unpriced(user: User, record: Any) -> bool:
    """A clerk may delete their own Exit only before its first price (ADR 0002)."""
    return own_record(user, record) and getattr(record, "price_per_unit", None) is None


_ALL: dict[str, Grant] = {"view": True, "add": True, "edit": True, "delete": True}
_CLERK_REFERENCE: dict[str, Grant] = {"view": True, "add": True}

# resource -> role -> action -> True | predicate(user, record). Anything not listed is refused.
# Exit extras: "price" sets the price per kg; "override_stock" sells past the stock (and is logged);
# "review" sees the review queue and prices / confirms queued exits.
# Stock "view" also gates stock figures in error bodies.
RULES: dict[str, dict[str, dict[str, Grant]]] = {
    "seller": {ADMIN: _ALL, ACCOUNTANT: _ALL, CLERK: _CLERK_REFERENCE},
    "buyer": {ADMIN: _ALL, ACCOUNTANT: _ALL, CLERK: _CLERK_REFERENCE},
    "potato_type": {ADMIN: _ALL, ACCOUNTANT: _ALL, CLERK: _CLERK_REFERENCE},
    "entry": {ADMIN: {**_ALL, "override_stock": True}, ACCOUNTANT: {"view": True, "add": True, "edit": True},
              CLERK: {"view": True, "add": True, "edit": own_record, "delete": own_record}},
    "exit": {ADMIN: {**_ALL, "price": True, "override_stock": True, "review": True},
             ACCOUNTANT: {"view": True, "add": True, "edit": True, "price": True, "review": True},
             CLERK: {"view": True, "add": True, "edit": own_record, "delete": own_unpriced}},
    "stock": {ADMIN: {"view": True}, ACCOUNTANT: {"view": True}},
    "audit_log": {ADMIN: {"view": True}},
    "user": {ADMIN: _ALL},
}


def is_admin(user: User) -> bool:
    """For rules about a user as data (protecting the last Admin), not for authorization."""
    return user.role == ADMIN


def is_usable_admin(user: User) -> bool:
    """An Admin who can actually sign in: not deactivated, with an Argon2 hash (legacy, empty or placeholder
    hashes never match). The last-Admin guards protect these and count only these. A temporary login-limit
    lockout does not matter here."""
    return is_admin(user) and not user.deactivated and (user.password_hash or "").startswith(ARGON2_PREFIX)


# The same rule as SQL where-clauses, for counting: select(...).where(*USABLE_ADMINS)
USABLE_ADMINS = (User.role == ADMIN, User.deactivated.is_(False), User.password_hash.like(ARGON2_PREFIX + "%"))


def can(user: User, action: str, resource: str, record: Any = None) -> bool:
    grant = RULES.get(resource, {}).get(user.role, {}).get(action, False)
    if callable(grant):
        return bool(grant(user, record))
    return bool(grant)


def ensure(user: User, action: str, resource: str, record: Any = None) -> None:
    if not can(user, action, resource, record):
        raise AppError(403, *FORBIDDEN)


def require(action: str, resource: str) -> Callable[..., User]:
    """A FastAPI dependency: the signed-in user, refused with 403 unless the policy allows the
    action on the resource. For per-record rules, take the user from this dependency and call
    ensure(user, action, resource, record) after loading the record."""
    def dependency(user: Annotated[User, Depends(active_user)]) -> User:
        # Per-record actions cannot be decided before the record is loaded: let them through here
        # when the role has any grant for the action, and ensure() decides once the record is known.
        grant = RULES.get(resource, {}).get(user.role, {}).get(action, False)
        if not grant:
            raise AppError(403, *FORBIDDEN)
        return user

    dependency.permission = (action, resource)  # type: ignore[attr-defined]  # read by the "every router declares one" test
    return dependency


@dataclass(frozen=True)
class RoleSchemas:
    """Output models per role. `clerk` must be a model with no money or stock fields at all
    (not nullable ones). `accountant` defaults to `full`."""
    full: type[BaseModel]
    clerk: type[BaseModel]
    accountant: type[BaseModel] | None = None

    def for_user(self, user: User) -> type[BaseModel]:
        if user.role == CLERK:
            return self.clerk
        if user.role == ACCOUNTANT and self.accountant is not None:
            return self.accountant
        return self.full

    def dump(self, user: User, obj: Any) -> dict[str, Any]:
        return self.for_user(user).model_validate(obj, from_attributes=True).model_dump()
