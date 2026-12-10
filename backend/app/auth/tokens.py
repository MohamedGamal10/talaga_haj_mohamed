"""Signed tokens for the session and CSRF cookies: base64url(json) + "." + HMAC-SHA256.

Nothing is stored on the server, so sessions survive a restart as long as the secret key is the same.
Each purpose derives its own key from the secret, so one kind of token can never stand in for another."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from typing import Any


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _mac(secret: str, purpose: str, body: str) -> str:
    key = hashlib.sha256(f"{purpose}:{secret}".encode()).digest()
    return _b64(hmac.new(key, body.encode(), hashlib.sha256).digest())


def sign(secret: str, purpose: str, payload: dict[str, Any]) -> str:
    body = _b64(json.dumps(payload, separators=(",", ":")).encode())
    return f"{body}.{_mac(secret, purpose, body)}"


def unsign(secret: str, purpose: str, token: str | None) -> dict[str, Any] | None:
    if not token or not token.isascii() or token.count(".") != 1:  # anything malformed is just "no token"
        return None
    body, mac = token.split(".")
    if not hmac.compare_digest(mac.encode(), _mac(secret, purpose, body).encode()):
        return None
    try:
        payload = json.loads(_unb64(body))
    except ValueError:
        return None
    return payload if isinstance(payload, dict) else None


def new_csrf_token(secret: str) -> str:
    return sign(secret, "csrf", {"n": secrets.token_urlsafe(24)})


def csrf_token_is_ours(secret: str, token: str | None) -> bool:
    return unsign(secret, "csrf", token) is not None
