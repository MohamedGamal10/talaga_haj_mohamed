"""FastAPI application factory."""
from __future__ import annotations

import time
from collections.abc import Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.auth.csrf import install_csrf
from app.auth.ratelimit import LoginRateLimiter
from app.config import Settings
from app.db import make_engine, make_read_sessionmaker, make_sessionmaker
from app.errors import install_handlers
from app.frontend import install_frontend
from app.reports import load_reports
from app.routers import audit_log, auth, entries, exits, health, reference_data, users


def create_app(settings: Settings | None = None, clock: Callable[[], float] = time.time) -> FastAPI:
    """`clock` (seconds since the epoch) is for session expiry and the login rate limit; tests pass a fake."""
    settings = settings or Settings()
    if not settings.secret_key:
        raise RuntimeError("TALAGA_SECRET_KEY must be set (a long random string kept out of git).")
    engine = make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        engine.dispose()

    app = FastAPI(title="Alomda cold store API", debug=settings.debug, lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    app.state.read_sessionmaker = make_read_sessionmaker(engine)
    app.state.clock = clock
    app.state.rate_limiter = LoginRateLimiter(
        clock, settings.login_max_attempts, settings.login_window_seconds, settings.login_max_buckets,
        settings.login_account_max_attempts, settings.login_ip_max_attempts, settings.login_lockout_seconds)
    install_handlers(app)
    install_csrf(app)
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(audit_log.router, prefix="/api")
    for router in (reference_data.sellers, reference_data.buyers, reference_data.potato_types):
        app.include_router(router, prefix="/api")
    app.include_router(users.router, prefix="/api")
    app.include_router(entries.router, prefix="/api")
    app.include_router(exits.router, prefix="/api")
    app.include_router(exits.stock_router, prefix="/api")
    app.include_router(exits.queue_router, prefix="/api")
    app.include_router(load_reports(), prefix="/api")
    install_frontend(app, settings.frontend_dist)  # last: its catch-all must not shadow any route
    return app
