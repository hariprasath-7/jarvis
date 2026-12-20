from __future__ import annotations

import base64
import hashlib
import logging
import uuid
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.config import Settings
from app.database import Database, utcnow
from app.errors import AppError
from app.integrations.credentials.crypto import CredentialCipher
from app.main import create_app
from app.models import Conversation, IntegrationCredential, User, UserSession
from app.security import SESSION_COOKIE_NAME, hash_password, verify_password
from app.services.auth import AuthService

from .conftest import (
    CSRF_HEADER,
    TEST_BOOTSTRAP_TOKEN,
    TEST_EMAIL,
    TEST_PASSWORD,
    create_user_direct,
    login_client_account,
    setup_client_account,
    setup_payload,
)

TEST_DAYMARK_CREDENTIAL = (
    "dmi_" + base64.urlsafe_b64encode(bytes(range(32))).rstrip(b"=").decode("ascii")
)


def _make_app(make_settings, fake_provider, *, env: str = "development", **updates):
    settings: Settings = make_settings()
    settings.env = env
    for key, value in updates.items():
        setattr(settings, key, value)
    return create_app(settings=settings, provider=fake_provider)


def _users(app) -> list[User]:
    with app.state.db.session() as session:
        return list(session.scalars(select(User)).all())


def _sessions(app) -> list[UserSession]:
    with app.state.db.session() as session:
        return list(session.scalars(select(UserSession)).all())


def _raw_cookie(client: TestClient) -> str:
    token = client.cookies.get(SESSION_COOKIE_NAME)
    assert token
    return token


def test_setup_status_initial_setup_and_normalized_email(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        status_before = client.get("/api/v1/auth/setup-status")
        response = client.post(
            "/api/v1/auth/setup",
            json=setup_payload(email="  Owner@Example.COM  "),
        )
        status_after = client.get("/api/v1/auth/setup-status")
        me = client.get("/api/v1/auth/me")
        set_cookie = response.headers.get("set-cookie", "")
        raw_token = _raw_cookie(client)
        sessions = _sessions(app)
        users = _users(app)

    assert status_before.status_code == 200
    assert status_before.json() == {"setup_required": True}
    assert response.status_code == 201
    payload = response.json()
    assert payload["user"]["email"] == "owner@example.com"
    assert uuid.UUID(payload["user"]["id"])
    assert payload["csrf_token"]
    assert "password" not in payload["user"]
    assert "password_hash" not in response.text
    assert "argon2" not in response.text
    assert raw_token not in response.text
    assert "jarvis_session=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie
    assert "Path=/api" in set_cookie
    assert "Secure" not in set_cookie
    assert status_after.json() == {"setup_required": False}
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "owner@example.com"
    assert me.json()["csrf_token"] == payload["csrf_token"]
    assert "password_hash" not in me.text

    assert len(users) == 1
    user = users[0]
    assert user.email == "owner@example.com"
    assert user.password_hash.startswith("$argon2id$")
    assert TEST_PASSWORD not in user.password_hash
    assert verify_password(TEST_PASSWORD, user.password_hash) is True
    assert len(sessions) == 1
    assert sessions[0].token_hash != raw_token
    assert sessions[0].token_hash == hashlib.sha256(raw_token.encode()).hexdigest()
    assert len(sessions[0].token_hash) == 64
    assert sessions[0].csrf_token == payload["csrf_token"]
    assert sessions[0].revoked_at is None
    assert sessions[0].expires_at is not None


def test_second_setup_is_rejected_after_initial_account(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        setup_client_account(client)
        first_users = _users(app)
        second = client.post(
            "/api/v1/auth/setup",
            json=setup_payload(email="second@example.com", password="another long password phrase"),
        )
        users = _users(app)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "setup_already_completed"
    assert len(users) == 1
    assert users[0].id == first_users[0].id


def test_concurrent_setup_creates_exactly_one_account(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'concurrent.db'}",
        bootstrap_token=TEST_BOOTSTRAP_TOKEN,
    )
    db = Database(settings.database_url)
    db.create_schema()

    def attempt(index: int) -> str:
        try:
            with db.session() as session:
                AuthService(session, settings).create_initial_account(
                    f"user{index}@example.com", TEST_PASSWORD
                )
            return "created"
        except AppError as exc:
            return exc.code

    try:
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(attempt, range(6)))
        with db.session() as session:
            user_count = session.scalar(select(func.count()).select_from(User))
            session_count = session.scalar(select(func.count()).select_from(UserSession))
    finally:
        db.dispose()

    assert results.count("created") == 1
    assert results.count("setup_already_completed") == 5
    assert user_count == 1
    assert session_count == 1


