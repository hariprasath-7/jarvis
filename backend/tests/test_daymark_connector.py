from __future__ import annotations

import asyncio
import base64
from contextlib import contextmanager

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.database import utcnow
from app.integrations.credentials.crypto import CredentialCipher
from app.integrations.daymark import DaymarkHttpClient, DaymarkIntegrationService
from app.main import create_app
from app.models import IntegrationCredential
from app.tools import build_default_registry

from .conftest import (
    TEST_PASSWORD,
    authenticated_client,
    create_user_direct,
    login_client_account,
)

TEST_KEY = base64.urlsafe_b64encode(b"j" * 32).rstrip(b"=").decode("ascii")
VALID_PAGE = {"items": [], "total": 0, "page": 1, "page_size": 1}


def _token(seed: int) -> str:
    return (
        "dmi_"
        + base64.urlsafe_b64encode(bytes([seed]) * 32).rstrip(b"=").decode("ascii")
    )


TOKEN_A = _token(1)
TOKEN_B = _token(2)
TOKEN_C = _token(3)


class Recorder:
    def __init__(self, responses: list[object] | None = None, handler=None) -> None:
        self.responses = list(responses or [])
        self.handler = handler
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.handler is not None:
            return self.handler(request)
        if self.responses:
            next_response = self.responses.pop(0)
            if isinstance(next_response, Exception):
                raise next_response
            return next_response  # type: ignore[return-value]
        return httpx.Response(200, json=VALID_PAGE)


@contextmanager
def _app_client(
    make_settings,
    fake_provider,
    *,
    responses: list[object] | None = None,
    encryption_key: str | None = TEST_KEY,
    base_url: str = "https://daymark.example.test",
    environment: str = "development",
    handler=None,
):
    settings = make_settings()
    settings.env = environment
    settings.daymark_api_base_url = base_url
    settings.daymark_credential_encryption_key = (
        TEST_KEY if encryption_key is None else encryption_key
    )
    recorder = Recorder(responses, handler)
    http_client = DaymarkHttpClient(
        base_url=base_url,
        environment=environment,
        transport=httpx.MockTransport(recorder),
    )
    app = create_app(settings=settings, provider=fake_provider, daymark_http_client=http_client)
    with authenticated_client(app) as client:
        yield client, app, recorder


def _configure(client: TestClient, token: str = TOKEN_A):
    return client.put(
        "/api/v1/integrations/daymark/credentials",
        json={"credential": token},
    )


def _validate(client: TestClient):
    return client.post("/api/v1/integrations/daymark/validate")


def _status(client: TestClient):
    return client.get("/api/v1/integrations/daymark/status")


def _credential_rows(app) -> list[IntegrationCredential]:
    with app.state.db.session() as session:
        return list(session.scalars(select(IntegrationCredential)).all())


def _count_credentials(app) -> int:
    with app.state.db.session() as session:
        return int(session.scalar(select(func.count()).select_from(IntegrationCredential)))


def test_status_starts_not_configured_with_verified_read_only_contract(
    make_settings, fake_provider
):
    with _app_client(make_settings, fake_provider) as (client, _app, _recorder):
        response = _status(client)
    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "daymark"
    assert payload["display_name"] == "DAYMARK"
    assert payload["status"] == "not_configured"
    assert payload["read_only"] is True
    assert payload["connected"] is False
    assert payload["credential_configured"] is False
    assert payload["contract_verified"] is True
    assert payload["credential_storage_ready"] is True
    assert payload["supported_capabilities"] == [
        "tasks:read",
        "projects:read",
        "milestones:read",
    ]
    assert payload["missing_prerequisites"] == []
    assert payload["last_validated_at"] is None
    assert payload["last_validation_attempt_at"] is None
    assert payload["last_error_category"] is None
    assert "not connected" in payload["message"].lower()


