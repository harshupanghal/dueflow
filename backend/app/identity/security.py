"""Password hashing, random tokens, CSRF derivation and input policy (NFR2.1 to NFR2.6)."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import threading

from argon2 import PasswordHasher
from argon2 import exceptions as argon2_exceptions
from argon2.profiles import RFC_9106_LOW_MEMORY

SESSION_COOKIE = "dueflow_session"
SESSION_IDLE_MINUTES = 30
SESSION_ABSOLUTE_HOURS = 12
SESSION_TOUCH_SECONDS = 60
VERIFICATION_HOURS = 24
PASSWORD_MIN, PASSWORD_MAX = 10, 128

_hasher = PasswordHasher.from_parameters(RFC_9106_LOW_MEMORY)
# One check takes 64 MB, so a burst of sign-ins must wait instead of filling the server's memory.
_at_once = threading.BoundedSemaphore(4)
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
# A real hash of a throwaway password, verified when the address is unknown so timing does not leak.
_DUMMY_HASH = _hasher.hash("dueflow-dummy-password-for-timing")


def hash_password(password: str) -> str:
    with _at_once:
        return _hasher.hash(password)


def verify_password(stored_hash: str | None, password: str) -> bool:
    """Constant-work check: an unknown account is verified against a dummy hash and always fails."""
    try:
        with _at_once:
            return _hasher.verify(stored_hash or _DUMMY_HASH, password) and stored_hash is not None
    except (argon2_exceptions.VerifyMismatchError, argon2_exceptions.InvalidHashError):
        return False


def normalise_email(raw: str) -> str:
    return raw.strip().lower()


def is_valid_email(email: str) -> bool:
    return len(email) <= 254 and _EMAIL.fullmatch(email) is not None


def new_token() -> str:
    """A 256-bit URL-safe random token."""
    return secrets.token_urlsafe(32)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def csrf_for(session_secret: str, raw_session: str) -> str:
    """The CSRF token of a session: a keyed hash of the cookie value, so it needs no storage."""
    return hmac.new(session_secret.encode(), raw_session.encode(), hashlib.sha256).hexdigest()


def tokens_equal(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())
