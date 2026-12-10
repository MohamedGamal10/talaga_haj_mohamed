"""Password hashing: Argon2 for new hashes, and verification of the legacy Werkzeug hashes.

Legacy hashes look like `scrypt:32768:8:1$<salt>$<hex>` or `pbkdf2:sha256:600000$<salt>$<hex>`.
They are checked with hashlib directly (what Werkzeug itself does), so the Flask stack is not a
dependency. A successful check of a legacy or outdated hash returns a new Argon2 hash to store."""
from __future__ import annotations

import hashlib
import hmac

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128

_hasher = PasswordHasher()
_dummy_hash: str | None = None


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def _verify_legacy(stored: str, password: str) -> bool:
    try:
        method, salt, expected = stored.split("$", 2)
        kind, *params = method.split(":")
        if kind == "scrypt":
            n, r, p = (int(x) for x in params) if params else (32768, 8, 1)
            actual = hashlib.scrypt(password.encode(), salt=salt.encode(), n=n, r=r, p=p, maxmem=132 * n * r * p).hex()
        elif kind == "pbkdf2":
            digest = params[0] if params else "sha256"
            iterations = int(params[1]) if len(params) > 1 else 260_000
            actual = hashlib.pbkdf2_hmac(digest, password.encode(), salt.encode(), iterations).hex()
        else:
            return False
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def verify_password(stored: str, password: str) -> tuple[bool, str | None]:
    """(is the password right, a replacement hash to save or None)."""
    if stored.startswith("$argon2"):
        try:
            _hasher.verify(stored, password)
        except (VerificationError, InvalidHashError):
            return False, None
        return True, hash_password(password) if _hasher.check_needs_rehash(stored) else None
    if _verify_legacy(stored, password):
        return True, hash_password(password)
    return False, None


def burn_time() -> None:
    """Spend about one verification's time, so an unknown username is not faster than a wrong password."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = hash_password("not-a-real-password")
    verify_password(_dummy_hash, "wrong")
