from __future__ import annotations

from pydantic import BaseModel

from .base import Tool, ToolDefinition, ToolRegistrationError, UnknownToolError


class ToolRegistry:
    """Central registry for independently registered JARVIS tools."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if not isinstance(tool, Tool):
            raise ToolRegistrationError("Tool must inherit from Tool.")
        name = getattr(tool, "name", "")
        description = getattr(tool, "description", "")
        input_model = getattr(tool, "input_model", None)
        if not isinstance(name, str) or not name.strip():
            raise ToolRegistrationError("Tool name must be a non-empty string.")
        if not isinstance(description, str) or not description.strip():
            raise ToolRegistrationError(f"Tool '{name}' must have a description.")
        if not isinstance(input_model, type) or not issubclass(input_model, BaseModel):
            raise ToolRegistrationError(
                f"Tool '{name}' must define an input_model Pydantic BaseModel."
            )
        if not callable(getattr(tool, "execute", None)):
            raise ToolRegistrationError(f"Tool '{name}' must define execute().")
        if name in self._tools:
            raise ToolRegistrationError(f"Tool '{name}' is already registered.")
        # Validate that the definition can be constructed before accepting it.
        tool.definition()
        self._tools[name] = tool

    def get(self, name: str) -> Tool:
        tool = self._tools.get(name)
        if tool is None:
            raise UnknownToolError(f"Unknown tool '{name}'.")
        return tool

    def has(self, name: str) -> bool:
        return name in self._tools

    def list_tools(self) -> list[Tool]:
        return [self._tools[name] for name in sorted(self._tools)]

    def definitions(self) -> list[ToolDefinition]:
        return [tool.definition() for tool in self.list_tools()]

    def names(self) -> list[str]:
        return sorted(self._tools)
