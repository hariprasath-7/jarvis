from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Sequence

import pytest
from pydantic import BaseModel, ConfigDict

from app.agent.runtime import AgentRuntime
from app.errors import ProviderUnavailableError
from app.providers.base import (
    ChatMessage,
    ProviderChunk,
    ProviderHealth,
    ProviderToolCall,
    ToolSpec,
)
from app.tools import (
    Tool,
    ToolExecutor,
    ToolPermission,
    ToolRegistry,
    ToolResult,
    build_default_registry,
)


class ScriptedProvider:
    name = "ollama"
    model = "test-model"

    def __init__(self, turns: Sequence[object]) -> None:
        self.turns = list(turns)
        self.calls: list[list[ChatMessage]] = []
        self.tool_offers: list[list[ToolSpec]] = []

    async def health(self) -> ProviderHealth:
        return ProviderHealth(
            name=self.name,
            model=self.model,
            base_url="http://127.0.0.1:11434",
            available=True,
            status="available",
            message="ready",
        )

    async def stream_chat(self, messages: Sequence[ChatMessage]) -> AsyncIterator[str]:
        self.calls.append(list(messages))
        turn = self.turns.pop(0)
        if isinstance(turn, BaseException):
            raise turn
        for chunk in turn:
            if isinstance(chunk, str) and chunk:
                yield chunk

    async def stream_with_tools(
        self, messages: Sequence[ChatMessage], tools: Sequence[ToolSpec]
    ) -> AsyncIterator[ProviderChunk]:
        self.calls.append(list(messages))
        self.tool_offers.append(list(tools))
        turn = self.turns.pop(0)
        if isinstance(turn, BaseException):
            raise turn
        for chunk in turn:
            if isinstance(chunk, ProviderChunk):
                yield chunk


class FallbackOnlyProvider:
    name = "ollama"
    model = "fallback-model"

    def __init__(self, chunks: Sequence[str]) -> None:
        self.chunks = list(chunks)
        self.calls: list[list[ChatMessage]] = []

    async def health(self) -> ProviderHealth:
        return ProviderHealth(
            name=self.name,
            model=self.model,
            base_url="http://127.0.0.1:11434",
            available=True,
            status="available",
            message="ready",
        )

    async def stream_chat(self, messages: Sequence[ChatMessage]) -> AsyncIterator[str]:
        self.calls.append(list(messages))
        for chunk in self.chunks:
            yield chunk


class WriteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: str = "x"


class WriteTool(Tool):
    name = "write_tool"
    description = "Test write tool requiring approval."
    input_model = WriteInput
    permission = ToolPermission.WRITE
    requires_approval = True

    def __init__(self) -> None:
        self.executed = 0

    async def execute(self, arguments: BaseModel) -> ToolResult:
        self.executed += 1
        return ToolResult(ok=True, content="wrote")


def _collect(runtime: AgentRuntime, provider, messages, **kwargs):
    async def run():
        events = []
        async for event in runtime.run(
            conversation_id="conv-1",
            request_id="req-1",
            messages=messages,
            provider=provider,
            **kwargs,
        ):
            events.append(event)
        return events

    return asyncio.run(run())


def _runtime(registry: ToolRegistry | None = None, **kwargs) -> AgentRuntime:
    reg = registry or build_default_registry()
    return AgentRuntime(reg, ToolExecutor(reg), **kwargs)


def test_runtime_plain_chat_offers_tools_and_streams():
    provider = ScriptedProvider([[ProviderChunk(content="Hi "), ProviderChunk(content="there")]])
    runtime = _runtime()
    events = _collect(runtime, provider, [ChatMessage(role="user", content="Hello")])
    assert [event.event for event in events] == ["delta", "delta", "completed"]
    assert (
        "".join(event.data["content"] for event in events if event.event == "delta") == "Hi there"
    )
    assert events[-1].data["content"] == "Hi there"
    assert provider.tool_offers[0]
    assert [spec.name for spec in provider.tool_offers[0]] == [
        "calculator",
        "current_datetime",
        "text_analyzer",
    ]
    assert provider.calls[0] == [ChatMessage(role="user", content="Hello")]


