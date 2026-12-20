from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
)

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 256


def normalize_email_identifier(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Enter a valid email address.")
    cleaned = value.strip().lower()
    if not cleaned or len(cleaned) > 254 or any(ch.isspace() for ch in cleaned):
        raise ValueError("Enter a valid email address.")
    return cleaned


def validate_new_email(value: object) -> str:
    cleaned = normalize_email_identifier(value)
    if not _EMAIL_PATTERN.fullmatch(cleaned):
        raise ValueError("Enter a valid email address.")
    return cleaned


def validate_new_password(value: object) -> object:
    if not isinstance(value, str):
        return value
    if len(value) < PASSWORD_MIN_LENGTH:
        raise ValueError(
            f"Password must be at least {PASSWORD_MIN_LENGTH} characters long."
        )
    if len(value) > PASSWORD_MAX_LENGTH:
        raise ValueError(
            f"Password must be at most {PASSWORD_MAX_LENGTH} characters long."
        )
    if not value.strip():
        raise ValueError("Password must not be blank.")
    return value


class SetupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=1, max_length=254)
    password: SecretStr
    bootstrap_token: SecretStr = Field(repr=False)

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, value: object) -> str:
        return validate_new_email(value)

    @field_validator("password", mode="before")
    @classmethod
    def validate_password(cls, value: object) -> object:
        return validate_new_password(value)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=1, max_length=254)
    password: SecretStr

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> str:
        return normalize_email_identifier(value)

    @field_validator("password", mode="before")
    @classmethod
    def bound_password_length(cls, value: object) -> object:
        if isinstance(value, str) and len(value) > PASSWORD_MAX_LENGTH:
            raise ValueError("Invalid email or password.")
        return value


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    created_at: datetime
    last_login_at: datetime | None = None


class AuthSessionResponse(BaseModel):
    user: UserPublic
    csrf_token: str


class SetupStatusResponse(BaseModel):
    setup_required: bool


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
