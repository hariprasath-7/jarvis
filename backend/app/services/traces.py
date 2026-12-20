from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import ToolExecution
from ..tools.executor import ToolExecutionRecord


class TraceService:
    """Persists tool execution traces scoped to a conversation and request."""

    def __init__(self, session: Session, owner_scope: str) -> None:
        if not owner_scope or not owner_scope.strip():
            raise ValueError("owner_scope is required.")
        self.session = session
        self.owner_scope = owner_scope

    def record(self, record: ToolExecutionRecord) -> ToolExecution:
        if not record.conversation_id or not record.request_id:
            raise ValueError("Tool execution records require conversation_id and request_id.")
        trace = ToolExecution(
            id=record.id,
            conversation_id=record.conversation_id,
            request_id=record.request_id,
            owner_scope=self.owner_scope,
            tool_name=record.tool_name,
            arguments=record.arguments,
            status=record.status,
            started_at=record.started_at,
            completed_at=record.completed_at,
            duration_ms=record.duration_ms,
            result=record.result.to_dict() if record.result is not None else None,
            error=record.error,
        )
        self.session.add(trace)
        self.session.commit()
        self.session.refresh(trace)
        return trace

    def list_for_request(self, request_id: str) -> list[ToolExecution]:
        statement = (
            select(ToolExecution)
            .where(
                ToolExecution.request_id == request_id,
                ToolExecution.owner_scope == self.owner_scope,
            )
            .order_by(ToolExecution.started_at.asc(), ToolExecution.id.asc())
        )
        return list(self.session.scalars(statement).all())


def new_request_id() -> str:
    return str(uuid.uuid4())
