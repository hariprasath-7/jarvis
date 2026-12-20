from __future__ import annotations

import asyncio
import base64
import logging

import httpx
import pytest

from app.errors import IntegrationConfigurationError
from app.integrations.daymark.client import (
    DaymarkHttpClient,
    normalize_daymark_base_url,
)

TEST_CREDENTIAL = (
    "dmi_" + base64.urlsafe_b64encode(bytes(reversed(range(32)))).rstrip(b"=").decode("ascii")
)
VALID_PAGE = {"items": [], "total": 0, "page": 1, "page_size": 1}


def _run(coro):
    return asyncio.run(coro)


def test_base_url_normalization_and_scheme_rules():
    assert normalize_daymark_base_url("HTTPS://Daymark.Example.com:443/") == (
        "https://daymark.example.com"
    )
    assert normalize_daymark_base_url("https://daymark.example.com/prefix/") == (
        "https://daymark.example.com/prefix"
    )
    assert normalize_daymark_base_url("http://127.0.0.1:8000", environment="development") == (
        "http://127.0.0.1:8000"
    )
    assert normalize_daymark_base_url("http://localhost:8000/") == "http://localhost:8000"
    assert normalize_daymark_base_url("http://[::1]:8000") == "http://[::1]:8000"
    assert normalize_daymark_base_url("https://daymark.example.com", environment="production") == (
        "https://daymark.example.com"
    )


@pytest.mark.parametrize(
    ("raw_url", "environment"),
    [
        ("http://127.0.0.1:8000", "production"),
        ("http://daymark.example.com", "development"),
        ("ftp://daymark.example.com", "development"),
        ("https://user:pass@daymark.example.com", "development"),
        ("https://daymark.example.com?token=secret", "development"),
        ("https://daymark.example.com#fragment", "development"),
        ("https://daymark.example.com:99999", "development"),
        ("", "development"),
        ("   ", "development"),
        ("not a url", "development"),
    ],
)
def test_invalid_base_urls_are_rejected(raw_url: str, environment: str):
    with pytest.raises(IntegrationConfigurationError) as exc_info:
        normalize_daymark_base_url(raw_url, environment=environment)
    assert exc_info.value.code == "integration_configuration_error"
    assert exc_info.value.status_code == 503


def test_validate_sends_get_with_bearer_header_only():
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json=VALID_PAGE)

    client = DaymarkHttpClient(
        base_url="https://daymark.example.test/",
        environment="production",
        transport=httpx.MockTransport(handler),
    )
    result = _run(client.validate_connection(TEST_CREDENTIAL))
    assert result.status == "connected"
    assert result.error_category is None
    assert len(captured) == 1
    request = captured[0]
    assert request.method == "GET"
    assert request.url.path == "/api/v1/integrations/external/projects"
    assert dict(request.url.params) == {"page": "1", "page_size": "1"}
    assert request.headers["Authorization"] == f"Bearer {TEST_CREDENTIAL}"
    assert TEST_CREDENTIAL not in str(request.url)


def test_base_path_prefix_is_preserved_and_client_is_reused():
    urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        urls.append(str(request.url))
        return httpx.Response(200, json=VALID_PAGE)

    client = DaymarkHttpClient(
        base_url="https://daymark.example.test/api-gateway/",
        environment="production",
        transport=httpx.MockTransport(handler),
    )
    assert _run(client.validate_connection(TEST_CREDENTIAL)).status == "connected"
    assert _run(client.validate_connection(TEST_CREDENTIAL)).status == "connected"
    assert urls == [
        "https://daymark.example.test/api-gateway/api/v1/integrations/external/projects"
        "?page=1&page_size=1",
        "https://daymark.example.test/api-gateway/api/v1/integrations/external/projects"
        "?page=1&page_size=1",
    ]


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {},
        {"items": "nope", "total": 0, "page": 1, "page_size": 1},
        {"items": [1], "total": 1, "page": 1, "page_size": 1},
        {"items": [], "total": True, "page": 1, "page_size": 1},
        {"items": [], "total": -1, "page": 1, "page_size": 1},
        {"items": [], "total": 0, "page": 0, "page_size": 1},
        {"items": [], "total": 0, "page": 1, "page_size": 0},
        {"items": [], "total": 0, "page": 1, "page_size": 1, "extra": "ignored"},
    ],
)
def test_validation_requires_expected_pagination_contract(payload):
    if isinstance(payload, dict) and "extra" in payload:
        expected = "connected"
    else:
        expected = "error"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    client = DaymarkHttpClient(
        base_url="https://daymark.example.test",
        transport=httpx.MockTransport(handler),
    )
    result = _run(client.validate_connection(TEST_CREDENTIAL))
    assert result.status == expected
    if expected == "error":
        assert result.error_category == "invalid_response"