def test_runtime_calculator_tool_flow_and_context_feedback():
    call = ProviderToolCall(id="call_1", name="calculator", arguments={"expression": "17 * 23"})
    provider = ScriptedProvider(
        [
            [ProviderChunk(tool_calls=(call,))],
            [ProviderChunk(content="17 * 23 is 391.")],
        ]
    )
    traces = []
    runtime = _runtime()
    events = _collect(
        runtime,
        provider,
        [ChatMessage(role="user", content="What is 17 * 23?")],
        trace_recorder=traces.append,
    )
    names = [event.event for event in events]
    assert names == ["tool_start", "tool_result", "delta", "completed"]
    assert events[0].data["tool_name"] == "calculator"
    assert events[1].data["result"]["data"]["result"] == 391
    assert events[-1].data["content"] == "17 * 23 is 391."
    assert len(traces) == 1
    assert traces[0].status == "success"
    assert traces[0].tool_name == "calculator"
    assert traces[0].arguments == {"expression": "17 * 23"}

    assert len(provider.calls) == 2
    second_history = provider.calls[1]
    assert second_history[0].role == "user"
    assert second_history[1].role == "assistant"
    assert second_history[1].tool_calls[0].name == "calculator"
    assert second_history[2].role == "tool"
    assert second_history[2].tool_name == "calculator"
    tool_payload = json.loads(second_history[2].content)
    assert tool_payload["ok"] is True
    assert tool_payload["data"]["result"] == 391


def test_runtime_supports_multiple_tool_calls_in_one_response():
    calls = (
        ProviderToolCall(id="call_1", name="calculator", arguments={"expression": "2 + 2"}),
        ProviderToolCall(id="call_2", name="current_datetime", arguments={"timezone_name": "UTC"}),
        ProviderToolCall(id="call_3", name="text_analyzer", arguments={"text": "Hello world."}),
    )
    provider = ScriptedProvider(
        [[ProviderChunk(tool_calls=calls)], [ProviderChunk(content="All done.")]]
    )
    traces = []
    events = _collect(
        _runtime(),
        provider,
        [ChatMessage(role="user", content="Use all tools")],
        trace_recorder=traces.append,
    )
    assert [event.event for event in events].count("tool_start") == 3
    assert [event.event for event in events].count("tool_result") == 3
    assert [trace.tool_name for trace in traces] == [
        "calculator",
        "current_datetime",
        "text_analyzer",
    ]
    assert all(trace.status == "success" for trace in traces)


def test_runtime_unknown_tool_feeds_safe_error_back_to_model():
    call = ProviderToolCall(id="call_x", name="nonexistent_tool", arguments={"a": 1})
    provider = ScriptedProvider(
        [[ProviderChunk(tool_calls=(call,))], [ProviderChunk(content="That tool is unavailable.")]]
    )
    traces = []
    events = _collect(
        _runtime(),
        provider,
        [ChatMessage(role="user", content="Use unknown")],
        trace_recorder=traces.append,
    )
    tool_errors = [event for event in events if event.event == "tool_error"]
    assert len(tool_errors) == 1
    assert tool_errors[0].data["status"] == "unknown_tool"
    assert traces[0].status == "unknown_tool"
    assert events[-1].event == "completed"
    tool_message = provider.calls[1][2]
    assert tool_message.role == "tool"
    assert json.loads(tool_message.content)["ok"] is False
    assert "Unknown tool" in json.loads(tool_message.content)["error"]


def test_runtime_rejects_invalid_tool_arguments_before_execution():
    call = ProviderToolCall(
        id="call_bad",
        name="calculator",
        arguments={"expression": "__import__('os').system('echo hacked')"},
    )
    provider = ScriptedProvider(
        [
            [ProviderChunk(tool_calls=(call,))],
            [ProviderChunk(content="I could not calculate that.")],
        ]
    )
    traces = []
    events = _collect(
        _runtime(),
        provider,
        [ChatMessage(role="user", content="Run dangerous expression")],
        trace_recorder=traces.append,
    )
    tool_error = next(event for event in events if event.event == "tool_error")
    assert tool_error.data["status"] == "invalid_arguments"
    assert traces[0].status == "invalid_arguments"
    assert traces[0].result is None


