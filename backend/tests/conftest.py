from __future__ import annotations

import json
from collections.abc import AsyncIterator, Sequence
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.errors import ProviderError
from app.main import create_app
from app.providers.base import ChatMessage, ProviderChunk, ProviderHealth, ToolSpec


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
    with TestClient(app) as test_client:
        yield test_client
