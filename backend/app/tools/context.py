from __future__ import annotations

from contextvars import ContextVar, Token
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ToolContext:
    """Server-resolved context for one tool invocation.

    ``owner_scope`` comes from the authenticated JARVIS session via
    ``ChatService``/``ToolExecutor``; it is never part of model-supplied tool
    arguments.
    """

    owner_scope: str | None = None


_current_tool_context: ContextVar[ToolContext | None] = ContextVar(
    "jarvis_tool_context", default=None
)


def set_current_tool_context(context: ToolContext) -> Token[ToolContext | None]:
    return _current_tool_context.set(context)


def reset_current_tool_context(token: Token[ToolContext | None]) -> None:
    _current_tool_context.reset(token)


def get_current_tool_context() -> ToolContext | None:
    return _current_tool_context.get()


def get_current_owner_scope() -> str | None:
    context = _current_tool_context.get()
    return context.owner_scope if context is not None else None
