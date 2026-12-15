"""The one reports router. Every report file does `from app.reports.router import router` and adds its
own `@router.get(...)`; nothing else registers it (see `load_reports`). Admin and Accountant only."""
from __future__ import annotations

from fastapi import Depends

from app.auth.deps import protected_router
from app.permissions import require

router = protected_router(prefix="/reports", tags=["reports"], dependencies=[Depends(require("view", "report"))])
