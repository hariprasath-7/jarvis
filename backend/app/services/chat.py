from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from ..agent.runtime import AgentRuntime
from ..database import Database
from ..errors import AppError, ProviderError, ProviderUnavailableError
from ..providers.base import ChatMessage, ModelProvider
from ..schemas import MessageOut
from ..tools import ToolExecutor, build_default_registry
from ..tools.executor import ToolExecutionRecord
from .conversations import ConversationService
from .traces import TraceService, new_request_id

logger = logging.getLogger("jarvis.chat")


def format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@dataclass
class PreparedTurn:
    conversation_id: str
    user_message: MessageOut
    history: list[ChatMessage]
    request_id: str = field(default_factory=new_request_id)


class ChatService:
    """Coordinates persistence, the bounded agent runtime, and SSE streaming."""

    def __init__(
        self,
        db: Database,
        owner_scope: str,
        runtime: AgentRuntime | None = None,
    ) -> None:
        if not owner_scope or not owner_scope.strip():
            raise ValueError("owner_scope is required.")
        self.db = db
        self.owner_scope = owner_scope
        if runtime is None:
            registry = build_default_registry()
            runtime = AgentRuntime(registry, ToolExecutor(registry))
        self.runtime = runtime

    def prepare_turn(
        self,
        conversation_id: str,
        content: str,
        provider: ModelProvider,
    ) -> PreparedTurn:
        if not getattr(provider, "model", "").strip():
            from ..errors import ProviderConfigurationError

            raise ProviderConfigurationError(
                "JARVIS_OLLAMA_MODEL is not configured. Set it to an installed Ollama model."
            )
        with self.db.session() as session:
            service = ConversationService(session, self.owner_scope)
            conversation = service.get(conversation_id)
            user_message = service.append_message(conversation, "user", content)
            history = [
                ChatMessage(role=message.role, content=message.content)
                for message in service.messages(conversation_id)
            ]
            user_out = MessageOut.model_validate(user_message)
        return PreparedTurn(
            conversation_id=conversation_id,
            user_message=user_out,
            history=history,
            request_id=new_request_id(),
        )

    def _record_trace(self, record: ToolExecutionRecord) -> None:
        with self.db.session() as session:
            TraceService(session, self.owner_scope).record(record)

    async def stream_turn(
        self,
        turn: PreparedTurn,
        provider: ModelProvider,
    ) -> AsyncIterator[str]:
        yield format_sse(
            "start",
            {
                "conversation_id": turn.conversation_id,
                "user_message": turn.user_message.model_dump(mode="json"),
                "provider": provider.name,
                "model": provider.model,
                "request_id": turn.request_id,
            },
        )
        try:
            completed_content: str | None = None
            async for event in self.runtime.run(
                conversation_id=turn.conversation_id,
                request_id=turn.request_id,
                messages=turn.history,
                provider=provider,
                trace_recorder=self._record_trace,
                owner_scope=self.owner_scope,
            ):
                if event.event == "delta":
                    yield format_sse("delta", event.data)
                elif event.event in ("tool_start", "tool_result", "tool_error"):
                    yield format_sse(event.event, event.data)
                elif event.event == "completed":
                    completed_content = str(event.data.get("content", ""))
                    break
                elif event.event == "error":
                    yield format_sse("error", {"error": event.data.get("error", {})})
                    return
            if completed_content is None or not completed_content.strip():
                raise ProviderUnavailableError("The model returned an empty response.")
            with self.db.session() as session:
                service = ConversationService(session, self.owner_scope)
                conversation = service.get(turn.conversation_id)
                assistant = service.append_message(
                    conversation,
                    "assistant",
                    completed_content,
                    provider=provider.name,
                    model=provider.model,
                )
                assistant_out = MessageOut.model_validate(assistant)
            yield format_sse(
                "done",
                {
                    "conversation_id": turn.conversation_id,
                    "message": assistant_out.model_dump(mode="json"),
                },
            )
        except ProviderError as exc:
            yield format_sse(
                "error",
                {"error": {"code": exc.code, "message": exc.message}},
            )
        except Exception as exc:
            # Never leak stack traces or provider internals to the stream.
            if isinstance(exc, AppError):
                code, message = exc.code, exc.message
            else:
                logger.error("Unexpected chat stream error: %s", type(exc).__name__)
                code, message = (
                    "internal_error",
                    "An unexpected error occurred while generating a response.",
                )
            yield format_sse("error", {"error": {"code": code, "message": message}})
