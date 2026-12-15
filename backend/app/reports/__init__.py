"""Reports (phase 2, spec #27). Layout:

    router.py   the one router (permission: view "report")
    common.py   shared filter model, SQL where-clauses, figure helpers, rounding
    <name>.py   one file per report (overall, seller, buyer, date, chamber, potato_type, chambers)

`load_reports()` imports every report file in this folder, so adding a report means adding one file:
no shared file lists the reports."""
from __future__ import annotations

import importlib
import pkgutil

from app.reports.router import router

_SHARED = {"router", "common"}


def load_reports():
    """Import every report module so that each registers its routes on `router`. Safe to call twice."""
    for info in pkgutil.iter_modules(__path__):
        if info.name not in _SHARED:
            importlib.import_module(f"{__name__}.{info.name}")
    return router
