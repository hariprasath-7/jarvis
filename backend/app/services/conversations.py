from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..database import utcnow
from ..errors import NotFoundError
from ..models import Conversation, Message, ToolExecution


class ConversationService:
    """Owner-scoped persistence operations for a user's conversations and messages."""

    def __init__(self, session: Session, owner_scope: str) -> None:
        if not owner_scope or not owner_scope.strip():
            raise ValueError("owner_scope is required.")
        self.session = session
        self.owner_scope = owner_scope

    def create(self, title: str | None = None) -> Conversation:
        now = utcnow()
        conversation = Conversation(
            id=str(uuid.uuid4()),
            owner_scope=self.owner_scope,
            title=title or "New conversation",
            created_at=now,
            updated_at=now,
        )
        self.session.add(conversation)
        self.session.commit()
        self.session.refresh(conversation)
        return conversation

    def list(self) -> list[Conversation]:
        statement = (
            select(Conversation)
            .where(Conversation.owner_scope == self.owner_scope)
            .order_by(Conversation.updated_at.desc(), Conversation.created_at.desc())
        )
        return list(self.session.scalars(statement).all())

    def get(self, conversation_id: str) -> Conversation:
        statement = (
            select(Conversation)
            .options(
                selectinload(Conversation.messages),
                selectinload(Conversation.tool_executions),
            )
            .where(
                Conversation.id == conversation_id,
                Conversation.owner_scope == self.owner_scope,
            )
        )
        conversation = self.session.scalars(statement).first()
        if conversation is None:
            raise NotFoundError("Conversation does not exist.")
        return conversation

    def delete(self, conversation_id: str) -> None:
        conversation = self.get(conversation_id)
        self.session.delete(conversation)
        self.session.commit()

    def clear_messages(self, conversation_id: str) -> Conversation:
        conversation = self.get(conversation_id)
        for message in list(conversation.messages):
            self.session.delete(message)
        for trace in list(conversation.tool_executions):
            self.session.delete(trace)
        conversation.updated_at = utcnow()
        self.session.commit()
        return self.get(conversation_id)

    def tool_executions(self, conversation_id: str) -> list[ToolExecution]:
        # Verify conversation existence and ownership before returning traces.
        self.get(conversation_id)
        statement = (
            select(ToolExecution)
            .where(
                ToolExecution.conversation_id == conversation_id,
                ToolExecution.owner_scope == self.owner_scope,
            )
            .order_by(ToolExecution.started_at.asc(), ToolExecution.id.asc())
        )
        return list(self.session.scalars(statement).all())

    def messages(self, conversation_id: str) -> list[Message]:
        statement = (
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.owner_scope == self.owner_scope,
            )
            .order_by(Message.sequence.asc(), Message.created_at.asc())
        )
        return list(self.session.scalars(statement).all())

    def append_message(
        self,
        conversation: Conversation,
        role: str,
        content: str,
        *,
        provider: str | None = None,
        model: str | None = None,
    ) -> Message:
        max_sequence = self.session.scalar(
            select(func.max(Message.sequence)).where(
                Message.conversation_id == conversation.id,
                Message.owner_scope == self.owner_scope,
            )
        )
        next_sequence = (max_sequence or 0) + 1
        now: datetime = utcnow()
        message = Message(
            id=str(uuid.uuid4()),
            conversation_id=conversation.id,
            owner_scope=self.owner_scope,
            role=role,
            content=content,
            provider=provider,
            model=model,
            sequence=next_sequence,
            created_at=now,
        )
        conversation.updated_at = now
        self.session.add(message)
        self.session.commit()
        self.session.refresh(message)
        return message
