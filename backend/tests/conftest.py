from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator, Sequence
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.database import utcnow
from app.errors import ProviderError
from app.main import create_app
from app.models import User
from app.providers.base import ChatMessage, ProviderChunk, ProviderHealth, ToolSpec
from app.security import hash_password

TEST_EMAIL = "owner@example.com"
TEST_PASSWORD = "correct horse battery staple"
TEST_BOOTSTRAP_TOKEN = "test-bootstrap-setup-token"
CSRF_HEADER = "X-CSRF-Token"


def setup_payload(
    *,
    email: str = TEST_EMAIL,
    password: str = TEST_PASSWORD,
    bootstrap_token: str = TEST_BOOTSTRAP_TOKEN,
) -> dict[str, str]:
    return {
        "email": email,
        "password": password,
        "bootstrap_token": bootstrap_token,
    }


def setup_client_account(
    client: TestClient,
    *,
    email: str = TEST_EMAIL,
    password: str = TEST_PASSWORD,
    bootstrap_token: str = TEST_BOOTSTRAP_TOKEN,
) -> dict:
    response = client.post(
        "/api/v1/auth/setup",
        json=setup_payload(
            email=email, password=password, bootstrap_token=bootstrap_token
        ),
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    client.headers[CSRF_HEADER] = payload["csrf_token"]
    return payload


def login_client_account(
    client: TestClient,
    *,
    email: str = TEST_EMAIL,
    password: str = TEST_PASSWORD,
) -> dict:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    payload = response.json()
    client.headers[CSRF_HEADER] = payload["csrf_token"]
    return payload


def create_user_direct(
    app,
    *,
    email: str,
    password: str = TEST_PASSWORD,
    is_active: bool = True,
) -> str:
    now = utcnow()
    user_id = str(uuid.uuid4())
    with app.state.db.session() as session:
        session.add(
            User(
                id=user_id,
                email=email.strip().lower(),
                password_hash=hash_password(password),
                is_active=is_active,
                created_at=now,
                updated_at=now,
            )
        )
        session.commit()
    return user_id


@contextmanager
def authenticated_client(
    app,
    *,
    email: str = TEST_EMAIL,
    password: str = TEST_PASSWORD,
):
    with TestClient(app) as test_client:
        setup_client_account(test_client, email=email, password=password)
        yield test_client


class FakeProvider:
    name = "ollama"

    def __init__(
        self,
        *,
        model: str = "test-model",
        chunks: Sequence[str] = ("Hello", " from", " JARVIS"),
        error: ProviderError | None = None,
        health_status: str = "available",
        health_available: bool = True,
    ) -> None:
        self.model = model
        self.chunks = list(chunks)
        self.error = error
        self.health_status = health_status
        self.health_available = health_available
        self.calls: list[list[ChatMessage]] = []
        self.tool_offers: list[list[ToolSpec]] = []

    async def health(self) -> ProviderHealth:
        return ProviderHealth(
            name=self.name,
            model=self.model,
            base_url="http://127.0.0.1:11434",
            available=self.health_available,
            status=self.health_status,
            message="Ollama is ready." if self.health_available else "Ollama is unavailable.",
        )

    async def stream_chat(self, messages: Sequence[ChatMessage]) -> AsyncIterator[str]:
        self.calls.append(list(messages))
        if self.error is not None:
            raise self.error
        for chunk in self.chunks:
            yield chunk

    async def stream_with_tools(
        self, messages: Sequence[ChatMessage], tools: Sequence[ToolSpec]
    ) -> AsyncIterator[ProviderChunk]:
        self.calls.append(list(messages))
        self.tool_offers.append(list(tools))
        if self.error is not None:
            raise self.error
        for chunk in self.chunks:
            if chunk:
                yield ProviderChunk(content=chunk)
        yield ProviderChunk(done=True)


def parse_sse(body: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in body.replace("\r\n", "\n").strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = "message"
        data_lines: list[str] = []
        for line in block.splitlines():
            if line.startswith("event:"):
                event_name = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data_lines.append(line.split(":", 1)[1].strip())
        if data_lines:
            events.append((event_name, json.loads("\n".join(data_lines))))
    return events


@pytest.fixture()
def make_settings(tmp_path: Path):
    def _make() -> Settings:
        return Settings(
            database_url=f"sqlite:///{tmp_path / 'test.db'}",
            ollama_model="test-model",
            ollama_base_url="http://127.0.0.1:11434",
            cors_origins="http://localhost:5173",
            bootstrap_token=TEST_BOOTSTRAP_TOKEN,
        )

    return _make


@pytest.fixture()
def fake_provider() -> FakeProvider:
    return FakeProvider()


@pytest.fixture()
def fake_provider_factory():
    def _make(**kwargs) -> FakeProvider:
        return FakeProvider(**kwargs)

    return _make


@pytest.fixture()
def client(make_settings, fake_provider):
    app = create_app(settings=make_settings(), provider=fake_provider)
    with authenticated_client(app) as test_client:
        yield test_client