def test_invalid_json_is_reported_as_invalid_response():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"<html>not json</html>")

    client = DaymarkHttpClient(
        base_url="https://daymark.example.test",
        transport=httpx.MockTransport(handler),
    )
    result = _run(client.validate_connection(TEST_CREDENTIAL))
    assert result.status == "error"
    assert result.error_category == "invalid_response"


@pytest.mark.parametrize(
    ("response", "expected_status", "expected_category", "expected_retry"),
    [
        (httpx.Response(401), "invalid_credentials", "invalid_credentials", None),
        (httpx.Response(403), "insufficient_scope", "insufficient_scope", None),
        (
            httpx.Response(403, json={"error": {"code": "insufficient_scope"}}),
            "insufficient_scope",
            "insufficient_scope",
            None,
        ),
        (
            httpx.Response(403, json={"error": {"code": "account_disabled"}}),
            "account_disabled",
            "account_disabled",
            None,
        ),
        (httpx.Response(404), "error", "not_found", None),
        (httpx.Response(405), "error", "method_not_allowed", None),
        (httpx.Response(422), "error", "invalid_request", None),
        (
            httpx.Response(429, headers={"Retry-After": "30"}),
            "unavailable",
            "rate_limited",
            30,
        ),
        (httpx.Response(429), "unavailable", "rate_limited", None),
        (
            httpx.Response(429, headers={"Retry-After": "tomorrow"}),
            "unavailable",
            "rate_limited",
            None,
        ),
        (
            httpx.Response(429, headers={"Retry-After": "999999999"}),
            "unavailable",
            "rate_limited",
            86_400,
        ),
        (httpx.Response(500), "unavailable", "remote_server_error", None),
        (httpx.Response(503), "unavailable", "remote_server_error", None),
    ],
)
def test_http_error_mapping(response, expected_status, expected_category, expected_retry):
    def handler(request: httpx.Request) -> httpx.Response:
        return response

    client = DaymarkHttpClient(
        base_url="https://daymark.example.test",
        transport=httpx.MockTransport(handler),
    )
    result = _run(client.validate_connection(TEST_CREDENTIAL))
    assert result.status == expected_status
    assert result.error_category == expected_category
    assert result.retry_after_seconds == expected_retry


def test_redirects_are_not_followed_and_credentials_are_not_forwarded():
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            302,
            headers={"Location": "https://attacker.example/collect"},
        )

    client = DaymarkHttpClient(
        base_url="https://daymark.example.test",
        transport=httpx.MockTransport(handler),
    )
    result = _run(client.validate_connection(TEST_CREDENTIAL))
    assert result.status == "error"
    assert result.error_category == "unexpected_redirect"
    assert len(calls) == 1


def test_timeout_and_connection_errors_are_safe():
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    timeout_client = DaymarkHttpClient(
        base_url="https://daymark.example.test",
        transport=httpx.MockTransport(timeout),
    )
    result = _run(timeout_client.validate_connection(TEST_CREDENTIAL))
    assert result.status == "unavailable"
    assert result.error_category == "timeout"
    assert TEST_CREDENTIAL not in repr(result)

    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    refused_client = DaymarkHttpClient(
        base_url="https://daymark.example.test",
        transport=httpx.MockTransport(refused),
    )
    result = _run(refused_client.validate_connection(TEST_CREDENTIAL))
    assert result.status == "unavailable"
    assert result.error_category == "network_unavailable"


def test_invalid_base_url_fails_when_used_and_client_can_close():
    client = DaymarkHttpClient(base_url="http://daymark.example.test")
    with pytest.raises(IntegrationConfigurationError):
        _run(client.validate_connection(TEST_CREDENTIAL))
    _run(client.aclose())

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=VALID_PAGE)

    reusable = DaymarkHttpClient(
        base_url="https://daymark.example.test",
        transport=httpx.MockTransport(handler),
    )
    assert _run(reusable.validate_connection(TEST_CREDENTIAL)).status == "connected"
    _run(reusable.aclose())
    assert _run(reusable.validate_connection(TEST_CREDENTIAL)).status == "connected"
    _run(reusable.aclose())


def test_validation_does_not_log_credential(caplog):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    client = DaymarkHttpClient(
        base_url="https://daymark.example.test",
        transport=httpx.MockTransport(handler),
    )
    with caplog.at_level(logging.DEBUG):
        result = _run(client.validate_connection(TEST_CREDENTIAL))
    assert result.status == "invalid_credentials"
    assert TEST_CREDENTIAL not in caplog.text