def test_configure_encrypts_credential_and_never_returns_raw_token(make_settings, fake_provider):
    with _app_client(make_settings, fake_provider) as (client, app, _recorder):
        user_id = client.get("/api/v1/auth/me").json()["user"]["id"]
        response = _configure(client)
        rows = _credential_rows(app)
        status_payload = _status(client).json()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "configured"
    assert payload["connected"] is False
    assert payload["credential_configured"] is True
    assert payload["credential_storage_ready"] is True
    assert payload["last_validated_at"] is None
    assert "not yet validated" in payload["message"].lower()
    assert TOKEN_A not in response.text
    assert TOKEN_A not in str(status_payload)
    assert "configured" in status_payload["status"]

    assert len(rows) == 1
    row = rows[0]
    assert row.owner_scope == user_id
    assert row.owner_scope != "local"
    assert row.provider == "daymark"
    assert row.scopes == ["daymark:read"]
    assert row.encrypted_credential.startswith("v1.")
    assert TOKEN_A not in row.encrypted_credential
    cipher = CredentialCipher.from_encoded_key(TEST_KEY)
    assert cipher.decrypt(row.encrypted_credential) == TOKEN_A


def test_validate_success_calls_documented_endpoint_and_marks_connected(
    make_settings, fake_provider
):
    with _app_client(make_settings, fake_provider) as (client, app, recorder):
        assert _configure(client).status_code == 200
        response = _validate(client)
        rows = _credential_rows(app)

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "connected"
    assert payload["connected"] is True
    assert payload["credential_configured"] is True
    assert payload["last_validated_at"] is not None
    assert payload["last_validation_attempt_at"] is not None
    assert payload["last_error_category"] is None
    assert TOKEN_A not in response.text
    assert len(recorder.requests) == 1
    request = recorder.requests[0]
    assert request.method == "GET"
    assert request.url.path == "/api/v1/integrations/external/projects"
    assert dict(request.url.params) == {"page": "1", "page_size": "1"}
    assert request.headers["Authorization"] == f"Bearer {TOKEN_A}"
    assert TOKEN_A not in str(request.url)
    assert rows[0].last_validation_status == "connected"
    assert rows[0].last_validated_at is not None


@pytest.mark.parametrize(
    ("remote_response", "expected_status", "expected_category", "expected_retry"),
    [
        (httpx.Response(401), "invalid_credentials", "invalid_credentials", None),
        (httpx.Response(403), "insufficient_scope", "insufficient_scope", None),
        (
            httpx.Response(403, json={"error": {"code": "account_disabled"}}),
            "account_disabled",
            "account_disabled",
            None,
        ),
        (
            httpx.Response(429, headers={"Retry-After": "45"}),
            "unavailable",
            "rate_limited",
            45,
        ),
        (httpx.Response(502), "unavailable", "remote_server_error", None),
        (
            httpx.Response(200, content=b"not-json"),
            "error",
            "invalid_response",
            None,
        ),
    ],
)
def test_validation_failures_map_to_safe_statuses(
    make_settings,
    fake_provider,
    remote_response,
    expected_status,
    expected_category,
    expected_retry,
):
    with _app_client(make_settings, fake_provider, responses=[remote_response]) as (
        client,
        _app,
        _recorder,
    ):
        assert _configure(client).status_code == 200
        response = _validate(client)
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == expected_status
    assert payload["connected"] is False
    assert payload["last_error_category"] == expected_category
    assert payload["last_validated_at"] is None
    assert payload["last_validation_attempt_at"] is not None
    assert payload["retry_after_seconds"] == expected_retry
    assert TOKEN_A not in response.text


def test_network_failure_is_reported_as_unavailable(make_settings, fake_provider):
    with _app_client(
        make_settings,
        fake_provider,
        handler=lambda request: (_ for _ in ()).throw(
            httpx.ConnectError("refused", request=request)
        ),
    ) as (client, _app, _recorder):
        assert _configure(client).status_code == 200
        payload = _validate(client).json()
    assert payload["status"] == "unavailable"
    assert payload["connected"] is False
    assert payload["last_error_category"] == "network_unavailable"


def test_failed_revalidation_reports_failure_and_keeps_last_success_time(
    make_settings, fake_provider
):
    with _app_client(
        make_settings,
        fake_provider,
        responses=[httpx.Response(200, json=VALID_PAGE), httpx.Response(401)],
    ) as (client, _app, _recorder):
        assert _configure(client).status_code == 200
        connected = _validate(client).json()
        assert connected["status"] == "connected"
        failed = _validate(client).json()
    assert failed["status"] == "invalid_credentials"
    assert failed["connected"] is False
    assert failed["last_validated_at"] == connected["last_validated_at"]
    assert failed["last_validation_attempt_at"] != failed["last_validated_at"]