def test_setup_input_validation_does_not_echo_password(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    secret = "too-short"
    with TestClient(app) as client:
        bad_email = client.post(
            "/api/v1/auth/setup",
            json=setup_payload(email="not-an-email"),
        )
        short_password = client.post(
            "/api/v1/auth/setup",
            json=setup_payload(password=secret),
        )
        extra_field = client.post(
            "/api/v1/auth/setup",
            json={**setup_payload(), "role": "admin"},
        )
        status_payload = client.get("/api/v1/auth/setup-status").json()
        users = _users(app)

    assert bad_email.status_code == 422
    assert short_password.status_code == 422
    assert secret not in short_password.text
    assert extra_field.status_code == 422
    assert status_payload["setup_required"] is True
    assert users == []


def test_passwords_use_unique_argon2id_salts():
    first = hash_password(TEST_PASSWORD)
    second = hash_password(TEST_PASSWORD)
    assert first != second
    assert first.startswith("$argon2id$")
    assert second.startswith("$argon2id$")
    assert TEST_PASSWORD not in first
    assert verify_password(TEST_PASSWORD, first)
    assert verify_password(TEST_PASSWORD, second)
    assert not verify_password("wrong password entirely", first)
    assert not verify_password(TEST_PASSWORD, "not-a-hash")


def test_login_success_and_generic_failure_responses(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as setup_client:
        setup_client_account(setup_client)
        raw_initial_cookie = _raw_cookie(setup_client)
        assert raw_initial_cookie

    with TestClient(app) as client:
        unknown = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": TEST_PASSWORD},
        )
        wrong = client.post(
            "/api/v1/auth/login",
            json={"email": TEST_EMAIL, "password": "wrong password value"},
        )
        assert unknown.status_code == 401
        assert wrong.status_code == 401
        assert unknown.json() == wrong.json()
        assert unknown.json()["error"]["code"] == "invalid_credentials"
        assert unknown.json()["error"]["message"] == "Invalid email or password."
        assert raw_initial_cookie not in unknown.text

        # Disabled accounts receive the same generic failure.
        with app.state.db.session() as session:
            user = session.scalars(select(User)).one()
            user.is_active = False
            session.commit()
        disabled = client.post(
            "/api/v1/auth/login",
            json={"email": TEST_EMAIL, "password": TEST_PASSWORD},
        )
        assert disabled.status_code == 401
        assert disabled.json() == unknown.json()
        with app.state.db.session() as session:
            user = session.scalars(select(User)).one()
            user.is_active = True
            session.commit()

        login = client.post(
            "/api/v1/auth/login",
            json={"email": "  OWNER@example.COM ", "password": TEST_PASSWORD},
        )
        assert login.status_code == 200
        payload = login.json()
        assert payload["user"]["email"] == TEST_EMAIL
        assert payload["csrf_token"]
        assert "password" not in payload["user"]
        assert "argon2" not in login.text
        assert _raw_cookie(client) not in login.text
        assert "HttpOnly" in login.headers.get("set-cookie", "")

    with app.state.db.session() as session:
        user = session.scalars(select(User)).one()
        assert user.last_login_at is not None
        assert session.scalar(select(func.count()).select_from(UserSession)) == 2


def test_login_and_setup_reject_untrusted_origins(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        evil_setup = client.post(
            "/api/v1/auth/setup",
            json=setup_payload(),
            headers={"Origin": "https://evil.example"},
        )
        assert evil_setup.status_code == 403
        assert evil_setup.json()["error"]["code"] == "csrf_failed"
        assert _users(app) == []

        cross_site = client.post(
            "/api/v1/auth/setup",
            json=setup_payload(),
            headers={"Sec-Fetch-Site": "cross-site"},
        )
        assert cross_site.status_code == 403
        assert _users(app) == []

        allowed_setup = client.post(
            "/api/v1/auth/setup",
            json=setup_payload(),
            headers={"Origin": "http://localhost:5173"},
        )
        assert allowed_setup.status_code == 201

        evil_login = client.post(
            "/api/v1/auth/login",
            json=setup_payload(),
            headers={"Origin": "https://evil.example"},
        )
        assert evil_login.status_code == 403
        assert evil_login.json()["error"]["code"] == "csrf_failed"


def test_session_restoration_and_invalid_cookie(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        setup = setup_client_account(client)
        raw_token = _raw_cookie(client)
        me = client.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["csrf_token"] == setup["csrf_token"]
        assert me.json()["user"]["id"] == setup["user"]["id"]
    with TestClient(app) as restored:
        restored.cookies.set(SESSION_COOKIE_NAME, raw_token)
        me = restored.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["user"]["email"] == TEST_EMAIL
        conversations = restored.get("/api/v1/conversations")
        assert conversations.status_code == 200
    with TestClient(app) as invalid:
        assert invalid.get("/api/v1/auth/me").status_code == 401
        invalid.cookies.set(SESSION_COOKIE_NAME, "not-a-real-session-token")
        response = invalid.get("/api/v1/auth/me")
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"


def test_expired_session_is_rejected_server_side(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        setup_client_account(client)
        raw_token = _raw_cookie(client)
        with app.state.db.session() as session:
            row = session.scalars(select(UserSession)).one()
            row.expires_at = utcnow().replace(year=utcnow().year - 1)
            session.commit()
        assert client.get("/api/v1/auth/me").status_code == 401
        assert client.get("/api/v1/conversations").status_code == 401
        assert (
            client.post("/api/v1/auth/refresh", headers={CSRF_HEADER: "x"}).status_code == 401
        )
    with TestClient(app) as restored:
        restored.cookies.set(SESSION_COOKIE_NAME, raw_token)
        assert restored.get("/api/v1/auth/me").status_code == 401


def test_logout_revokes_session_and_clears_cookie(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        setup = setup_client_account(client)
        raw_token = _raw_cookie(client)
        saved_csrf = client.headers.get(CSRF_HEADER)
        assert saved_csrf

        del client.headers[CSRF_HEADER]
        no_csrf = client.post("/api/v1/auth/logout")
        assert no_csrf.status_code == 403
        assert no_csrf.json()["error"]["code"] == "csrf_failed"
        assert client.get("/api/v1/auth/me").status_code == 200

        wrong_csrf = client.post("/api/v1/auth/logout", headers={CSRF_HEADER: "wrong"})
        assert wrong_csrf.status_code == 403
        client.headers[CSRF_HEADER] = saved_csrf

        logout = client.post("/api/v1/auth/logout")
        assert logout.status_code == 204
        set_cookie = logout.headers.get("set-cookie", "")
        assert "jarvis_session=" in set_cookie
        assert "Max-Age=0" in set_cookie or "expires=" in set_cookie.lower()
        assert client.get("/api/v1/auth/me").status_code == 401

    with app.state.db.session() as session:
        row = session.scalars(select(UserSession)).one()
        assert row.revoked_at is not None
        assert row.csrf_token == setup["csrf_token"]

    with TestClient(app) as reused:
        reused.cookies.set(SESSION_COOKIE_NAME, raw_token)
        assert reused.get("/api/v1/auth/me").status_code == 401
        assert reused.get("/api/v1/conversations").status_code == 401


def test_refresh_rotates_session_token_and_csrf(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        setup = setup_client_account(client)
        old_token = _raw_cookie(client)
        old_csrf = client.headers[CSRF_HEADER]
        old_session_id = _sessions(app)[0].id

        del client.headers[CSRF_HEADER]
        assert client.post("/api/v1/auth/refresh").status_code == 403
        bad_refresh = client.post(
            "/api/v1/auth/refresh", headers={CSRF_HEADER: "wrong"}
        )
        assert bad_refresh.status_code == 403
        assert _raw_cookie(client) == old_token
        client.headers[CSRF_HEADER] = old_csrf

        refreshed = client.post("/api/v1/auth/refresh")
        assert refreshed.status_code == 200
        payload = refreshed.json()
        new_token = _raw_cookie(client)
        assert new_token != old_token
        assert payload["csrf_token"] != old_csrf
        assert payload["csrf_token"] != setup["csrf_token"]
        assert new_token not in refreshed.text
        assert "password" not in payload["user"]
        client.headers[CSRF_HEADER] = payload["csrf_token"]

        me = client.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["csrf_token"] == payload["csrf_token"]

        # Old CSRF token is no longer valid even with the new cookie.
        stale_csrf = client.post(
            "/api/v1/conversations", json={"title": "stale"}, headers={CSRF_HEADER: old_csrf}
        )
        assert stale_csrf.status_code == 403
        created = client.post("/api/v1/conversations", json={"title": "fresh"})
        assert created.status_code == 201

    sessions = _sessions(app)
    assert len(sessions) == 1
    assert sessions[0].id == old_session_id
    assert sessions[0].token_hash == hashlib.sha256(new_token.encode()).hexdigest()
    assert sessions[0].token_hash != hashlib.sha256(old_token.encode()).hexdigest()

    with TestClient(app) as old_client:
        old_client.cookies.set(SESSION_COOKIE_NAME, old_token)
        assert old_client.get("/api/v1/auth/me").status_code == 401
    with TestClient(app) as new_client:
        new_client.cookies.set(SESSION_COOKIE_NAME, new_token)
        assert new_client.get("/api/v1/auth/me").status_code == 200


def test_disabled_account_cannot_use_existing_session_or_refresh(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        setup_client_account(client)
        with app.state.db.session() as session:
            user = session.scalars(select(User)).one()
            user.is_active = False
            session.commit()
        assert client.get("/api/v1/auth/me").status_code == 401
        assert client.get("/api/v1/conversations").status_code == 401
        assert client.post("/api/v1/auth/refresh").status_code == 401
        assert client.get("/api/v1/integrations/daymark/status").status_code == 401


def test_protected_mutations_require_valid_csrf_token(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        setup_client_account(client)
        valid_csrf = client.headers[CSRF_HEADER]
        conversation = client.post("/api/v1/conversations", json={"title": "CSRF test"})
        assert conversation.status_code == 201
        conversation_id = conversation.json()["id"]

        cases = [
            ("POST", "/api/v1/conversations", {"json": {"title": "nope"}}),
            ("DELETE", f"/api/v1/conversations/{conversation_id}", {}),
            ("DELETE", f"/api/v1/conversations/{conversation_id}/messages", {}),
            (
                "POST",
                f"/api/v1/conversations/{conversation_id}/messages",
                {"json": {"content": "hello"}},
            ),
            (
                "PUT",
                "/api/v1/integrations/daymark/credentials",
                {"json": {"credential": TEST_DAYMARK_CREDENTIAL}},
            ),
            ("POST", "/api/v1/integrations/daymark/validate", {}),
            ("DELETE", "/api/v1/integrations/daymark/credentials", {}),
            ("POST", "/api/v1/auth/refresh", {}),
            ("POST", "/api/v1/auth/logout", {}),
        ]
        del client.headers[CSRF_HEADER]
        for method, path, kwargs in cases:
            missing = client.request(method, path, **kwargs)
            assert missing.status_code == 403, (method, path, missing.text)
            assert missing.json()["error"]["code"] == "csrf_failed"
            invalid = client.request(method, path, headers={CSRF_HEADER: "wrong-token"}, **kwargs)
            assert invalid.status_code == 403, (method, path)
            assert invalid.json()["error"]["code"] == "csrf_failed"
            separator = "&" if "?" in path else "?"
            query_only = client.request(
                method, f"{path}{separator}csrf_token={quote(valid_csrf)}", **kwargs
            )
            assert query_only.status_code == 403, (method, path)
            assert query_only.json()["error"]["code"] == "csrf_failed"

        # CSRF token from a different session (a second login) is rejected.
        second_login = client.post(
            "/api/v1/auth/login",
            json={"email": TEST_EMAIL, "password": TEST_PASSWORD},
        )
        assert second_login.status_code == 200
        second_csrf = second_login.json()["csrf_token"]
        assert second_csrf != valid_csrf
        cross_session = client.post(
            "/api/v1/conversations",
            json={"title": "cross"},
            headers={CSRF_HEADER: valid_csrf},
        )
        assert cross_session.status_code == 403
        client.headers[CSRF_HEADER] = second_csrf
        assert client.post("/api/v1/conversations", json={"title": "ok"}).status_code == 201

        # Read-only authenticated GET endpoints do not require a CSRF header.
        del client.headers[CSRF_HEADER]
        assert client.get("/api/v1/conversations").status_code == 200
        assert client.get(f"/api/v1/conversations/{conversation_id}").status_code == 200
        assert client.get(
            f"/api/v1/conversations/{conversation_id}/tool-executions"
        ).status_code == 200
        assert client.get("/api/v1/integrations/daymark/status").status_code == 200
        assert client.get("/api/v1/providers").status_code == 200
        assert client.get("/api/v1/auth/me").status_code == 200


def test_valid_csrf_allows_daymark_mutations_to_reach_service(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        setup_client_account(client)
        configure = client.put(
            "/api/v1/integrations/daymark/credentials",
            json={"credential": TEST_DAYMARK_CREDENTIAL},
        )
        assert configure.status_code == 503  # reached service; encryption key is unset
        assert configure.json()["error"]["code"] == "integration_configuration_error"
        validate = client.post("/api/v1/integrations/daymark/validate")
        assert validate.status_code == 409
        assert validate.json()["error"]["code"] == "integration_not_configured"
        disconnect = client.delete("/api/v1/integrations/daymark/credentials")
        assert disconnect.status_code == 204


def test_unauthenticated_private_routes_rejected_and_public_routes_allowed(
    make_settings, fake_provider
):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        assert client.get("/api/v1/health").status_code == 200
        setup_status = client.get("/api/v1/auth/setup-status")
        assert setup_status.status_code == 200
        assert setup_status.json()["setup_required"] is True

        protected_gets = [
            "/api/v1/providers",
            "/api/v1/conversations",
            "/api/v1/conversations/some-id",
            "/api/v1/conversations/some-id/tool-executions",
            "/api/v1/integrations/daymark/status",
            "/api/v1/auth/me",
        ]
        for path in protected_gets:
            response = client.get(path)
            assert response.status_code == 401, path
            assert response.json()["error"]["code"] == "unauthorized"

        protected_mutations = [
            ("POST", "/api/v1/conversations", {"json": {"title": "nope"}}),
            ("DELETE", "/api/v1/conversations/some-id", {}),
            ("DELETE", "/api/v1/conversations/some-id/messages", {}),
            (
                "POST",
                "/api/v1/conversations/some-id/messages",
                {"json": {"content": "hello"}},
            ),
            (
                "PUT",
                "/api/v1/integrations/daymark/credentials",
                {"json": {"credential": TEST_DAYMARK_CREDENTIAL}},
            ),
            ("POST", "/api/v1/integrations/daymark/validate", {}),
            ("DELETE", "/api/v1/integrations/daymark/credentials", {}),
            ("POST", "/api/v1/auth/refresh", {}),
            ("POST", "/api/v1/auth/logout", {}),
        ]
        for method, path, kwargs in protected_mutations:
            response = client.request(method, path, **kwargs)
            assert response.status_code == 401, (method, path)
            assert response.json()["error"]["code"] == "unauthorized"

        # Login remains public and returns the generic auth failure for unknown users.
        login = client.post(
            "/api/v1/auth/login",
            json={"email": TEST_EMAIL, "password": TEST_PASSWORD},
        )
        assert login.status_code == 401
        assert login.json()["error"]["code"] == "invalid_credentials"


def test_cross_user_conversation_isolation(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as user_a:
        setup_client_account(user_a, email="alice@example.com", password=TEST_PASSWORD)
        created = user_a.post("/api/v1/conversations", json={"title": "Alice private"})
        assert created.status_code == 201
        conversation_id = created.json()["id"]
        alice_id = user_a.get("/api/v1/auth/me").json()["user"]["id"]

    bob_id = create_user_direct(app, email="bob@example.com", password=TEST_PASSWORD)
    with TestClient(app) as user_b:
        login_client_account(user_b, email="bob@example.com", password=TEST_PASSWORD)
        assert user_b.get("/api/v1/conversations").json() == []
        assert user_b.get(f"/api/v1/conversations/{conversation_id}").status_code == 404
        assert user_b.get(
            f"/api/v1/conversations/{conversation_id}/tool-executions"
        ).status_code == 404
        assert user_b.delete(f"/api/v1/conversations/{conversation_id}").status_code == 404
        assert user_b.delete(
            f"/api/v1/conversations/{conversation_id}/messages"
        ).status_code == 404
        post = user_b.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"content": "Intrusion"},
        )
        assert post.status_code == 404
        with app.state.db.session() as session:
            rows = list(session.scalars(select(Conversation)).all())
        assert len(rows) == 1
        assert rows[0].owner_scope == alice_id
        assert rows[0].owner_scope != bob_id
        assert rows[0].title == "Alice private"

    with app.state.db.session() as session:
        conversation = session.scalars(select(Conversation)).one()
        assert conversation.owner_scope == alice_id


def test_duplicate_normalized_email_constraint_is_enforced(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    create_user_direct(app, email="duplicate@example.com")
    with pytest.raises(IntegrityError):
        create_user_direct(app, email="DUPLICATE@EXAMPLE.COM")


def test_cookie_secure_flag_production_and_development(make_settings, fake_provider):
    production_app = _make_app(make_settings, fake_provider, env="production")
    with TestClient(production_app) as client:
        setup = client.post("/api/v1/auth/setup", json=setup_payload())
        assert setup.status_code == 201
        cookie = setup.headers.get("set-cookie", "")
        assert "Secure" in cookie
        assert "HttpOnly" in cookie
        assert "SameSite=lax" in cookie

    fresh_path = make_settings().database_url.replace("test.db", "dev-secure.db")
    dev_secure = Settings(
        database_url=fresh_path,
        ollama_model="test-model",
        ollama_base_url="http://127.0.0.1:11434",
        cors_origins="http://localhost:5173",
        session_cookie_secure=True,
        bootstrap_token=TEST_BOOTSTRAP_TOKEN,
    )
    dev_secure_app = create_app(settings=dev_secure, provider=fake_provider)
    with TestClient(dev_secure_app) as client:
        setup = client.post("/api/v1/auth/setup", json=setup_payload())
        assert setup.status_code == 201
        assert "Secure" in setup.headers.get("set-cookie", "")


def test_cors_is_credentialed_and_explicit(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        preflight = client.options(
            "/api/v1/conversations",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type, X-CSRF-Token",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers.get("access-control-allow-origin") == "http://localhost:5173"
        assert preflight.headers.get("access-control-allow-credentials") == "true"
        assert "x-csrf-token" in preflight.headers.get("access-control-allow-headers", "").lower()

    wildcard_settings = make_settings()
    wildcard_settings.cors_origins = "*"
    with pytest.raises(ValueError):
        create_app(settings=wildcard_settings, provider=fake_provider)


def test_legacy_local_data_is_atomically_migrated_to_initial_owner(tmp_path, fake_provider):
    db_path = tmp_path / "legacy.db"
    encryption_key = base64.urlsafe_b64encode(b"k" * 32).rstrip(b"=").decode("ascii")
    cipher = CredentialCipher.from_encoded_key(encryption_key)
    encrypted_legacy = cipher.encrypt(TEST_DAYMARK_CREDENTIAL)
    legacy_db = Database(f"sqlite:///{db_path}")
    legacy_db.create_schema()
    with legacy_db.engine.begin() as conn:
        conn.exec_driver_sql("DROP TABLE user_sessions")
        conn.exec_driver_sql("DROP TABLE users")
        conn.exec_driver_sql(
            "INSERT INTO conversations (id, owner_scope, title, created_at, updated_at) "
            "VALUES ('legacy-conv', 'local', 'Legacy chat', '2026-12-01 10:00:00', "
            "'2026-12-01 10:00:00')"
        )
        conn.exec_driver_sql(
            "INSERT INTO integration_credentials (id, owner_scope, provider, "
            "encrypted_credential, scopes, created_at, updated_at) VALUES "
            "('legacy-cred', 'local', 'daymark', ?, '[\"daymark:read\"]', "
            "'2026-12-01 10:00:00', '2026-12-01 10:00:00')",
            (encrypted_legacy,),
        )
    legacy_db.dispose()

    settings = Settings(
        database_url=f"sqlite:///{db_path}",
        ollama_model="test-model",
        ollama_base_url="http://127.0.0.1:11434",
        cors_origins="http://localhost:5173",
        bootstrap_token=TEST_BOOTSTRAP_TOKEN,
        daymark_credential_encryption_key=encryption_key,
    )
    app = create_app(settings=settings, provider=fake_provider)
    with TestClient(app) as client:
        assert client.get("/api/v1/auth/setup-status").json() == {"setup_required": True}
        setup = client.post("/api/v1/auth/setup", json=setup_payload())
        assert setup.status_code == 201
        user_id = setup.json()["user"]["id"]
        client.headers[CSRF_HEADER] = setup.json()["csrf_token"]

        conversations = client.get("/api/v1/conversations").json()
        assert [item["id"] for item in conversations] == ["legacy-conv"]
        status = client.get("/api/v1/integrations/daymark/status").json()
        assert status["status"] == "configured"
        assert status["credential_configured"] is True
        assert TEST_DAYMARK_CREDENTIAL not in str(status)

    with app.state.db.session() as session:
        migrated_conversation = session.get(Conversation, "legacy-conv")
        migrated_credential = session.get(IntegrationCredential, "legacy-cred")
        assert migrated_conversation is not None
        assert migrated_conversation.owner_scope == user_id
        assert migrated_conversation.title == "Legacy chat"
        assert migrated_credential is not None
        assert migrated_credential.owner_scope == user_id
        assert migrated_credential.encrypted_credential == encrypted_legacy
        assert cipher.decrypt(migrated_credential.encrypted_credential) == TEST_DAYMARK_CREDENTIAL

        # Migration helper is idempotent and leaves already-migrated data untouched.
        counts = AuthService(session, settings).migrate_legacy_owner_scope(user_id)
        assert all(value == 0 for value in counts.values())
        assert session.get(IntegrationCredential, "legacy-cred").owner_scope == user_id

    with TestClient(app) as second_client:
        second_setup = second_client.post(
            "/api/v1/auth/setup", json=setup_payload(email="other@example.com")
        )
        assert second_setup.status_code == 409
        assert second_setup.json()["error"]["code"] == "setup_already_completed"

def test_password_and_session_tokens_are_not_logged(
    make_settings, fake_provider, caplog
):
    app = _make_app(make_settings, fake_provider)
    with caplog.at_level(logging.DEBUG):
        with TestClient(app) as client:
            setup = setup_client_account(client)
            raw_token = _raw_cookie(client)
            csrf = setup["csrf_token"]
            client.post("/api/v1/auth/logout")
    assert TEST_PASSWORD not in caplog.text
    assert raw_token not in caplog.text
    assert csrf not in caplog.text


def test_session_cookie_lifetime_is_configurable(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider, session_lifetime_seconds=3600)
    with TestClient(app) as client:
        setup = client.post("/api/v1/auth/setup", json=setup_payload())
        assert setup.status_code == 201
        assert "Max-Age=3600" in setup.headers.get("set-cookie", "")
        session_row = _sessions(app)[0]
        lifetime = (session_row.expires_at - session_row.created_at).total_seconds()
        assert 3599 <= lifetime <= 3601


def test_bootstrap_requires_configured_constant_time_token(make_settings, fake_provider):
    unconfigured = _make_app(make_settings, fake_provider, bootstrap_token="")
    with TestClient(unconfigured) as client:
        response = client.post("/api/v1/auth/setup", json=setup_payload())
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "bootstrap_not_configured"
        assert _users(unconfigured) == []

    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        before = client.get("/api/v1/auth/setup-status").json()
        assert before == {"setup_required": True}
        wrong = client.post(
            "/api/v1/auth/setup",
            json=setup_payload(bootstrap_token="wrong-bootstrap-token"),
        )
        assert wrong.status_code == 403
        assert wrong.json()["error"]["code"] == "invalid_bootstrap_token"
        assert _users(app) == []
        assert "wrong-bootstrap-token" not in wrong.text
        assert TEST_BOOTSTRAP_TOKEN not in wrong.text

        missing = client.post(
            "/api/v1/auth/setup",
            json={"email": TEST_EMAIL, "password": TEST_PASSWORD},
        )
        assert missing.status_code == 422
        assert _users(app) == []

        ok = client.post("/api/v1/auth/setup", json=setup_payload())
        assert ok.status_code == 201
        assert TEST_BOOTSTRAP_TOKEN not in ok.text
        assert "password" not in ok.json()
        assert len(_users(app)) == 1
        follow_up = client.post(
            "/api/v1/auth/setup", json=setup_payload(email="second@example.com")
        )
        assert follow_up.status_code == 409


def test_registration_endpoint_is_not_exposed(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider)
    with TestClient(app) as client:
        for path in (
            "/api/v1/auth/register",
            "/api/v1/auth/registration",
            "/api/v1/register",
        ):
            response = client.post(
                path,
                json={"email": "new@example.com", "password": TEST_PASSWORD},
            )
            assert response.status_code == 404
        assert _users(app) == []


def test_login_rate_limit_blocks_after_configured_attempts(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider, auth_login_rate_limit=2)
    with TestClient(app) as setup_client:
        setup_client_account(setup_client)
    with TestClient(app) as client:
        first = client.post(
            "/api/v1/auth/login",
            json={"email": TEST_EMAIL, "password": "wrong password one"},
        )
        second = client.post(
            "/api/v1/auth/login",
            json={"email": TEST_EMAIL, "password": "wrong password two"},
        )
        assert first.status_code == 401
        assert second.status_code == 401
        limited = client.post(
            "/api/v1/auth/login",
            json={"email": TEST_EMAIL, "password": TEST_PASSWORD},
        )
        assert limited.status_code == 429
        payload = limited.json()
        assert payload["error"]["code"] == "rate_limited"
        assert payload["error"]["details"]["retry_after_seconds"] >= 1
        assert int(limited.headers["Retry-After"]) >= 1
        assert TEST_PASSWORD not in limited.text

    # A fresh app has a fresh in-process limiter (same database, existing user).
    fresh_app = _make_app(make_settings, fake_provider, auth_login_rate_limit=2)
    with TestClient(fresh_app) as client:
        assert client.post(
            "/api/v1/auth/login",
            json={"email": TEST_EMAIL, "password": TEST_PASSWORD},
        ).status_code == 200


def test_login_success_resets_failure_counter(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider, auth_login_rate_limit=2)
    with TestClient(app) as setup_client:
        setup_client_account(setup_client)
    with TestClient(app) as client:
        assert client.post(
            "/api/v1/auth/login",
            json={"email": TEST_EMAIL, "password": "wrong password"},
        ).status_code == 401
        assert client.post(
            "/api/v1/auth/login",
            json={"email": TEST_EMAIL, "password": TEST_PASSWORD},
        ).status_code == 200
        assert client.post(
            "/api/v1/auth/login",
            json={"email": TEST_EMAIL, "password": "wrong again"},
        ).status_code == 401


def test_setup_attempts_are_rate_limited(make_settings, fake_provider):
    app = _make_app(make_settings, fake_provider, auth_setup_rate_limit=2)
    with TestClient(app) as client:
        first = client.post(
            "/api/v1/auth/setup",
            json=setup_payload(bootstrap_token="wrong-one"),
        )
        second = client.post(
            "/api/v1/auth/setup",
            json=setup_payload(bootstrap_token="wrong-two"),
        )
        assert first.status_code == 403
        assert second.status_code == 403
        limited = client.post("/api/v1/auth/setup", json=setup_payload())
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "rate_limited"
        assert int(limited.headers["Retry-After"]) >= 1
        assert _users(app) == []
