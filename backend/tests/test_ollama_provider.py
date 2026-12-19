from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from app.errors import (
    ProviderConfigurationError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.providers.base import (
    ChatMessage,
    ProviderChunk,
    ProviderHealth,
    ProviderToolCall,
    ToolSpec,
)
from app.providers.ollama import OllamaProvider


def _run(coro):
    return asyncio.run(coro)


def test_health_available_and_missing_model():
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(
            200,
            json={"models": [{"name": "qwen2.5:1.5b"}, {"name": "other:latest"}]},
        )

    provider = OllamaProvider(
        "http://127.0.0.1:11434",
        "qwen2.5:1.5b",
        transport=httpx.MockTransport(handler),
    )
    health = _run(provider.health())
    assert isinstance(health, ProviderHealth)
    assert health.available is True
    assert health.status == "available"
    assert seen == ["http://127.0.0.1:11434/api/tags"]

    missing = OllamaProvider(
        "http://127.0.0.1:11434",
        "not-installed:1b",
        transport=httpx.MockTransport(handler),
    )
    missing_health = _run(missing.health())
    assert missing_health.available is False
    assert missing_health.status == "missing_model"
    assert "not-installed:1b" in missing_health.message


def test_health_misconfigured_and_unavailable():
    misconfigured = OllamaProvider("http://127.0.0.1:11434", "")
    status = _run(misconfigured.health())
    assert status.available is False
    assert status.status == "misconfigured"

    def failing(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    provider = OllamaProvider(
        "http://127.0.0.1:11434",
        "qwen2.5:1.5b",
        transport=httpx.MockTransport(failing),
    )
    unavailable = _run(provider.health())
    assert unavailable.available is False
    assert unavailable.status == "unavailable"


def test_stream_chat_payload_and_deltas():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content.decode("utf-8"))
        lines = [
            json.dumps({"message": {"role": "assistant", "content": "Hello"}, "done": False}),
            json.dumps({"message": {"role": "assistant", "content": " world"}, "done": False}),
            json.dumps({"message": {"role": "assistant", "content": ""}, "done": True}),
        ]
        return httpx.Response(200, content="\n".join(lines).encode("utf-8"))

    provider = OllamaProvider(
        "http://127.0.0.1:11434/",
        "qwen2.5:1.5b",
        transport=httpx.MockTransport(handler),
    )
    messages = [
        ChatMessage(role="user", content="First"),
        ChatMessage(role="assistant", content="Reply"),
        ChatMessage(role="user", content="Second"),
    ]
    chunks = []

    async def collect():
        async for chunk in provider.stream_chat(messages):
            chunks.append(chunk)

    _run(collect())
    assert chunks == ["Hello", " world"]
    assert captured["url"] == "http://127.0.0.1:11434/api/chat"
    assert captured["body"] == {
        "model": "qwen2.5:1.5b",
        "messages": [
            {"role": "user", "content": "First"},
            {"role": "assistant", "content": "Reply"},
            {"role": "user", "content": "Second"},
        ],
        "stream": True,
    }


def test_stream_chat_error_mappings():
    def not_found(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "model not found"})

    provider = OllamaProvider(
        "http://127.0.0.1:11434",
        "missing",
        transport=httpx.MockTransport(not_found),
    )

    async def consume(instance: OllamaProvider):
        async for _ in instance.stream_chat([ChatMessage(role="user", content="hi")]):
            pass

    with pytest.raises(ProviderConfigurationError):
        _run(consume(provider))

    def server_error(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "boom"})

    with pytest.raises(ProviderUnavailableError):
        _run(
            consume(
                OllamaProvider(
                    "http://127.0.0.1:11434",
                    "model",
                    transport=httpx.MockTransport(server_error),
                )
            )
        )

    def connect_error(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(ProviderUnavailableError):
        _run(
            consume(
                OllamaProvider(
                    "http://127.0.0.1:11434",
                    "model",
                    transport=httpx.MockTransport(connect_error),
                )
            )
        )

    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    with pytest.raises(ProviderTimeoutError):
        _run(
            consume(
                OllamaProvider(
                    "http://127.0.0.1:11434",
                    "model",
                    transport=httpx.MockTransport(timeout),
                )
            )
        )

    def invalid_stream(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not-json\n")

    with pytest.raises(ProviderUnavailableError):
        _run(
            consume(
                OllamaProvider(
                    "http://127.0.0.1:11434",
                    "model",
                    transport=httpx.MockTransport(invalid_stream),
                )
            )
        )

    def stream_error(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b'{"error":"something failed"}\n')

    with pytest.raises(ProviderUnavailableError):
        _run(
            consume(
                OllamaProvider(
                    "http://127.0.0.1:11434",
                    "model",
                    transport=httpx.MockTransport(stream_error),
                )
            )
        )


def test_stream_chat_requires_model():
    provider = OllamaProvider("http://127.0.0.1:11434", "")

    async def consume():
        async for _ in provider.stream_chat([ChatMessage(role="user", content="hi")]):
            pass

    with pytest.raises(ProviderConfigurationError):
        _run(consume())


def test_stream_with_tools_sends_tool_schema_and_parses_tool_calls():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content.decode("utf-8"))
        lines = [
            json.dumps(
                {
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "function": {
                                    "index": 0,
                                    "name": "calculator",
                                    "arguments": {"expression": "17 * 23"},
                                },
                            }
                        ],
                    },
                    "done": False,
                }
            ),
            json.dumps({"message": {"role": "assistant", "content": ""}, "done": True}),
        ]
        return httpx.Response(200, content="\n".join(lines).encode("utf-8"))

    provider = OllamaProvider(
        "http://127.0.0.1:11434",
        "qwen2.5:1.5b",
        transport=httpx.MockTransport(handler),
    )
    tools = [
        {
            "name": "calculator",
            "description": "Calculate",
            "parameters": {"type": "object", "properties": {"expression": {"type": "string"}}},
        }
    ]
    specs = [ToolSpec(**tools[0])]
    chunks: list[ProviderChunk] = []

    async def collect():
        async for chunk in provider.stream_with_tools(
            [ChatMessage(role="user", content="What is 17 * 23?")], specs
        ):
            chunks.append(chunk)

    _run(collect())
    assert len(chunks) == 2
    assert chunks[0].tool_calls == (
        ProviderToolCall(id="call_1", name="calculator", arguments={"expression": "17 * 23"}),
    )
    assert chunks[0].done is False
    assert chunks[1].done is True
    body = captured["body"]
    assert body["model"] == "qwen2.5:1.5b"
    assert body["stream"] is True
    assert body["messages"][0]["role"] == "system"
    assert "JARVIS" in body["messages"][0]["content"]
    assert body["messages"][1] == {"role": "user", "content": "What is 17 * 23?"}
    assert body["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "calculator",
                "description": "Calculate",
                "parameters": {
                    "type": "object",
                    "properties": {"expression": {"type": "string"}},
                },
            },
        }
    ]


