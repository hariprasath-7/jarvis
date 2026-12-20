from __future__ import annotations

import base64
import binascii
import re
from datetime import date, datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator

DaymarkConnectionState = Literal[
    "not_configured",
    "configured",
    "connected",
    "invalid_credentials",
    "insufficient_scope",
    "account_disabled",
    "unavailable",
    "error",
]

SUPPORTED_CAPABILITIES: tuple[str, ...] = (
    "tasks:read",
    "projects:read",
    "milestones:read",
)

_CREDENTIAL_PATTERN = re.compile(r"^dmi_[A-Za-z0-9_-]{43}$")


class DaymarkPrerequisite(BaseModel):
    key: str
    label: str
    satisfied: bool = False


def normalize_daymark_credential(value: object) -> str:
    """Validate the documented ``dmi_<43 url-safe base64 chars>`` token format."""
    if not isinstance(value, str):
        raise ValueError("Credential must be a DAYMARK read-only integration token (dmi_...).")
    cleaned = value.strip()
    if not _CREDENTIAL_PATTERN.fullmatch(cleaned):
        raise ValueError("Credential must be a DAYMARK read-only integration token (dmi_...).")
    try:
        decoded = base64.b64decode(cleaned[4:] + "=", altchars=b"-_", validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("Credential must be a valid DAYMARK read-only integration token.") from exc
    if len(decoded) != 32:
        raise ValueError("Credential must be a valid DAYMARK read-only integration token.")
    return cleaned


class DaymarkCredentialConfigureRequest(BaseModel):
    """Request body for configuring or replacing the DAYMARK credential.

    Owner identity is always derived server-side; extra fields such as a
    client-supplied ``user_id`` or ``owner_scope`` are rejected.
    """

    model_config = ConfigDict(extra="forbid")

    credential: SecretStr

    @field_validator("credential", mode="before")
    @classmethod
    def validate_credential_format(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        return normalize_daymark_credential(value)


class DaymarkIntegrationStatus(BaseModel):
    """Non-secret connection status for the optional DAYMARK connector.

    This schema must never include raw credentials, ciphertext, hashes, or
    upstream response bodies.
    """

    provider: Literal["daymark"] = "daymark"
    display_name: str = "DAYMARK"
    status: DaymarkConnectionState
    read_only: bool = True
    connected: bool = False
    credential_configured: bool = False
    contract_verified: bool = True
    credential_storage_ready: bool = False
    supported_capabilities: list[str] = Field(
        default_factory=lambda: list(SUPPORTED_CAPABILITIES)
    )
    missing_prerequisites: list[DaymarkPrerequisite] = Field(default_factory=list)
    last_validated_at: datetime | None = None
    last_validation_attempt_at: datetime | None = None
    last_error_category: str | None = None
    retry_after_seconds: int | None = None
    message: str


DaymarkTaskStatus = Literal["todo", "in_progress", "done"]
DaymarkTaskPriority = Literal["low", "medium", "high"]
DaymarkProjectStatus = Literal["planning", "active", "shipped"]
DaymarkSortOrder = Literal["asc", "desc"]

MAX_DAYMARK_PAGE_SIZE = 100
DEFAULT_DAYMARK_PAGE_SIZE = 25


class _DaymarkRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")


class DaymarkTask(_DaymarkRecord):
    """A DAYMARK task as documented by the read-only external API."""

    id: UUID
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: DaymarkTaskStatus
    priority: DaymarkTaskPriority
    due_date: date | None = None
    due_time: time | None = None
    project_id: UUID | None = None
    created_at: datetime
    updated_at: datetime


class DaymarkProjectMilestone(_DaymarkRecord):
    """A project milestone as documented by the read-only external API."""

    id: UUID
    project_id: UUID
    title: str = Field(min_length=1, max_length=200)
    is_completed: bool
    position: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime


class DaymarkProject(_DaymarkRecord):
    """A DAYMARK project with its documented computed progress fields."""

    id: UUID
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: DaymarkProjectStatus
    repo_url: str | None = None
    tech_stack: list[str] = Field(default_factory=list)
    deadline: date | None = None
    milestones: list[DaymarkProjectMilestone] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    milestones_total: int = Field(ge=0)
    milestones_completed: int = Field(ge=0)
    progress_percent: float = Field(ge=0, le=100)


class _DaymarkPaginatedList(_DaymarkRecord):
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=MAX_DAYMARK_PAGE_SIZE)

    @model_validator(mode="after")
    def validate_totals(self):
        items = getattr(self, "items", None)
        if isinstance(items, list):
            if len(items) > self.page_size:
                raise ValueError("items exceeds page_size")
            if self.total < len(items):
                raise ValueError("total is smaller than items")
        return self


class DaymarkTaskList(_DaymarkPaginatedList):
    items: list[DaymarkTask]


class DaymarkProjectList(_DaymarkPaginatedList):
    items: list[DaymarkProject]


class DaymarkMilestoneList(_DaymarkRecord):
    """Unpaginated milestone collection documented for one project."""

    project_id: UUID
    items: list[DaymarkProjectMilestone]
    total: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_total(self):
        if self.total < len(self.items):
            raise ValueError("total is smaller than items")
        return self
