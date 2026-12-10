"""Double-submit CSRF: every non-GET request must send the csrf_token cookie's value back in the
X-CSRF-Token header. A cross-site page can send neither the cookie value nor the custom header
(it cannot read our cookie, and a custom header forces a CORS preflight that we do not allow).
The token is signed so a made-up value is refused, but it is not tied to a session: anyone can
fetch a valid one from GET /api/auth/csrf. Login is covered too (it is a non-GET), which stops
login CSRF."""
from __future__ import annotations

import hmac

from fastapi import FastAPI, Request

from app.auth.cookies import CSRF_COOKIE, CSRF_HEADER
from app.auth.tokens import csrf_token_is_ours
from app.errors import CSRF_FAILED, error_response

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def install_csrf(app: FastAPI) -> None:
    @app.middleware("http")
    async def csrf_guard(request: Request, call_next):
        if request.method not in SAFE_METHODS:
            cookie, header = request.cookies.get(CSRF_COOKIE), request.headers.get(CSRF_HEADER)
            secret = request.app.state.settings.secret_key
            ok = (cookie is not None and header is not None and hmac.compare_digest(cookie.encode(), header.encode())
                  and csrf_token_is_ours(secret, cookie))
            if not ok:
                return error_response(403, *CSRF_FAILED)
        return await call_next(request)
