"""Password hashing: Argon2 only. Nothing from legacy is accepted (no Werkzeug or scrypt hashes)."""
from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
ARGON2_PREFIX = "$argon2"  # every hash this app writes starts with it; nothing else can sign in

_hasher = PasswordHasher()
_dummy_hash: str | None = None


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(stored: str, password: str) -> bool:
    """True only for the right password against an Argon2 hash. A stored hash in any other
    format (Werkzeug, scrypt, garbage) never matches."""
    if not stored.startswith(ARGON2_PREFIX):
        return False
    try:
        _hasher.verify(stored, password)
    except (VerificationError, InvalidHashError):
        return False
    return True


def burn_time() -> None:
    """Spend about one verification's time, so an unknown username is not faster than a wrong password."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = hash_password("not-a-real-password")
    verify_password(_dummy_hash, "wrong")
