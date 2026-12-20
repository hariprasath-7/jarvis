from __future__ import annotations

import ipaddress
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit, urlunsplit

import httpx

from ...errors import IntegrationConfigurationError

ValidationStatus = Literal[
    "connected",
    "invalid_credentials",
    "insufficient_scope",
    "account_disabled",
    "unavailable",
    "error",
]

VALIDATION_PATH = "/api/v1/integrations/external/projects"
_PRODUCTION_ENVS = {"production", "prod"}
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
_MAX_RETRY_AFTER_SECONDS = 86_400
MAX_RESPONSE_BYTES = 1_000_000
EXTERNAL_PATH_PREFIX = "/api/v1/integrations/external/"


@dataclass(frozen=True)
class DaymarkValidationResult:
    """Safe, typed outcome of a DAYMARK connection validation attempt."""

    status: ValidationStatus
    error_category: str | None = None
    retry_after_seconds: int | None = None


@dataclass(frozen=True)
class DaymarkHttpResult:
    """Safe outcome of a read-only DAYMARK data request."""

    ok: bool
    payload: object | None = None
    error_category: str | None = None
    retry_after_seconds: int | None = None


def normalize_daymark_base_url(raw_url: str, *, environment: str = "development") -> str:
    """Validate and normalize the configured DAYMARK API base URL.

    HTTPS is required in production. Plain HTTP is accepted only for loopback
    hosts during local development. Credentials, queries, and fragments are
    rejected so a bearer token can never be smuggled through the base URL.
    """
    if not isinstance(raw_url, str):
        raise IntegrationConfigurationError("DAYMARK API base URL is not configured correctly.")
    candidate = raw_url.strip()
    if not candidate or any(ch.isspace() or ord(ch) < 32 for ch in candidate):
        raise IntegrationConfigurationError("DAYMARK API base URL is not configured correctly.")

    parsed = urlsplit(candidate)
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"} or not parsed.hostname:
        raise IntegrationConfigurationError("DAYMARK API base URL must use http or https.")
    if parsed.username is not None or parsed.password is not None:
        raise IntegrationConfigurationError("DAYMARK API base URL must not contain credentials.")
    if parsed.query or parsed.fragment:
        raise IntegrationConfigurationError(
            "DAYMARK API base URL must not contain a query string or fragment."
        )
    try:
        port = parsed.port
    except ValueError as exc:
        raise IntegrationConfigurationError("DAYMARK API base URL has an invalid port.") from exc

    hostname = parsed.hostname.lower()
    is_loopback = _is_loopback_host(hostname)
    if environment.strip().lower() in _PRODUCTION_ENVS:
        if scheme != "https":
            raise IntegrationConfigurationError(
                "DAYMARK API base URL must use HTTPS in production."
            )
    elif scheme == "http" and not is_loopback:
        raise IntegrationConfigurationError(
            "DAYMARK API base URL must use HTTPS except for localhost development."
        )

    if (scheme == "https" and port == 443) or (scheme == "http" and port == 80):
        port = None
    host_display = f"[{hostname}]" if ":" in hostname else hostname
    netloc = f"{host_display}:{port}" if port is not None else host_display
    path = parsed.path.rstrip("/")
    return urlunsplit((scheme, netloc, path, "", ""))


def _is_loopback_host(hostname: str) -> bool:
    if hostname in _LOCAL_HOSTS:
        return True
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


