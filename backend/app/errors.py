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
    ) -> None:
        self.message = message or "An unexpected error occurred."
        self.details = details or {}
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


def error_envelope(
    code: str, message: str, details: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}}}
