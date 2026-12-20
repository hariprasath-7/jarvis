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
from .context import (
    ToolContext,
    get_current_owner_scope,
    get_current_tool_context,
    reset_current_tool_context,
    set_current_tool_context,
)
from .datetime_tool import DateTimeTool
from .daymark_tools import (
    DaymarkGetProjectTool,
    DaymarkGetTaskTool,
    DaymarkListProjectMilestonesTool,
    DaymarkListProjectsTool,
    DaymarkListTasksTool,
    build_daymark_tools,
)
from .executor import ToolExecutionRecord, ToolExecutor
from .registry import ToolRegistry
from .text_analyzer import TextAnalyzerTool


def build_default_registry(daymark_service=None) -> ToolRegistry:
    registry = ToolRegistry()
    for tool in (CalculatorTool(), DateTimeTool(), TextAnalyzerTool()):
        registry.register(tool)
    if daymark_service is not None:
        for tool in build_daymark_tools(daymark_service):
            registry.register(tool)
    return registry


__all__ = [
    "ApprovalRequiredError",
    "CalculatorTool",
    "DateTimeTool",
    "DaymarkGetProjectTool",
    "DaymarkGetTaskTool",
    "DaymarkListProjectMilestonesTool",
    "DaymarkListProjectsTool",
    "DaymarkListTasksTool",
    "TextAnalyzerTool",
    "Tool",
    "ToolContext",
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
    "build_daymark_tools",
    "build_default_registry",
    "get_current_owner_scope",
    "get_current_tool_context",
    "reset_current_tool_context",
    "set_current_tool_context",
]