def test_stream_with_tools_serializes_assistant_tool_calls_and_tool_results():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content.decode("utf-8"))
        lines = [
            json.dumps({"message": {"role": "assistant", "content": "Answer"}, "done": False}),
            json.dumps({"message": {"role": "assistant", "content": ""}, "done": True}),
        ]
        return httpx.Response(200, content="\n".join(lines).encode("utf-8"))

    provider = OllamaProvider(
        "http://127.0.0.1:11434", "qwen2.5:1.5b", transport=httpx.MockTransport(handler)
    )
    messages = [
        ChatMessage(role="user", content="2+2?"),
        ChatMessage(
            role="assistant",
            content="",
            tool_calls=(
                ProviderToolCall(id="call_1", name="calculator", arguments={"expression": "2+2"}),
            ),
        ),
        ChatMessage(
            role="tool", content='{"ok": true, "content": "2 + 2 = 4"}', tool_name="calculator"
        ),
    ]

    async def collect():
        result = []
        async for chunk in provider.stream_with_tools(
            messages,
            [ToolSpec(name="calculator", description="Calculate", parameters={"type": "object"})],
        ):
            result.append(chunk)
        return result

    result = _run(collect())
    assert "".join(chunk.content for chunk in result) == "Answer"
    serialized = captured["body"]["messages"]
    assert serialized[0]["role"] == "system"
    assert serialized[1] == {"role": "user", "content": "2+2?"}
    assert serialized[2] == {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "id": "call_1",
                "function": {"name": "calculator", "arguments": {"expression": "2+2"}},
            }
        ],
    }
    assert serialized[3] == {
        "role": "tool",
        "content": '{"ok": true, "content": "2 + 2 = 4"}',
        "tool_name": "calculator",
    }
    assert len(serialized) == 4


def test_stream_with_tools_requires_model():
    provider = OllamaProvider("http://127.0.0.1:11434", "")

    async def consume():
        async for _ in provider.stream_with_tools([ChatMessage(role="user", content="hi")], []):
            pass

    with pytest.raises(ProviderConfigurationError):
        _run(consume())
