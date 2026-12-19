from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ProviderToolCall:
    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: str
    content: str
    tool_calls: tuple[ProviderToolCall, ...] = ()
    tool_name: str | None = None


@dataclass(frozen=True, slots=True)
class ProviderChunk:
    content: str = ""
    tool_calls: tuple[ProviderToolCall, ...] = ()
    done: bool = False


@dataclass(frozen=True, slots=True)
class ProviderHealth:
    name: str
    model: str
    base_url: str
    available: bool
    status: str
    message: str


class ModelProvider(Protocol):
    """Stable internal contract for a chat model provider."""

    name: str
    model: str

    async def health(self) -> ProviderHealth: ...

    def stream_chat(self, messages: Sequence[ChatMessage]) -> AsyncIterator[str]: ...

    def stream_with_tools(
        self, messages: Sequence[ChatMessage], tools: Sequence[ToolSpec]
    ) -> AsyncIterator[ProviderChunk]: ...