def test_replace_credential_resets_validation_and_keeps_single_row(make_settings, fake_provider):
    with _app_client(make_settings, fake_provider) as (client, app, recorder):
        assert _configure(client, TOKEN_A).status_code == 200
        assert _validate(client).json()["status"] == "connected"
        replaced = _configure(client, TOKEN_B)
        rows = _credential_rows(app)
        assert _validate(client).json()["status"] == "connected"
        recorder_requests = list(recorder.requests)

    assert replaced.status_code == 200
    payload = replaced.json()
    assert payload["status"] == "configured"
    assert payload["connected"] is False
    assert payload["last_validated_at"] is None
    assert payload["last_validation_attempt_at"] is None
    assert payload["last_error_category"] is None
    assert TOKEN_B not in replaced.text
    assert len(rows) == 1
    cipher = CredentialCipher.from_encoded_key(TEST_KEY)
    assert cipher.decrypt(rows[0].encrypted_credential) == TOKEN_B
    assert TOKEN_A not in rows[0].encrypted_credential
    assert recorder_requests[0].headers["Authorization"] == f"Bearer {TOKEN_A}"
    assert recorder_requests[1].headers["Authorization"] == f"Bearer {TOKEN_B}"


def test_disconnect_deletes_credential_and_repeated_disconnect_is_safe(
    make_settings, fake_provider
):
    with _app_client(make_settings, fake_provider) as (client, app, _recorder):
        assert _configure(client).status_code == 200
        first = client.delete("/api/v1/integrations/daymark/credentials")
        second = client.delete("/api/v1/integrations/daymark/credentials")
        status_after = _status(client).json()
        validate_after = _validate(client)
        count = _count_credentials(app)

    assert first.status_code == 204
    assert first.content == b""
    assert second.status_code == 204
    assert count == 0
    assert status_after["status"] == "not_configured"
    assert status_after["credential_configured"] is False
    assert validate_after.status_code == 409
    error = validate_after.json()["error"]
    assert error["code"] == "integration_not_configured"
    assert TOKEN_A not in validate_after.text


def test_validation_without_credential_is_not_configured(make_settings, fake_provider):
    with _app_client(make_settings, fake_provider) as (client, _app, _recorder):
        response = _validate(client)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "integration_not_configured"


def test_missing_encryption_key_fails_closed_without_saving(make_settings, fake_provider):
    with _app_client(make_settings, fake_provider, encryption_key="") as (
        client,
        app,
        _recorder,
    ):
        initial = _status(client).json()
        response = _configure(client)
        count = _count_credentials(app)
    assert initial["status"] == "not_configured"
    assert initial["credential_storage_ready"] is False
    assert "encryption" in initial["message"].lower()
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "integration_configuration_error"
    assert count == 0
    assert TOKEN_A not in response.text


def test_invalid_encryption_key_fails_closed(make_settings, fake_provider):
    with _app_client(make_settings, fake_provider, encryption_key="not-a-valid-key") as (
        client,
        app,
        _recorder,
    ):
        response = _configure(client)
        count = _count_credentials(app)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "integration_configuration_error"
    assert count == 0


def test_configured_credential_reports_error_when_key_becomes_unavailable(
    make_settings, fake_provider
):
    configured_settings = make_settings()
    configured_settings.env = "development"
    configured_settings.daymark_api_base_url = "https://daymark.example.test"
    configured_settings.daymark_credential_encryption_key = TEST_KEY
    app = create_app(settings=configured_settings, provider=fake_provider)
    with authenticated_client(app) as client:
        assert _configure(client).status_code == 200

    without_key = make_settings()
    without_key.env = "development"
    without_key.daymark_api_base_url = "https://daymark.example.test"
    without_key.daymark_credential_encryption_key = ""
    app_without_key = create_app(settings=without_key, provider=fake_provider)
    with TestClient(app_without_key) as client:
        login_client_account(client)
        status_payload = _status(client).json()
        replace = _configure(client, TOKEN_B)
        validate = _validate(client)
    assert status_payload["status"] == "error"
    assert status_payload["connected"] is False
    assert status_payload["credential_configured"] is True
    assert status_payload["credential_storage_ready"] is False
    assert status_payload["last_error_category"] == "configuration_error"
    assert replace.status_code == 503
    assert validate.status_code == 503
    assert validate.json()["error"]["code"] == "integration_configuration_error"


