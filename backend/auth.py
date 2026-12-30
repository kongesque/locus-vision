"""Password hashes (Argon2id) and session tokens."""

import hashlib
import secrets
import threading

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# OWASP minimum, so sign-in stays fast on a Raspberry Pi
_hasher = PasswordHasher(time_cost=2, memory_cost=19_456, parallelism=1)
_two_at_once = threading.Semaphore(2)  # each needs 19 MB


def hash_password(password: str) -> str:
    with _two_at_once:
        return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        with _two_at_once:
            return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """The database only has hashes. The tokens are long and random, so a fast hash is enough."""
    return hashlib.sha256(token.encode()).hexdigest()