class DaymarkHttpClient:
    """Bounded, GET-only async HTTP client for DAYMARK's external API.

    The credential is sent only in the ``Authorization`` header. Redirects are
    never followed, TLS verification is always enabled, and the shared
    ``httpx.AsyncClient`` is created at most once per connector service.
    """

    def __init__(
        self,
        *,
        base_url: str,
        environment: str = "development",
        connect_timeout_seconds: float = 5.0,
        request_timeout_seconds: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._raw_base_url = base_url
        self._environment = environment
        self._timeout = httpx.Timeout(
            connect_timeout_seconds,
            read=request_timeout_seconds,
            write=request_timeout_seconds,
            pool=connect_timeout_seconds,
        )
        self._transport = transport
        self._client: httpx.AsyncClient | None = None
        self._base_url: str | None = None

    def _configured_base_url(self) -> str:
        if self._base_url is None:
            self._base_url = normalize_daymark_base_url(
                self._raw_base_url, environment=self._environment
            )
        return self._base_url

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=self._timeout,
                follow_redirects=False,
                verify=True,
                trust_env=False,
                transport=self._transport,
                headers={"Accept": "application/json"},
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def validate_connection(self, credential: str) -> DaymarkValidationResult:
        """Verify a credential with a minimal documented read-only GET request."""
        base_url = self._configured_base_url()
        client = self._get_client()
        url = f"{base_url}{VALIDATION_PATH}"
        try:
            response = await client.get(
                url,
                params={"page": 1, "page_size": 1},
                headers={"Authorization": f"Bearer {credential}"},
            )
        except httpx.TimeoutException:
            return DaymarkValidationResult(status="unavailable", error_category="timeout")
        except httpx.RequestError:
            return DaymarkValidationResult(
                status="unavailable", error_category="network_unavailable"
            )
        except httpx.HTTPError:
            return DaymarkValidationResult(
                status="unavailable", error_category="network_unavailable"
            )
        return _classify_response(response)

    async def get_json(
        self,
        path: str,
        *,
        credential: str,
        params: Mapping[str, str | int] | None = None,
    ) -> DaymarkHttpResult:
        """Issue one bounded GET to a documented DAYMARK external API path.

        The path must stay inside the read-only external namespace; query
        parameters are passed separately and the bearer credential is sent only
        through the ``Authorization`` header.
        """
        if not isinstance(path, str) or not path.startswith(EXTERNAL_PATH_PREFIX):
            raise ValueError("DAYMARK path must be inside the external API namespace.")
        if "?" in path or "#" in path:
            raise ValueError("DAYMARK path must not contain a query or fragment.")
        base_url = self._configured_base_url()
        client = self._get_client()
        url = f"{base_url}{path}"
        clean_params = (
            {str(key): str(value) for key, value in params.items()}
            if params is not None
            else None
        )
        try:
            response = await client.get(
                url,
                params=clean_params,
                headers={"Authorization": f"Bearer {credential}"},
            )
        except httpx.TimeoutException:
            return DaymarkHttpResult(ok=False, error_category="timeout")
        except httpx.RequestError:
            return DaymarkHttpResult(ok=False, error_category="network_unavailable")
        except httpx.HTTPError:
            return DaymarkHttpResult(ok=False, error_category="network_unavailable")
        return _classify_data_response(response)


def _classify_data_response(response: httpx.Response) -> DaymarkHttpResult:
    status = response.status_code
    if status == 200:
        if len(response.content) > MAX_RESPONSE_BYTES:
            return DaymarkHttpResult(ok=False, error_category="response_too_large")
        try:
            payload = response.json()
        except ValueError:
            return DaymarkHttpResult(ok=False, error_category="invalid_response")
        if not isinstance(payload, dict):
            return DaymarkHttpResult(ok=False, error_category="invalid_response")
        return DaymarkHttpResult(ok=True, payload=payload)
    if status == 401:
        return DaymarkHttpResult(ok=False, error_category="invalid_credentials")
    if status == 403:
        code = _error_code(response)
        if code == "account_disabled":
            return DaymarkHttpResult(ok=False, error_category="account_disabled")
        return DaymarkHttpResult(ok=False, error_category="insufficient_scope")
    if status == 404:
        return DaymarkHttpResult(ok=False, error_category="not_found")
    if status == 405:
        return DaymarkHttpResult(ok=False, error_category="method_not_allowed")
    if status == 422:
        return DaymarkHttpResult(ok=False, error_category="invalid_request")
    if status == 429:
        return DaymarkHttpResult(
            ok=False,
            error_category="rate_limited",
            retry_after_seconds=_retry_after_seconds(response),
        )
    if 500 <= status <= 599:
        return DaymarkHttpResult(ok=False, error_category="remote_server_error")
    if 300 <= status <= 399:
        return DaymarkHttpResult(ok=False, error_category="unexpected_redirect")
    return DaymarkHttpResult(ok=False, error_category="unexpected_status")


def _classify_response(response: httpx.Response) -> DaymarkValidationResult:
    status = response.status_code
    if status == 200:
        try:
            payload = response.json()
        except ValueError:
            return DaymarkValidationResult(status="error", error_category="invalid_response")
        if not _is_projects_page(payload):
            return DaymarkValidationResult(status="error", error_category="invalid_response")
        return DaymarkValidationResult(status="connected")
    if status == 401:
        return DaymarkValidationResult(
            status="invalid_credentials", error_category="invalid_credentials"
        )
    if status == 403:
        code = _error_code(response)
        if code == "account_disabled":
            return DaymarkValidationResult(
                status="account_disabled", error_category="account_disabled"
            )
        return DaymarkValidationResult(
            status="insufficient_scope", error_category="insufficient_scope"
        )
    if status == 404:
        return DaymarkValidationResult(status="error", error_category="not_found")
    if status == 405:
        return DaymarkValidationResult(status="error", error_category="method_not_allowed")
    if status == 422:
        return DaymarkValidationResult(status="error", error_category="invalid_request")
    if status == 429:
        return DaymarkValidationResult(
            status="unavailable",
            error_category="rate_limited",
            retry_after_seconds=_retry_after_seconds(response),
        )
    if 500 <= status <= 599:
        return DaymarkValidationResult(
            status="unavailable", error_category="remote_server_error"
        )
    if 300 <= status <= 399:
        return DaymarkValidationResult(status="error", error_category="unexpected_redirect")
    return DaymarkValidationResult(status="error", error_category="unexpected_status")


def _is_projects_page(payload: object) -> bool:
    if not isinstance(payload, dict):
        return False
    items = payload.get("items")
    total = payload.get("total")
    page = payload.get("page")
    page_size = payload.get("page_size")
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        return False
    if isinstance(total, bool) or not isinstance(total, int) or total < 0:
        return False
    if isinstance(page, bool) or not isinstance(page, int) or page < 1:
        return False
    if isinstance(page_size, bool) or not isinstance(page_size, int) or page_size < 1:
        return False
    return len(items) <= page_size


def _error_code(response: httpx.Response) -> str | None:
    try:
        payload = response.json()
    except ValueError:
        return None
    if not isinstance(payload, dict):
        return None
    error = payload.get("error")
    if not isinstance(error, dict):
        return None
    code = error.get("code")
    return code if isinstance(code, str) else None


def _retry_after_seconds(response: httpx.Response) -> int | None:
    raw = response.headers.get("Retry-After")
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned.isdigit():
        return None
    value = int(cleaned)
    if value < 0:
        return None
    return min(value, _MAX_RETRY_AFTER_SECONDS)