def test_wrong_encryption_key_cannot_decrypt_stored_credential(make_settings, fake_provider):
    original_settings = make_settings()
    original_settings.env = "development"
    original_settings.daymark_api_base_url = "https://daymark.example.test"
    original_settings.daymark_credential_encryption_key = TEST_KEY
    original_app = create_app(settings=original_settings, provider=fake_provider)
    with authenticated_client(original_app) as client:
        assert _configure(client).status_code == 200

    other_key = base64.urlsafe_b64encode(b"z" * 32).rstrip(b"=").decode("ascii")
    wrong_key_settings = make_settings()
    wrong_key_settings.env = "development"
    wrong_key_settings.daymark_api_base_url = "https://daymark.example.test"
    wrong_key_settings.daymark_credential_encryption_key = other_key
    wrong_key_app = create_app(settings=wrong_key_settings, provider=fake_provider)
    with TestClient(wrong_key_app) as client:
        login_client_account(client)
        response = _validate(client)
        status_payload = _status(client).json()
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "error"
    assert payload["connected"] is False
    assert payload["last_error_category"] == "credential_unreadable"
    assert status_payload["status"] == "error"
    assert TOKEN_A not in response.text


@pytest.mark.parametrize(
    "payload",
    [
        {"credential": ""},
        {"credential": "dmi_short"},
        {"credential": "sk_" + "a" * 43},
        {"credential": "dmi_" + "!" * 43},
        {"credential": "dmi_" + "a" * 42},
        {"credential": "dmi_" + "a" * 44},
        {"credential": 12345},
        {},
    ],
)
def test_invalid_credential_formats_are_rejected_without_echo(
    make_settings, fake_provider, payload
):
    with _app_client(make_settings, fake_provider) as (client, app, _recorder):
        response = client.put(
            "/api/v1/integrations/daymark/credentials", json=payload
        )
        count = _count_credentials(app)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert count == 0
    assert "sk_" not in response.text
    assert "!" * 10 not in response.text


@pytest.mark.parametrize("extra_field", ["owner_scope", "user_id", "workspace_id"])
def test_client_supplied_owner_fields_are_rejected(make_settings, fake_provider, extra_field):
    with _app_client(make_settings, fake_provider) as (client, app, _recorder):
        response = client.put(
            "/api/v1/integrations/daymark/credentials",
            json={"credential": TOKEN_A, extra_field: "another-user"},
        )
        count = _count_credentials(app)
    assert response.status_code == 422
    assert count == 0


def test_forged_owner_headers_and_query_are_ignored(make_settings, fake_provider):
    with _app_client(make_settings, fake_provider) as (client, app, _recorder):
        user_id = client.get("/api/v1/auth/me").json()["user"]["id"]
        response = client.put(
            "/api/v1/integrations/daymark/credentials?owner_scope=user-b&user_id=user-b",
            json={"credential": TOKEN_A},
            headers={"X-User-Id": "user-b", "X-Owner-Scope": "user-b"},
        )
        rows = _credential_rows(app)
        status_payload = client.get(
            "/api/v1/integrations/daymark/status?user_id=user-b",
            headers={"X-User-Id": "user-b"},
        ).json()
    assert response.status_code == 200
    assert len(rows) == 1
    assert rows[0].owner_scope == user_id
    assert rows[0].owner_scope != "user-b"
    assert status_payload["credential_configured"] is True


def test_service_enforces_owner_scope_isolation(make_settings, fake_provider):
    seen_tokens: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_tokens.append(request.headers["Authorization"])
        return httpx.Response(200, json=VALID_PAGE)

    with _app_client(make_settings, fake_provider) as (client, app, _recorder):
        service = DaymarkIntegrationService(
            app.state.db,
            app.state.settings,
            http_client=DaymarkHttpClient(
                base_url="https://daymark.example.test",
                transport=httpx.MockTransport(handler),
            ),
        )
        try:
            service.configure_credential("user-a", TOKEN_A)
            assert service.status("user-a").status == "configured"
            assert service.status("user-b").status == "not_configured"

            service.configure_credential("user-b", TOKEN_B)
            rows = _credential_rows(app)
            assert {(row.owner_scope, row.provider) for row in rows} == {
                ("user-a", "daymark"),
                ("user-b", "daymark"),
            }

            assert asyncio.run(service.validate("user-a")).status == "connected"
            assert asyncio.run(service.validate("user-b")).status == "connected"
            assert seen_tokens == [f"Bearer {TOKEN_A}", f"Bearer {TOKEN_B}"]

            service.disconnect("user-a")
            assert service.status("user-a").status == "not_configured"
            assert service.status("user-b").status == "connected"
        finally:
            asyncio.run(service.aclose())


