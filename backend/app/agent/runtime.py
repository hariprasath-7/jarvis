from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator, Callable, Sequence

from ..errors import ProviderError
from ..providers.base import ChatMessage, ModelProvider, ProviderChunk, ProviderToolCall, ToolSpec
from ..tools.executor import AgentEvent, ToolExecutionRecord, ToolExecutor
from ..tools.registry import ToolRegistry

logger = logging.getLogger("jarvis.agent")


class AgentRuntime:
    """Bounded tool-calling loop over the existing model provider abstraction.

    The runtime uses the provider's native tool-calling stream where available.
    Providers without tool support fall back to ordinary streaming chat.
    """

    def __init__(
        self,
        registry: ToolRegistry,
        executor: ToolExecutor,
        *,
        max_tool_calls: int = 5,
        max_iterations: int = 4,
    ) -> None:
        if max_tool_calls < 1:
            raise ValueError("max_tool_calls must be at least 1.")
        if max_iterations < 1:
            raise ValueError("max_iterations must be at least 1.")
        self.registry = registry
        self.executor = executor
        self.max_tool_calls = max_tool_calls
        self.max_iterations = max_iterations

    def tool_specs(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                name=definition.name,
                description=definition.description,
                parameters=definition.parameters,
            )
            for definition in self.registry.definitions()
        ]

    async def run(
        self,
        *,
        conversation_id: str,
        request_id: str,
        messages: Sequence[ChatMessage],
        provider: ModelProvider,
        trace_recorder: Callable[[ToolExecutionRecord], None] | None = None,
        owner_scope: str | None = None,
    ) -> AsyncIterator[AgentEvent]:
        history = list(messages)
        tool_specs = self.tool_specs()
        tool_call_count = 0
        stream_with_tools = getattr(provider, "stream_with_tools", None)

        for _iteration in range(self.max_iterations):
            assistant_text = ""
            calls: list[ProviderToolCall] = []
            try:
                if callable(stream_with_tools):
                    async for chunk in stream_with_tools(history, tool_specs):
                        if not isinstance(chunk, ProviderChunk):
                            continue
                        if chunk.content:
                            assistant_text += chunk.content
                            yield AgentEvent("delta", {"content": chunk.content})
                        if chunk.tool_calls:
                            calls.extend(chunk.tool_calls)
                else:
                    async for delta in provider.stream_chat(history):
                        if isinstance(delta, str) and delta:
                            assistant_text += delta
                            yield AgentEvent("delta", {"content": delta})
            except ProviderError as exc:
                yield AgentEvent(
                    "error",
                    {"error": {"code": exc.code, "message": exc.message}},
                )
                return
            except Exception as exc:
                logger.error("Agent provider loop failed: %s", type(exc).__name__)
                yield AgentEvent(
                    "error",
                    {
                        "error": {
                            "code": "internal_error",
                            "message": "An unexpected error occurred while generating a response.",
                        }
                    },
                )
                return

            if not calls:
                if not assistant_text.strip():
                    yield AgentEvent(
                        "error",
                        {
                            "error": {
                                "code": "provider_error",
                                "message": "The model returned an empty response.",
                            }
                        },
                    )
                    return
                yield AgentEvent(
                    "completed",
                    {"content": assistant_text, "iterations": _iteration + 1},
                )
                return

            history.append(
                ChatMessage(role="assistant", content=assistant_text, tool_calls=tuple(calls))
            )
            for call in calls:
                if tool_call_count >= self.max_tool_calls:
                    yield AgentEvent(
                        "tool_error",
                        {
                            "tool_call_id": call.id,
                            "tool_name": call.name,
                            "status": "limit_exceeded",
                            "error": "Maximum tool calls per request reached.",
                        },
                    )
                    yield AgentEvent(
                        "error",
                        {
                            "error": {
                                "code": "tool_limit_exceeded",
                                "message": "Maximum tool calls per request reached.",
                            }
                        },
                    )
                    return

                tool_call_count += 1
                yield AgentEvent(
                    "tool_start",
                    {
                        "tool_call_id": call.id,
                        "tool_name": call.name,
                        "arguments": call.arguments,
                    },
                )
                record = await self.executor.execute(
                    call.name,
                    call.arguments,
                    request_id=request_id,
                    conversation_id=conversation_id,
                    approved=False,
                    owner_scope=owner_scope,
                )
                if trace_recorder is not None:
                    try:
                        trace_recorder(record)
                    except Exception:
                        logger.error("Failed to record tool execution trace.")

                if record.status == "success" and record.result is not None:
                    yield AgentEvent(
                        "tool_result",
                        {
                            "tool_call_id": call.id,
                            "tool_name": call.name,
                            "status": record.status,
                            "arguments": record.arguments,
                            "result": record.result.to_dict(),
                            "duration_ms": record.duration_ms,
                            "trace_id": record.id,
                        },
                    )
                    tool_payload = {
                        "ok": True,
                        "tool": call.name,
                        "content": record.result.content,
                        "data": record.result.data,
                    }
                else:
                    yield AgentEvent(
                        "tool_error",
                        {
                            "tool_call_id": call.id,
                            "tool_name": call.name,
                            "status": record.status,
                            "arguments": record.arguments,
                            "error": record.error or "Tool execution failed.",
                            "duration_ms": record.duration_ms,
                            "trace_id": record.id,
                        },
                    )
                    tool_payload = {
                        "ok": False,
                        "tool": call.name,
                        "status": record.status,
                        "error": record.error or "Tool execution failed.",
                    }
                history.append(
                    ChatMessage(
                        role="tool",
                        content=json.dumps(tool_payload, ensure_ascii=False),
                        tool_name=call.name,
                    )
                )

        yield AgentEvent(
            "error",
            {
                "error": {
                    "code": "agent_iteration_limit",
                    "message": "The assistant reached the maximum number of reasoning steps.",
                }
            },
        )
