from __future__ import annotations

import hashlib
import hmac
import secrets

SESSION_COOKIE_NAME = "jarvis_session"
CSRF_HEADER_NAME = "X-CSRF-Token"
_SESSION_TOKEN_BYTES = 32
_CSRF_TOKEN_BYTES = 32


def generate_session_token() -> str:
    """Return a URL-safe random session token (256 bits of entropy)."""
    return secrets.token_urlsafe(_SESSION_TOKEN_BYTES)


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Return a URL-safe random per-session CSRF token (256 bits of entropy)."""
    return secrets.token_urlsafe(_CSRF_TOKEN_BYTES)


def csrf_tokens_match(supplied: str | None, stored: str) -> bool:
    if not supplied or not stored:
        return False
    return hmac.compare_digest(supplied, stored)
