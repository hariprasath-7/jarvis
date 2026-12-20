from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, Request, Response, status

from ..config import Settings
from ..errors import (
    BootstrapConfigurationError,
    InvalidBootstrapTokenError,
    SetupAlreadyCompletedError,
)
from ..rate_limit import enforce_rate_limit
from ..schemas import (
    AuthSessionResponse,
    LoginRequest,
    SetupRequest,
    SetupStatusResponse,
    UserPublic,
)
from ..security import SESSION_COOKIE_NAME
from ..services.auth import AuthService
from .dependencies import (
    AuthContextDep,
    CsrfContextDep,
    require_trusted_origin,
)

router = APIRouter(prefix="/api/v1/auth")


def _set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=settings.session_lifetime_seconds,
        httponly=True,
        secure=settings.effective_session_cookie_secure,
        samesite="lax",
        path=settings.session_cookie_path,
    )


def _clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path=settings.session_cookie_path,
        secure=settings.effective_session_cookie_secure,
        httponly=True,
        samesite="lax",
    )


@router.get("/setup-status", response_model=SetupStatusResponse)
def setup_status(request: Request) -> SetupStatusResponse:
    with request.app.state.db.session() as session:
        required = AuthService(session, request.app.state.settings).setup_required()
    return SetupStatusResponse(setup_required=required)


@router.post(
    "/setup",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_trusted_origin)],
)
def setup(
    payload: SetupRequest,
    request: Request,
    response: Response,
) -> AuthSessionResponse:
    settings = request.app.state.settings
    rate_key = enforce_rate_limit(
        request, settings, scope="setup", limit=settings.auth_setup_rate_limit
    )
    configured_token = settings.bootstrap_token.strip()
    with request.app.state.db.session() as session:
        service = AuthService(session, settings)
        if not service.setup_required():
            request.app.state.auth_rate_limiter.reset(rate_key)
            raise SetupAlreadyCompletedError()
        if not configured_token:
            raise BootstrapConfigurationError()
        supplied_token = payload.bootstrap_token.get_secret_value().strip()
        if not hmac.compare_digest(supplied_token, configured_token):
            raise InvalidBootstrapTokenError()
        user, raw_token, csrf_token = service.create_initial_account(
            payload.email, payload.password.get_secret_value()
        )
        public_user = UserPublic.model_validate(user)
    request.app.state.auth_rate_limiter.reset(rate_key)
    _set_session_cookie(response, raw_token, settings)
    response.headers["Cache-Control"] = "no-store"
    return AuthSessionResponse(user=public_user, csrf_token=csrf_token)


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    dependencies=[Depends(require_trusted_origin)],
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
) -> AuthSessionResponse:
    settings = request.app.state.settings
    rate_key = enforce_rate_limit(
        request, settings, scope="login", limit=settings.auth_login_rate_limit
    )
    with request.app.state.db.session() as session:
        service = AuthService(session, settings)
        user = service.authenticate(payload.email, payload.password.get_secret_value())
        raw_token, csrf_token = service.create_session(user.id)
        public_user = UserPublic.model_validate(user)
    request.app.state.auth_rate_limiter.reset(rate_key)
    _set_session_cookie(response, raw_token, settings)
    response.headers["Cache-Control"] = "no-store"
    return AuthSessionResponse(user=public_user, csrf_token=csrf_token)


@router.get("/me", response_model=AuthSessionResponse)
def me(response: Response, context: AuthContextDep) -> AuthSessionResponse:
    response.headers["Cache-Control"] = "no-store"
    return AuthSessionResponse(
        user=UserPublic.model_validate(context.user),
        csrf_token=context.session.csrf_token,
    )


@router.post("/refresh", response_model=AuthSessionResponse)
def refresh(
    request: Request,
    response: Response,
    context: CsrfContextDep,
) -> AuthSessionResponse:
    settings = request.app.state.settings
    with request.app.state.db.session() as session:
        new_token, new_csrf = AuthService(session, settings).rotate_session(context)
    _set_session_cookie(response, new_token, settings)
    response.headers["Cache-Control"] = "no-store"
    return AuthSessionResponse(
        user=UserPublic.model_validate(context.user),
        csrf_token=new_csrf,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    context: CsrfContextDep,
) -> Response:
    settings = request.app.state.settings
    with request.app.state.db.session() as session:
        AuthService(session, settings).revoke_session(context.session.id)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.headers["Cache-Control"] = "no-store"
    _clear_session_cookie(response, settings)
    return response
