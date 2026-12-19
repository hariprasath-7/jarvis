from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator


class MessageCreate(BaseModel):
    content: str = Field(
        min_length=1,
        max_length=20_000,
        validation_alias=AliasChoices("content", "message"),
    )

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message content must not be empty.")
        return cleaned


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=200)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    role: str
    content: str
    provider: str | None = None
    model: str | None = None
    created_at: datetime


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationDetail(ConversationSummary):
    messages: list[MessageOut] = Field(default_factory=list)
    tool_executions: list[ToolExecutionOut] = Field(default_factory=list)


class ToolExecutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str
    request_id: str
    tool_name: str
    arguments: dict[str, Any]
    status: str
    started_at: datetime
    completed_at: datetime
    duration_ms: float
    result: dict[str, Any] | None = None
    error: str | None = None


class ProviderStatus(BaseModel):
    name: str
    model: str
    base_url: str
    available: bool
    status: str
    message: str


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "jarvis"
    mode: str = "chat"
    provider: ProviderStatus


class ProviderListResponse(BaseModel):
    active: ProviderStatus
    items: list[ProviderStatus]


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


ConversationDetail.model_rebuild()
