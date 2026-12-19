from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, ClassVar

from pydantic import BaseModel


class ToolPermission(StrEnum):
    READ_ONLY = "read_only"
    WRITE = "write"


class ToolError(Exception):
    """Base class for safe tool errors."""


class ToolRegistrationError(ToolError):
    """Raised when registering an invalid or duplicate tool."""


class UnknownToolError(ToolError):
    """Raised when a requested tool is not registered."""


class ApprovalRequiredError(ToolError):
    """Raised when a tool that requires approval is invoked without approval."""


class ToolExecutionError(ToolError):
    """Raised by a tool for a safe, expected execution failure."""


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    name: str
    description: str
    parameters: dict[str, Any]
    permission: ToolPermission = ToolPermission.READ_ONLY
    requires_approval: bool = False


@dataclass(frozen=True, slots=True)
class ToolResult:
    ok: bool
    content: str
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "content": self.content, "data": self.data}


class Tool(ABC):
    """Base class for independently implementable and registerable tools."""

    name: ClassVar[str]
    description: ClassVar[str]
    input_model: ClassVar[type[BaseModel]]
    permission: ClassVar[ToolPermission] = ToolPermission.READ_ONLY
    requires_approval: ClassVar[bool] = False
    timeout_seconds: ClassVar[float] = 5.0

    def definition(self) -> ToolDefinition:
        schema = self.input_model.model_json_schema()
        return ToolDefinition(
            name=self.name,
            description=self.description,
            parameters=schema,
            permission=self.permission,
            requires_approval=self.requires_approval,
        )

    @abstractmethod
    async def execute(self, arguments: BaseModel) -> ToolResult:
        """Run the tool with already-validated Pydantic arguments."""
        raise NotImplementedError
