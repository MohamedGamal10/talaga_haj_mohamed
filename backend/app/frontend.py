"""Serve the pre-built frontend (frontend/dist) from the same process.

`/api/*` stays the API (an unknown API path is a JSON 404, never the app). Any other path that is not a built
file returns index.html so a reload on a client route works. Same in server and offline mode."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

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
    if dist is None or not (dist / "index.html").is_file():
        return
    root = dist.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> Response:
        if path == "api" or path.startswith("api/"):
            raise StarletteHTTPException(404)
        candidate = (root / path).resolve()
        if path and candidate.is_relative_to(root) and candidate.is_file():
            return _file(candidate, IMMUTABLE if path.startswith("assets/") else "no-cache")
        if path.startswith("assets/") or Path(path).suffix:
            raise StarletteHTTPException(404)  # a missing built file is not a client route
        return _file(root / "index.html", "no-cache")