def test_malformed_stored_credential_fails_safely(make_settings, fake_provider):
    with _app_client(make_settings, fake_provider) as (client, app, _recorder):
        assert _configure(client).status_code == 200
        with app.state.db.session() as session:
            row = session.scalars(select(IntegrationCredential)).one()
            row.encrypted_credential = "v1.malformed.value"
            session.commit()
        response = _validate(client)
        status_payload = _status(client).json()
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "error"
    assert payload["connected"] is False
    assert payload["last_error_category"] == "credential_unreadable"
    assert "malformed" not in response.text.lower()
    assert payload["last_validated_at"] is None
    assert status_payload["last_error_category"] == "credential_unreadable"


def test_daymark_responses_expose_no_secret_fields_or_values(make_settings, fake_provider):
    with _app_client(make_settings, fake_provider) as (client, _app, _recorder):
        payloads = [
            _status(client).json(),
            _configure(client).json(),
            _validate(client).json(),
        ]

    forbidden_strings = (
        TOKEN_A.lower(),
        "encrypted_credential",
        "ciphertext",
        "shared_secret",
        "api_key",
        "access_token",
        "refresh_token",
        "password",
        "authorization",
    )
    for payload in payloads:
        text = str(payload).lower()
        for forbidden in forbidden_strings:
            assert forbidden not in text
        assert "status" in payload


def test_daymark_retrieval_endpoints_are_read_only_and_require_configured_credential(
    make_settings, fake_provider
):
    with _app_client(make_settings, fake_provider) as (client, _app, _recorder):
        for path in (
            "/api/v1/integrations/daymark/tasks",
            "/api/v1/integrations/daymark/projects",
            "/api/v1/integrations/daymark/projects/00000000-0000-0000-0000-000000000000",
            "/api/v1/integrations/daymark/projects/00000000-0000-0000-0000-000000000000/milestones",
        ):
            response = client.get(path)
            assert response.status_code == 409
            assert response.json()["error"]["code"] == "integration_not_configured"
        # Legacy or write-style DAYMARK routes do not exist.
        for path in (
            "/api/v1/integrations/daymark/connect",
            "/api/v1/integrations/daymark/disconnect",
        ):
            assert client.get(path).status_code == 404
        assert client.post("/api/v1/integrations/daymark/connect").status_code == 404
        assert client.post("/api/v1/integrations/daymark/credentials").status_code == 405
        assert client.post("/api/v1/integrations/daymark/tasks").status_code == 405
        assert client.delete("/api/v1/integrations/daymark/projects").status_code == 405
    names = build_default_registry().names()
    assert not any(name.startswith("daymark_") for name in names)


