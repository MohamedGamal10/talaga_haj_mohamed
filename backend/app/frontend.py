"""Serve the pre-built frontend (frontend/dist) from the same process.

`/api/*` stays the API (an unknown API path is a JSON 404, never the app). Any other path that is not a built
file returns index.html so a reload on a client route works. Same in server and offline mode."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, Response

from app.errors import error_response

# Explicit map: the Windows registry can give .js or .css a wrong type.
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png",
    ".ico": "image/x-icon", ".woff2": "font/woff2", ".woff": "font/woff", ".map": "application/json",
    ".webmanifest": "application/manifest+json", ".txt": "text/plain; charset=utf-8",
}
IMMUTABLE = "public, max-age=31536000, immutable"  # Vite gives everything under assets/ a content hash


def _file(path: Path, cache: str) -> FileResponse:
    return FileResponse(path, media_type=CONTENT_TYPES.get(path.suffix.lower()), headers={"Cache-Control": cache})


def install_frontend(app: FastAPI, dist: Path | None) -> None:
    """A 404 on a GET outside /api falls through to the built files. Done as a 404 handler, not a catch-all route,
    so it can never shadow a route added after this call."""
    if dist is None or not (dist / "index.html").is_file():
        return
    root = dist.resolve()

    def frontend_response(path: str) -> Response | None:
        candidate = (root / path).resolve()
        if path and candidate.is_relative_to(root) and candidate.is_file():
            return _file(candidate, IMMUTABLE if path.startswith("assets/") else "no-cache")
        if path.startswith("assets/") or Path(path).suffix:
            return None  # a missing built file is not a client route
        return _file(root / "index.html", "no-cache")

    @app.exception_handler(404)
    async def not_found(request: Request, _exc: Exception) -> Response:
        path = request.url.path.lstrip("/")
        is_api = path == "api" or path.startswith("api/")
        if request.method == "GET" and not is_api and (found := frontend_response(path)) is not None:
            return found
        return error_response(404, "not_found", "غير موجود")
