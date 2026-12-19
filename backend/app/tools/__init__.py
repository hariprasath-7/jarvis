"""Read-only, model-callable tools for the JARVIS agent runtime."""

from .base import (
    ApprovalRequiredError,
    Tool,
    ToolDefinition,
    ToolError,
    ToolExecutionError,
    ToolPermission,
    ToolRegistrationError,
    ToolResult,
    UnknownToolError,
)
from .calculator import CalculatorTool
from .datetime_tool import DateTimeTool
from .executor import ToolExecutionRecord, ToolExecutor
from .registry import ToolRegistry
from .text_analyzer import TextAnalyzerTool


def build_default_registry() -> ToolRegistry:
    registry = ToolRegistry()
    for tool in (CalculatorTool(), DateTimeTool(), TextAnalyzerTool()):
        registry.register(tool)
    return registry


__all__ = [
    "ApprovalRequiredError",
    "CalculatorTool",
    "DateTimeTool",
    "TextAnalyzerTool",
    "Tool",
    "ToolDefinition",
    "ToolError",
    "ToolExecutionError",
    "ToolExecutionRecord",
    "ToolExecutor",
    "ToolPermission",
    "ToolRegistrationError",
    "ToolRegistry",
    "ToolResult",
    "UnknownToolError",
    "build_default_registry",
]
