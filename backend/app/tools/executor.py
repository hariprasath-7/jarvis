from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from time import perf_counter
from typing import Any

from pydantic import ValidationError

from ..database import utcnow
from .base import ToolExecutionError, ToolPermission, ToolResult, UnknownToolError
from .context import ToolContext, reset_current_tool_context, set_current_tool_context
from .registry import ToolRegistry


@dataclass(slots=True)
class ToolExecutionRecord:
    id: str
    tool_name: str
    arguments: dict[str, Any]
    status: str
    started_at: datetime
    completed_at: datetime
    duration_ms: float
    result: ToolResult | None = None
    error: str | None = None
    permission: str | None = None
    request_id: str | None = None
    conversation_id: str | None = None


@dataclass(frozen=True, slots=True)
class AgentEvent:
    event: str
    data: dict[str, Any] = field(default_factory=dict)


def _safe_arguments(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        try:
            json.dumps(raw)
            return dict(raw)
        except Exception:
            return {}
    return {}


class ToolExecutor:
    """Central validated, permission-checked, timeout-bounded tool executor."""

    def __init__(self, registry: ToolRegistry, *, default_timeout_seconds: float = 5.0) -> None:
        self.registry = registry
        self.default_timeout_seconds = default_timeout_seconds

    async def execute(
        self,
        tool_name: str,
        raw_arguments: Any,
        *,
        request_id: str | None = None,
        conversation_id: str | None = None,
        approved: bool = False,
        owner_scope: str | None = None,
    ) -> ToolExecutionRecord:
        started_at = utcnow()
        start_perf = perf_counter()
        record_id = str(uuid.uuid4())
        clean_arguments = _safe_arguments(raw_arguments)
        permission: str | None = None

        def finish(
            status: str,
            *,
            arguments: dict[str, Any] | None = None,
            result: ToolResult | None = None,
            error: str | None = None,
        ) -> ToolExecutionRecord:
            completed_at = utcnow()
            return ToolExecutionRecord(
                id=record_id,
                tool_name=tool_name,
                arguments=clean_arguments if arguments is None else arguments,
                status=status,
                started_at=started_at,
                completed_at=completed_at,
                duration_ms=round((perf_counter() - start_perf) * 1000, 3),
                result=result,
                error=error,
                permission=permission,
                request_id=request_id,
                conversation_id=conversation_id,
            )

        try:
            tool = self.registry.get(tool_name)
        except UnknownToolError:
            return finish("unknown_tool", error=f"Unknown tool '{tool_name}'.")

        permission = (
            tool.permission.value
            if isinstance(tool.permission, ToolPermission)
            else str(tool.permission)
        )
        needs_approval = bool(tool.requires_approval or tool.permission != ToolPermission.READ_ONLY)
        if needs_approval and not approved:
            return finish(
                "approval_required",
                error="Tool requires explicit user approval before execution.",
            )
        try:
            validated = tool.input_model.model_validate(raw_arguments)
        except ValidationError as exc:
            safe_details = [
                {
                    "loc": [str(part) for part in error.get("loc", [])],
                    "msg": str(error.get("msg", "Invalid value")),
                    "type": str(error.get("type", "validation_error")),
                }
                for error in exc.errors()
            ]
            return finish(
                "invalid_arguments",
                error=f"Invalid arguments for tool '{tool_name}': {safe_details}",
            )
        except Exception:
            return finish(
                "invalid_arguments",
                error=f"Invalid arguments for tool '{tool_name}'.",
            )

        validated_arguments = validated.model_dump()
        timeout = tool.timeout_seconds or self.default_timeout_seconds
        context_token = None
        if owner_scope is not None:
            clean_owner = owner_scope.strip() if isinstance(owner_scope, str) else ""
            if not clean_owner:
                return finish(
                    "error",
                    arguments=validated_arguments,
                    error=f"Tool '{tool_name}' has an invalid owner context.",
                )
            context_token = set_current_tool_context(ToolContext(owner_scope=clean_owner))
        try:
            result = await asyncio.wait_for(tool.execute(validated), timeout=timeout)
        except TimeoutError:
            return finish(
                "timeout",
                arguments=validated_arguments,
                error=f"Tool '{tool_name}' timed out after {timeout:g}s.",
            )
        except ToolExecutionError as exc:
            return finish("error", arguments=validated_arguments, error=str(exc))
        except Exception:
            return finish(
                "error",
                arguments=validated_arguments,
                error=f"Tool '{tool_name}' failed during execution.",
            )
        finally:
            if context_token is not None:
                reset_current_tool_context(context_token)
        if not isinstance(result, ToolResult):
            return finish(
                "error",
                arguments=validated_arguments,
                error=f"Tool '{tool_name}' returned an invalid result.",
            )
        return finish("success", arguments=validated_arguments, result=result)