def test_api_daymark_credentials_isolated_between_authenticated_users(
    make_settings, fake_provider
):
    with _app_client(make_settings, fake_provider) as (client_a, app, recorder):
        user_a_id = client_a.get("/api/v1/auth/me").json()["user"]["id"]
        assert user_a_id != "local"
        assert _configure(client_a, TOKEN_A).status_code == 200

        user_b_id = create_user_direct(
            app, email="second@example.com", password=TEST_PASSWORD
        )
        client_b = TestClient(app)
        try:
            login_client_account(
                client_b, email="second@example.com", password=TEST_PASSWORD
            )
            assert client_b.get("/api/v1/auth/me").json()["user"]["id"] == user_b_id

            # B cannot see, validate, or delete A's credential.
            assert _status(client_b).json()["status"] == "not_configured"
            b_validate = _validate(client_b)
            assert b_validate.status_code == 409
            assert b_validate.json()["error"]["code"] == "integration_not_configured"
            assert client_b.delete(
                "/api/v1/integrations/daymark/credentials"
            ).status_code == 204
            assert _status(client_a).json()["status"] == "configured"
            assert recorder.requests == []

            # B's client-supplied owner identifiers cannot target A.
            b_configure = client_b.put(
                f"/api/v1/integrations/daymark/credentials?owner_scope={user_a_id}&user_id={user_a_id}",
                json={"credential": TOKEN_B},
                headers={
                    "X-User-Id": user_a_id,
                    "X-Owner-Scope": user_a_id,
                },
            )
            assert b_configure.status_code == 200
            assert b_configure.json()["status"] == "configured"
            assert recorder.requests == []

            rows = _credential_rows(app)
            assert {(row.owner_scope, row.provider) for row in rows} == {
                (user_a_id, "daymark"),
                (user_b_id, "daymark"),
            }
            cipher = CredentialCipher.from_encoded_key(TEST_KEY)
            rows_by_owner = {row.owner_scope: row for row in rows}
            assert cipher.decrypt(rows_by_owner[user_a_id].encrypted_credential) == TOKEN_A
            assert cipher.decrypt(rows_by_owner[user_b_id].encrypted_credential) == TOKEN_B

            # B validates its own token; A's token is never sent.
            assert _validate(client_b).json()["status"] == "connected"
            assert recorder.requests[-1].headers["Authorization"] == f"Bearer {TOKEN_B}"
            assert recorder.requests[-1].url.params["page"] == "1"

            # Replacing B's credential does not affect A.
            assert _configure(client_b, TOKEN_C).status_code == 200
            rows = _credential_rows(app)
            rows_by_owner = {row.owner_scope: row for row in rows}
            assert cipher.decrypt(rows_by_owner[user_a_id].encrypted_credential) == TOKEN_A
            assert cipher.decrypt(rows_by_owner[user_b_id].encrypted_credential) == TOKEN_C
            assert _status(client_a).json()["status"] == "configured"
            assert _status(client_b).json()["status"] == "configured"

            # Disconnecting B does not delete A's credential.
            assert client_b.delete(
                "/api/v1/integrations/daymark/credentials"
            ).status_code == 204
            rows = _credential_rows(app)
            assert [(row.owner_scope, row.provider) for row in rows] == [
                (user_a_id, "daymark")
            ]
            cipher = CredentialCipher.from_encoded_key(TEST_KEY)
            assert cipher.decrypt(rows[0].encrypted_credential) == TOKEN_A
            assert _status(client_a).json()["status"] == "configured"
            assert _status(client_b).json()["status"] == "not_configured"

            # A can still validate its untouched credential.
            assert _validate(client_a).json()["status"] == "connected"
            assert recorder.requests[-1].headers["Authorization"] == f"Bearer {TOKEN_A}"
        finally:
            client_b.close()


def test_legacy_local_credential_is_preserved_and_not_assigned(make_settings, fake_provider):
    with _app_client(make_settings, fake_provider) as (client, app, _recorder):
        user_id = client.get("/api/v1/auth/me").json()["user"]["id"]
        cipher = CredentialCipher.from_encoded_key(TEST_KEY)
        legacy_ciphertext = cipher.encrypt(TOKEN_B)
        now = utcnow()
        with app.state.db.session() as session:
            session.add(
                IntegrationCredential(
                    id="legacy-local-credential",
                    owner_scope="local",
                    provider="daymark",
                    encrypted_credential=legacy_ciphertext,
                    scopes=["daymark:read"],
                    created_at=now,
                    updated_at=now,
                )
            )
            session.commit()

        status = _status(client).json()
        assert status["status"] == "not_configured"
        assert status["credential_configured"] is False

        assert _configure(client, TOKEN_A).status_code == 200
        assert _validate(client).json()["status"] == "connected"
        assert _status(client).json()["status"] == "connected"
        assert client.delete(
            "/api/v1/integrations/daymark/credentials"
        ).status_code == 204
        assert _status(client).json()["status"] == "not_configured"

        rows = _credential_rows(app)
        legacy_rows = [row for row in rows if row.owner_scope == "local"]
        assert len(legacy_rows) == 1
        assert legacy_rows[0].id == "legacy-local-credential"
        assert legacy_rows[0].encrypted_credential == legacy_ciphertext
        assert legacy_rows[0].owner_scope != user_id
        assert all(row.owner_scope != "local" for row in rows if row.id != legacy_rows[0].id)
