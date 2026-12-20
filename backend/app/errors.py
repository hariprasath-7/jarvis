from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("jarvis.errors")


class AppError(Exception):
    """Application error rendered as the standard JARVIS error envelope."""

    code = "internal_error"
    status_code = 500

    def __init__(
        self,
        message: str | None = None,
        *,
        details: dict[str, Any] | None = None,
        status_code: int | None = None,
        code: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.message = message or "An unexpected error occurred."
        self.details = details or {}
        self.headers = headers or {}
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code
        super().__init__(self.message)


class NotFoundError(AppError):
    code = "not_found"
    status_code = 404

    def __init__(self, message: str = "Resource does not exist.") -> None:
        super().__init__(message)


class ProviderError(AppError):
    code = "provider_unavailable"
    status_code = 503


class ProviderConfigurationError(ProviderError):
    code = "provider_configuration"


class ProviderUnavailableError(ProviderError):
    code = "provider_unavailable"


class ProviderTimeoutError(ProviderError):
    code = "provider_timeout"


class IntegrationConfigurationError(AppError):
    code = "integration_configuration_error"
    status_code = 503


class IntegrationNotConfiguredError(AppError):
    code = "integration_not_configured"
    status_code = 409


class DaymarkCredentialRejectedError(AppError):
    code = "daymark_credential_rejected"
    status_code = 403

    def __init__(
        self,
        message: str = (
            "DAYMARK rejected the stored credential (invalid, expired, or revoked). "
            "Replace it with a new read-only credential."
        ),
    ) -> None:
        super().__init__(message)


class DaymarkInsufficientScopeError(AppError):
    code = "daymark_insufficient_scope"
    status_code = 403

    def __init__(
        self,
        message: str = "The DAYMARK credential is missing the daymark:read scope.",
    ) -> None:
        super().__init__(message)


class DaymarkAccountDisabledError(AppError):
    code = "daymark_account_disabled"
    status_code = 403

    def __init__(
        self,
        message: str = "The DAYMARK account associated with this credential is disabled.",
    ) -> None:
        super().__init__(message)


class DaymarkResourceNotFoundError(AppError):
    code = "daymark_not_found"
    status_code = 404

    def __init__(
        self,
        message: str = "DAYMARK resource was not found or is not accessible.",
    ) -> None:
        super().__init__(message)


class DaymarkRateLimitedError(AppError):
    code = "daymark_rate_limited"
    status_code = 429

    def __init__(self, retry_after_seconds: int | None = None) -> None:
        details: dict[str, Any] = {}
        headers: dict[str, str] = {}
        if retry_after_seconds is not None:
            retry_after = max(1, int(retry_after_seconds))
            details["retry_after_seconds"] = retry_after
            headers["Retry-After"] = str(retry_after)
        super().__init__(
            "DAYMARK is rate limiting requests. Try again later.",
            details=details,
            headers=headers,
        )


class DaymarkUnavailableError(AppError):
    code = "daymark_unavailable"
    status_code = 503

    def __init__(self, reason: str | None = None) -> None:
        details = {"reason": reason} if reason else {}
        message = (
            "DAYMARK is unavailable right now. JARVIS did not retry automatically; try again later."
        )
        super().__init__(message, details=details)


class DaymarkInvalidResponseError(AppError):
    code = "daymark_invalid_response"
    status_code = 502

    def __init__(
        self,
        message: str = (
            "DAYMARK returned an unexpected response. Check the DAYMARK API URL configuration."
        ),
    ) -> None:
        super().__init__(message)


class DaymarkUnexpectedResponseError(AppError):
    code = "daymark_unexpected_response"
    status_code = 502

    def __init__(self, reason: str | None = None) -> None:
        details = {"reason": reason} if reason else {}
        super().__init__(
            "DAYMARK returned an unexpected HTTP response.",
            details=details,
        )


class UnauthorizedError(AppError):
    code = "unauthorized"
    status_code = 401

    def __init__(self, message: str = "Authentication required.") -> None:
        super().__init__(message)


class InvalidCredentialsError(AppError):
    code = "invalid_credentials"
    status_code = 401

    def __init__(self, message: str = "Invalid email or password.") -> None:
        super().__init__(message)


class SetupAlreadyCompletedError(AppError):
    code = "setup_already_completed"
    status_code = 409

    def __init__(self, message: str = "Initial account setup is already complete.") -> None:
        super().__init__(message)


class BootstrapConfigurationError(AppError):
    code = "bootstrap_not_configured"
    status_code = 503

    def __init__(
        self,
        message: str = "Initial owner bootstrap is not configured on this JARVIS server.",
    ) -> None:
        super().__init__(message)


class InvalidBootstrapTokenError(AppError):
    code = "invalid_bootstrap_token"
    status_code = 403

    def __init__(self, message: str = "Invalid bootstrap token.") -> None:
        super().__init__(message)


class RateLimitedError(AppError):
    code = "rate_limited"
    status_code = 429

    def __init__(self, retry_after_seconds: int) -> None:
        retry_after = max(1, int(retry_after_seconds))
        self.retry_after_seconds = retry_after
        super().__init__(
            "Too many authentication attempts. Try again later.",
            details={"retry_after_seconds": retry_after},
            headers={"Retry-After": str(retry_after)},
        )


class CsrfError(AppError):
    code = "csrf_failed"
    status_code = 403

    def __init__(self, message: str = "CSRF validation failed.") -> None:
        super().__init__(message)


def error_envelope(
    code: str, message: str, details: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}}}
