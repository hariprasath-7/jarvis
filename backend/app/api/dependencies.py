from __future__ import annotations

from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Request

from ..errors import CsrfError, UnauthorizedError
from ..security import CSRF_HEADER_NAME, SESSION_COOKIE_NAME, csrf_tokens_match
from ..services.auth import AuthContext, AuthService


def get_auth_context(request: Request) -> AuthContext:
    """Resolve the authenticated user and session exclusively from the cookie."""
    settings = request.app.state.settings
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    with request.app.state.db.session() as session:
        context = AuthService(session, settings).resolve_session(raw_token)
    if context is None:
        raise UnauthorizedError()
    return context


AuthContextDep = Annotated[AuthContext, Depends(get_auth_context)]


def require_auth(context: AuthContextDep) -> AuthContext:
    return context


def require_owner_scope(context: AuthContextDep) -> str:
    """Return the authenticated user's stable database ID as the owner scope.

    Owner identity comes only from the validated server-side session. Client
    supplied user IDs in bodies, query parameters, or headers are never used.
    """
    return context.user.id


def _normalize_origin(value: str, *, allow_path: bool) -> str | None:
    try:
        parsed = urlsplit(value.strip())
    except ValueError:
        return None
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return None
    if parsed.username is not None or parsed.password is not None:
        return None
    if parsed.query or parsed.fragment:
        return None
    if not allow_path and parsed.path not in {"", "/"}:
        return None
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


def _trusted_origins(request: Request) -> set[str]:
    settings = request.app.state.settings
    origins: set[str] = set()
    for configured in settings.cors_origin_list:
        normalized = _normalize_origin(configured, allow_path=True)
        if normalized:
            origins.add(normalized)
    base = _normalize_origin(str(request.base_url), allow_path=True)
    if base:
        origins.add(base)
    return origins


def validate_request_origin(request: Request) -> None:
    """Reject browser mutations coming from an untrusted site.

    Modern browsers send ``Origin`` (and ``Sec-Fetch-Site``) on cross-site
    POST/PUT/DELETE requests. This complements the session-bound CSRF token,
    and protects pre-session endpoints such as setup and login from login CSRF.
    Non-browser clients that send no Origin/Referer are not blocked here, but
    still need valid credentials/session and CSRF token where applicable.
    """
    sec_fetch_site = request.headers.get("sec-fetch-site")
    if sec_fetch_site and sec_fetch_site.strip().lower() == "cross-site":
        raise CsrfError("Request origin is not allowed.")
    trusted = _trusted_origins(request)
    origin = request.headers.get("origin")
    if origin is not None:
        normalized = _normalize_origin(origin, allow_path=False)
        if normalized is None or normalized not in trusted:
            raise CsrfError("Request origin is not allowed.")
        return
    referer = request.headers.get("referer")
    if referer:
        normalized = _normalize_origin(referer, allow_path=True)
        if normalized is None or normalized not in trusted:
            raise CsrfError("Request origin is not allowed.")


def require_trusted_origin(request: Request) -> None:
    validate_request_origin(request)


def require_csrf(
    request: Request,
    context: AuthContextDep,
) -> AuthContext:
    """Require a trusted origin and the synchronizer CSRF header for mutations."""
    validate_request_origin(request)
    supplied = request.headers.get(CSRF_HEADER_NAME)
    if not supplied or not csrf_tokens_match(supplied, context.session.csrf_token):
        raise CsrfError()
    return context


CsrfContextDep = Annotated[AuthContext, Depends(require_csrf)]
OwnerScopeDep = Annotated[str, Depends(require_owner_scope)]
