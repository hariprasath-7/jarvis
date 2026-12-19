from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from typing import Any

import httpx

from ..errors import (
    ProviderConfigurationError,
    ProviderError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from .base import ChatMessage, ProviderChunk, ProviderHealth, ProviderToolCall, ToolSpec

_TOOL_SYSTEM_PROMPT = (
    "You are JARVIS, a local-first personal AI assistant. "
    "You may call the provided read-only tools when they help answer the user's request, "
    "especially for arithmetic calculations, current date/time information, and text statistics. "
    "Never invent tool results. Use the tool result to answer the user naturally and concisely."
)


def _serialize_message(message: ChatMessage) -> dict[str, Any]:
    if message.role == "tool":
        payload: dict[str, Any] = {
            "role": "tool",
            "content": message.content,
        }
        if message.tool_name:
            payload["tool_name"] = message.tool_name
        return payload
    if message.tool_calls:
        return {
            "role": message.role,
            "content": message.content,
            "tool_calls": [
                {
                    "id": call.id,
                    "function": {"name": call.name, "arguments": call.arguments},
                }
                for call in message.tool_calls
            ],
        }
    return {"role": message.role, "content": message.content}


def _parse_tool_calls(raw_calls: Any) -> tuple[ProviderToolCall, ...]:
    if not isinstance(raw_calls, list):
        return ()
    parsed: list[ProviderToolCall] = []
    for raw_call in raw_calls:
        if not isinstance(raw_call, dict):
            continue
        function = raw_call.get("function")
        if not isinstance(function, dict):
            continue
        name = function.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        raw_arguments = function.get("arguments", {})
        if isinstance(raw_arguments, str):
            try:
                loaded = json.loads(raw_arguments)
                arguments = loaded if isinstance(loaded, dict) else {"_raw": raw_arguments}
            except json.JSONDecodeError:
                arguments = {"_raw": raw_arguments}
        elif isinstance(raw_arguments, dict):
            arguments = raw_arguments
        else:
            arguments = {}
        call_id = raw_call.get("id")
        if not isinstance(call_id, str) or not call_id.strip():
            call_id = f"call_{uuid.uuid4().hex[:12]}"
        parsed.append(ProviderToolCall(id=call_id, name=name, arguments=arguments))
    return tuple(parsed)


class OllamaProvider:
    """Local Ollama chat provider using Ollama's /api/chat NDJSON stream."""

    name = "ollama"

    def __init__(
        self,
        base_url: str,
        model: str,
        timeout_seconds: float = 120.0,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model.strip()
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    @asynccontextmanager
    async def _client_scope(self):
        if self._transport is not None:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(self.timeout_seconds, connect=min(5.0, self.timeout_seconds)),
                transport=self._transport,
            ) as client:
                yield client
        else:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(self.timeout_seconds, connect=min(5.0, self.timeout_seconds)),
            ) as client:
                yield client

    async def health(self) -> ProviderHealth:
        if not self.model:
            return ProviderHealth(
                name=self.name,
                model=self.model,
                base_url=self.base_url,
                available=False,
                status="misconfigured",
                message=(
                    "JARVIS_OLLAMA_MODEL is not configured. Set it to an installed Ollama "
                    "model (for example, one listed by `ollama list`)."
                ),
            )
        try:
            async with self._client_scope() as client:
                response = await client.get(
                    "/api/tags",
                    timeout=httpx.Timeout(min(3.0, self.timeout_seconds)),
                )
        except httpx.TimeoutException:
            return ProviderHealth(
                name=self.name,
                model=self.model,
                base_url=self.base_url,
                available=False,
                status="unavailable",
                message="Timed out while checking Ollama. Ensure the Ollama service is running.",
            )
        except httpx.HTTPError:
            return ProviderHealth(
                name=self.name,
                model=self.model,
                base_url=self.base_url,
                available=False,
                status="unavailable",
                message=(
                    "Could not connect to Ollama at the configured base URL. "
                    "Ensure Ollama is running and JARVIS_OLLAMA_BASE_URL is correct."
                ),
            )
        if response.status_code >= 400:
            return ProviderHealth(
                name=self.name,
                model=self.model,
                base_url=self.base_url,
                available=False,
                status="unavailable",
                message="Ollama did not return a healthy response.",
            )
        try:
            data = response.json()
            models = data.get("models", []) if isinstance(data, dict) else []
            model_names = {
                str(item.get("name", "")).strip() for item in models if isinstance(item, dict)
            }
        except Exception:
            return ProviderHealth(
                name=self.name,
                model=self.model,
                base_url=self.base_url,
                available=False,
                status="unavailable",
                message="Ollama returned an invalid response while listing models.",
            )
        if self.model not in model_names and f"{self.model}:latest" not in model_names:
            return ProviderHealth(
                name=self.name,
                model=self.model,
                base_url=self.base_url,
                available=False,
                status="missing_model",
                message=(
                    f"Model '{self.model}' was not found in Ollama. "
                    "Pull it or choose an installed model."
                ),
            )
        return ProviderHealth(
            name=self.name,
            model=self.model,
            base_url=self.base_url,
            available=True,
            status="available",
            message="Ollama is ready.",
        )

    async def stream_chat(self, messages: Sequence[ChatMessage]) -> AsyncIterator[str]:
        if not self.model:
            raise ProviderConfigurationError(
                "JARVIS_OLLAMA_MODEL is not configured. Set it to an installed Ollama model."
            )
        payload = {
            "model": self.model,
            "messages": [
                {"role": message.role, "content": message.content} for message in messages
            ],
            "stream": True,
        }
        try:
            async with self._client_scope() as client:
                async with client.stream("POST", "/api/chat", json=payload) as response:
                    if response.status_code >= 400:
                        await response.aread()
                        if response.status_code == 404:
                            raise ProviderConfigurationError(
                                "The configured Ollama model is not available. "
                                "Pull it or choose an installed model."
                            )
                        raise ProviderUnavailableError(
                            "Ollama rejected the chat request. "
                            "Check that the Ollama service and configured model are available."
                        )
                    async for line in response.aiter_lines():
                        stripped = line.strip()
                        if not stripped:
                            continue
                        try:
                            chunk = json.loads(stripped)
                        except json.JSONDecodeError as exc:
                            raise ProviderUnavailableError(
                                "Ollama returned an invalid streaming response."
                            ) from exc
                        if not isinstance(chunk, dict):
                            continue
                        if chunk.get("error"):
                            raise ProviderUnavailableError(
                                "Ollama returned an error while generating a response."
                            )
                        message = chunk.get("message")
                        content = message.get("content") if isinstance(message, dict) else None
                        if isinstance(content, str) and content:
                            yield content
                        if chunk.get("done"):
                            break
        except ProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                "Ollama did not respond within the configured timeout."
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderUnavailableError(
                "Could not connect to Ollama. Ensure it is running at the configured base URL."
            ) from exc

    async def stream_with_tools(
        self, messages: Sequence[ChatMessage], tools: Sequence[ToolSpec]
    ) -> AsyncIterator[ProviderChunk]:
        """Native Ollama tool-calling stream.

        Tools are sent using Ollama's function-calling schema. Assistant
        tool_calls and tool result messages are preserved in conversation
        context for subsequent iterations of the same request.
        """
        if not self.model:
            raise ProviderConfigurationError(
                "JARVIS_OLLAMA_MODEL is not configured. Set it to an installed Ollama model."
            )
        serialized_messages = [_serialize_message(message) for message in messages]
        if tools:
            serialized_messages.insert(0, {"role": "system", "content": _TOOL_SYSTEM_PROMPT})
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": serialized_messages,
            "stream": True,
        }
        if tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.parameters,
                    },
                }
                for tool in tools
            ]
        try:
            async with self._client_scope() as client:
                async with client.stream("POST", "/api/chat", json=payload) as response:
                    if response.status_code >= 400:
                        await response.aread()
                        if response.status_code == 404:
                            raise ProviderConfigurationError(
                                "The configured Ollama model is not available. "
                                "Pull it or choose an installed model."
                            )
                        raise ProviderUnavailableError(
                            "Ollama rejected the agent chat request. "
                            "Check that the Ollama service and configured model are available."
                        )
                    async for line in response.aiter_lines():
                        stripped = line.strip()
                        if not stripped:
                            continue
                        try:
                            chunk = json.loads(stripped)
                        except json.JSONDecodeError as exc:
                            raise ProviderUnavailableError(
                                "Ollama returned an invalid streaming response."
                            ) from exc
                        if not isinstance(chunk, dict):
                            continue
                        if chunk.get("error"):
                            raise ProviderUnavailableError(
                                "Ollama returned an error while generating a response."
                            )
                        message = chunk.get("message")
                        content = ""
                        if isinstance(message, dict):
                            raw_content = message.get("content")
                            if isinstance(raw_content, str):
                                content = raw_content
                        tool_calls = _parse_tool_calls(
                            message.get("tool_calls") if isinstance(message, dict) else None
                        )
                        if content or tool_calls:
                            yield ProviderChunk(
                                content=content,
                                tool_calls=tool_calls,
                                done=bool(chunk.get("done")),
                            )
                        if chunk.get("done"):
                            yield ProviderChunk(done=True)
                            break
        except ProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                "Ollama did not respond within the configured timeout."
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderUnavailableError(
                "Could not connect to Ollama. Ensure it is running at the configured base URL."
            ) from exc