def test_runtime_enforces_max_tool_calls_per_request():
    calls = (
        ProviderToolCall(id="call_1", name="calculator", arguments={"expression": "1+1"}),
        ProviderToolCall(id="call_2", name="calculator", arguments={"expression": "2+2"}),
    )
    provider = ScriptedProvider([[ProviderChunk(tool_calls=calls)]])
    traces = []
    runtime = _runtime(max_tool_calls=1, max_iterations=4)
    events = _collect(
        runtime,
        provider,
        [ChatMessage(role="user", content="Two calls")],
        trace_recorder=traces.append,
    )
    assert len(traces) == 1
    assert traces[0].status == "success"
    names = [event.event for event in events]
    assert names[-1] == "error"
    assert events[-1].data["error"]["code"] == "tool_limit_exceeded"
    limited = [event for event in events if event.event == "tool_error"]
    assert limited[-1].data["status"] == "limit_exceeded"
    assert len(provider.calls) == 1


def test_runtime_enforces_max_iterations():
    call = ProviderToolCall(id="call_1", name="calculator", arguments={"expression": "1+1"})
    provider = ScriptedProvider(
        [
            [ProviderChunk(tool_calls=(call,))],
            [ProviderChunk(tool_calls=(call,))],
            [ProviderChunk(content="should not be reached")],
        ]
    )
    traces = []
    runtime = _runtime(max_tool_calls=10, max_iterations=2)
    events = _collect(
        runtime,
        provider,
        [ChatMessage(role="user", content="Loop")],
        trace_recorder=traces.append,
    )
    assert events[-1].event == "error"
    assert events[-1].data["error"]["code"] == "agent_iteration_limit"
    assert len(traces) == 2
    assert len(provider.calls) == 2


def test_runtime_surfaces_provider_errors_safely():
    provider = ScriptedProvider([ProviderUnavailableError("Ollama is unavailable.")])
    events = _collect(_runtime(), provider, [ChatMessage(role="user", content="Hi")])
    assert events[-1].event == "error"
    assert events[-1].data["error"]["code"] == "provider_unavailable"
    assert "unavailable" in events[-1].data["error"]["message"].lower()


def test_runtime_rejects_empty_model_response():
    provider = ScriptedProvider([[]])
    events = _collect(_runtime(), provider, [ChatMessage(role="user", content="Hi")])
    assert events[-1].event == "error"
    assert events[-1].data["error"]["code"] == "provider_error"


def test_runtime_falls_back_to_stream_chat_when_tools_unsupported():
    provider = FallbackOnlyProvider(["Fallback ", "works."])
    events = _collect(_runtime(), provider, [ChatMessage(role="user", content="Hi")])
    assert [event.event for event in events] == ["delta", "delta", "completed"]
    assert events[-1].data["content"] == "Fallback works."
    assert len(provider.calls) == 1


def test_runtime_never_executes_approval_required_tool():
    registry = build_default_registry()
    write_tool = WriteTool()
    registry.register(write_tool)
    call = ProviderToolCall(id="call_write", name="write_tool", arguments={"value": "x"})
    provider = ScriptedProvider(
        [[ProviderChunk(tool_calls=(call,))], [ProviderChunk(content="Approval needed.")]]
    )
    traces = []
    events = _collect(
        _runtime(registry),
        provider,
        [ChatMessage(role="user", content="Write")],
        trace_recorder=traces.append,
    )
    tool_error = next(event for event in events if event.event == "tool_error")
    assert tool_error.data["status"] == "approval_required"
    assert traces[0].status == "approval_required"
    assert write_tool.executed == 0
    assert events[-1].event == "completed"


def test_runtime_validates_limits():
    registry = build_default_registry()
    executor = ToolExecutor(registry)
    with pytest.raises(ValueError):
        AgentRuntime(registry, executor, max_tool_calls=0)
    with pytest.raises(ValueError):
        AgentRuntime(registry, executor, max_iterations=0)
