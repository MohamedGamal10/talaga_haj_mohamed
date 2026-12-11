"""The policy: one can() for every role rule, and per-role output schemas."""
from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.errors import AppError
from app.models import User
from app.permissions import RoleSchemas, can, ensure


def user(role: str, uid: int = 1) -> User:
    return User(id=uid, role=role, username=role, full_name=role, password_hash="x")


@pytest.mark.parametrize("resource", ["seller", "buyer", "potato_type"])
@pytest.mark.parametrize("role,allowed", [
    ("admin", {"view", "add", "edit", "delete"}),
    ("accountant", {"view", "add", "edit", "delete"}),
    ("clerk", {"view", "add"}),
])
def test_reference_data_matrix(resource, role, allowed):
    for action in ("view", "add", "edit", "delete"):
        assert can(user(role), action, resource) is (action in allowed), (role, action)


def test_audit_log_is_admin_only():
    assert can(user("admin"), "view", "audit_log")
    assert not can(user("accountant"), "view", "audit_log")
    assert not can(user("clerk"), "view", "audit_log")


def test_unknown_role_or_resource_is_refused():
    assert not can(user("viewer"), "view", "seller")
    assert not can(user("admin"), "view", "nonsense")


def test_ensure_raises_403():
    with pytest.raises(AppError) as err:
        ensure(user("clerk"), "delete", "seller")
    assert err.value.status == 403


class Full(BaseModel):
    weight: float
    price: float


class ClerkView(BaseModel):
    weight: float


class Row:
    weight, price = 5.0, 9.0


def test_role_schemas_give_the_clerk_a_model_without_money():
    schemas = RoleSchemas(full=Full, clerk=ClerkView)
    assert schemas.dump(user("admin"), Row()) == {"weight": 5.0, "price": 9.0}
    assert schemas.dump(user("accountant"), Row()) == {"weight": 5.0, "price": 9.0}
    assert schemas.dump(user("clerk"), Row()) == {"weight": 5.0}


def test_every_router_outside_auth_and_health_declares_a_permission(client_for):
    from fastapi.routing import APIRoute

    def permission_in(dependant):
        return any(getattr(d.call, "permission", None) or permission_in(d) for d in dependant.dependencies)

    app = client_for("empty").app
    checked, missing = 0, []
    for included in (r for r in app.routes if type(r).__name__ == "_IncludedRouter"):
        router = included.original_router
        router_level = any(getattr(d.dependency, "permission", None) for d in router.dependencies)
        for route in (r for r in router.routes if isinstance(r, APIRoute)):
            if route.path.startswith(("/auth", "/health")):
                continue
            checked += 1
            if not (router_level or permission_in(route.dependant)):
                missing.append(f"{sorted(route.methods)} {route.path}")
    assert checked > 20
    assert missing == []
