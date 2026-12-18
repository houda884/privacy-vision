from __future__ import annotations

import hashlib
import hmac
import os
import time
from datetime import datetime, timedelta, timezone

import jwt

# Séparation des tâches : l'administrateur gère les comptes mais ne voit pas les clips.
ROLE_PERMS = {
    "operator": {"events:read", "stats:read", "clips:read"},
    "security": {"events:read", "stats:read", "clips:read", "exceptions:create", "exceptions:read"},
    "dpo": {"events:read", "stats:read", "audit:read", "exceptions:read", "exceptions:decide"},
    "admin": {"stats:read", "audit:read", "users:manage"},
}
ITERATIONS = 200_000


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2${ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, it, salt, digest = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(it))
        return hmac.compare_digest(dk.hex(), digest)
    except (ValueError, TypeError):
        return False


def check_password_policy(password: str) -> None:
    if len(password) < 12:
        raise ValueError("mot de passe : 12 caractères minimum")


def create_token(username: str, role: str, secret: str, minutes: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return jwt.encode({"sub": username, "role": role, "exp": exp}, secret, algorithm="HS256")


def decode_token(token: str, secret: str) -> dict:
    return jwt.decode(token, secret, algorithms=["HS256"], options={"require": ["exp", "sub"]})


class LoginThrottle:
    """Verrouillage temporaire après des échecs répétés (anti force brute)."""

    def __init__(self, max_attempts: int = 5, lock_s: int = 300):
        self.max, self.lock_s = max_attempts, lock_s
        self._fails: dict = {}

    def blocked(self, user: str) -> bool:
        n, t = self._fails.get(user, (0, 0.0))
        return n >= self.max and time.time() - t < self.lock_s

    def fail(self, user: str) -> None:
        n, _ = self._fails.get(user, (0, 0.0))
        self._fails[user] = (n + 1, time.time())

    def ok(self, user: str) -> None:
        self._fails.pop(user, None)
