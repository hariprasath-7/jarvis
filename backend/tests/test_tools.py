from __future__ import annotations

import asyncio

import pytest
from pydantic import BaseModel, ConfigDict, Field

from app.database import Database
from app.services.conversations import ConversationService
from app.services.traces import TraceService
from app.tools import (
    CalculatorTool,
    DateTimeTool,
    TextAnalyzerTool,
    Tool,
    ToolExecutionError,
    ToolExecutor,
    ToolPermission,
    ToolRegistrationError,
    ToolRegistry,
    ToolResult,
    UnknownToolError,
    build_default_registry,
)


def _run(coro):
    return asyncio.run(coro)


class SlowInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    delay: float = Field(default=0.2, ge=0, le=5)


class SlowTool(Tool):
    name = "slow_tool"
    description = "A test tool that sleeps."
    input_model = SlowInput
    permission = ToolPermission.READ_ONLY
    timeout_seconds = 0.05

    async def execute(self, arguments: BaseModel) -> ToolResult:
        await asyncio.sleep(arguments.delay)
        return ToolResult(ok=True, content="finished", data={"delay": arguments.delay})


class ApprovalInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: str = "default"


class ApprovalTool(Tool):
    name = "approval_tool"
    description = "A test write tool that needs approval."
    input_model = ApprovalInput
    permission = ToolPermission.WRITE
    requires_approval = True

    def __init__(self) -> None:
        self.executed = 0

    async def execute(self, arguments: BaseModel) -> ToolResult:
        self.executed += 1
        return ToolResult(
            ok=True, content=f"wrote {arguments.value}", data={"value": arguments.value}
        )


class FailingTool(Tool):
    name = "failing_tool"
    description = "A test tool that fails."
    input_model = ApprovalInput

    async def execute(self, arguments: BaseModel) -> ToolResult:
        raise ToolExecutionError("Expected failure.")


class UnexpectedFailingTool(Tool):
    name = "unexpected_failing_tool"
    description = "A test tool that raises an unexpected exception."
    input_model = ApprovalInput

    async def execute(self, arguments: BaseModel) -> ToolResult:
        raise RuntimeError("secret internal detail")


class CustomInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: int


class CustomTool(Tool):
    name = "custom_tool"
    description = "Independently registered test tool."
    input_model = CustomInput
    permission = ToolPermission.READ_ONLY

    async def execute(self, arguments: BaseModel) -> ToolResult:
        return ToolResult(ok=True, content=str(arguments.value), data={"value": arguments.value})


def test_default_registry_discovery_and_sorted_order():
    registry = build_default_registry()
    assert registry.names() == ["calculator", "current_datetime", "text_analyzer"]
    definitions = registry.definitions()
    assert [definition.name for definition in definitions] == registry.names()
    for definition in definitions:
        assert definition.description
        assert "properties" in definition.parameters
        assert definition.permission == ToolPermission.READ_ONLY
        assert definition.requires_approval is False
    assert registry.has("calculator")
    assert isinstance(registry.get("calculator"), CalculatorTool)
    assert isinstance(registry.get("current_datetime"), DateTimeTool)
    assert isinstance(registry.get("text_analyzer"), TextAnalyzerTool)


def test_registry_rejects_duplicate_and_invalid_tools():
    registry = build_default_registry()
    with pytest.raises(ToolRegistrationError, match="already registered"):
        registry.register(CalculatorTool())

    class EmptyName(Tool):
        name = " "
        description = "Missing name"
        input_model = CustomInput

        async def execute(self, arguments: BaseModel) -> ToolResult:
            return ToolResult(ok=True, content="")

    class MissingDescription(Tool):
        name = "missing_desc"
        description = ""
        input_model = CustomInput

        async def execute(self, arguments: BaseModel) -> ToolResult:
            return ToolResult(ok=True, content="")

    class BadInput(Tool):
        name = "bad_input"
        description = "Bad input model"
        input_model = object  # type: ignore[assignment]

        async def execute(self, arguments: BaseModel) -> ToolResult:
            return ToolResult(ok=True, content="")

    with pytest.raises(ToolRegistrationError):
        registry.register(EmptyName())
    with pytest.raises(ToolRegistrationError):
        registry.register(MissingDescription())
    with pytest.raises(ToolRegistrationError):
        registry.register(BadInput())
    with pytest.raises(ToolRegistrationError):
        registry.register(object())  # type: ignore[arg-type]


def test_independent_tool_registration_does_not_modify_registry_code():
    registry = ToolRegistry()
    tool = CustomTool()
    registry.register(tool)
    assert registry.get("custom_tool") is tool
    with pytest.raises(UnknownToolError):
        registry.get("missing")
    record = _run(ToolExecutor(registry).execute("custom_tool", {"value": 42}))
    assert record.status == "success"
    assert record.result is not None
    assert record.result.data == {"value": 42}


def test_calculator_correctness():
    executor = ToolExecutor(build_default_registry())

    async def run(expression: str):
        return await executor.execute("calculator", {"expression": expression})

    assert _run(run("17 * 23")).result.data["result"] == 391
    assert _run(run("(2 + 3) * 4")).result.data["result"] == 20
    assert _run(run("7 / 2")).result.data["result"] == 3.5
    assert _run(run("7 // 2")).result.data["result"] == 3
    assert _run(run("2 ** 10")).result.data["result"] == 1024
    assert _run(run("-5 + 2")).result.data["result"] == -3
    assert _run(run("10 % 3")).result.data["result"] == 1
    record = _run(run("6 * 7"))
    assert record.result.content == "6 * 7 = 42"
    assert record.status == "success"


@pytest.mark.parametrize(
    "expression",
    [
        "__import__('os').system('echo hacked')",
        "open('/etc/passwd').read()",
        "().__class__.__bases__",
        "'a' * 3",
        "[1, 2, 3]",
        "True + 1",
        "1 if 1 else 2",
        "unknown_name + 1",
        "lambda: 1",
        "1 << 2",
        "not True",
        "5 & 3",
        "1 / 0",
        "1 // 0",
        "1 % 0",
        "2 ** 101",
        "x = 1",
        " + ".join(["1"] * 130),
        "",
        "   ",
    ],
)
def test_calculator_rejects_unsafe_or_invalid_expressions(expression: str):
    executor = ToolExecutor(build_default_registry())
    record = _run(executor.execute("calculator", {"expression": expression}))
    assert record.status in {"invalid_arguments", "error"}
    assert record.result is None
    assert record.error


def test_calculator_rejects_extra_fields():
    executor = ToolExecutor(build_default_registry())
    record = _run(executor.execute("calculator", {"expression": "1+1", "extra": "nope"}))
    assert record.status == "invalid_arguments"


def test_datetime_tool_returns_current_time_and_timezone():
    executor = ToolExecutor(build_default_registry())
    record = _run(executor.execute("current_datetime", {"timezone_name": "UTC"}))
    assert record.status == "success"
    assert record.result is not None
    data = record.result.data
    assert data["timezone"] == "UTC"
    assert data["utc_offset"] == "+00:00"
    assert "utc_iso" in data and "local_iso" in data
    assert "date" in data and "time" in data
    assert "Current local time" in record.result.content

    local = _run(executor.execute("current_datetime", {}))
    assert local.status == "success"
    assert local.result is not None
    assert "utc_iso" in local.result.data

    invalid = _run(executor.execute("current_datetime", {"timezone_name": "Mars/Olympus"}))
    assert invalid.status == "invalid_arguments"


def test_text_analyzer_statistics():
    executor = ToolExecutor(build_default_registry())
    text = "Hello world. Hello JARVIS!\n\nSecond paragraph here."
    record = _run(executor.execute("text_analyzer", {"text": text}))
    assert record.status == "success"
    assert record.result is not None
    data = record.result.data
    assert data["word_count"] == 7
    assert data["character_count"] == len(text)
    assert data["sentence_count"] == 3
    assert data["paragraph_count"] == 2
    assert data["line_count"] == 3
    assert data["unique_word_count"] == 6
    assert data["unique_word_count"] < data["word_count"]
    assert data["average_word_length"] > 0

    blank = _run(executor.execute("text_analyzer", {"text": "   "}))
    assert blank.status == "invalid_arguments"


def test_executor_unknown_tool_and_validation_do_not_execute():
    registry = build_default_registry()
    custom = CustomTool()
    registry.register(custom)
    executor = ToolExecutor(registry)

    unknown = _run(executor.execute("does_not_exist", {"value": 1}))
    assert unknown.status == "unknown_tool"
    assert "Unknown tool" in (unknown.error or "")

    invalid = _run(executor.execute("custom_tool", {"value": "bad", "extra": True}))
    assert invalid.status == "invalid_arguments"

    missing = _run(executor.execute("custom_tool", {}))
    assert missing.status == "invalid_arguments"


def test_executor_permission_and_approval_boundary():
    registry = build_default_registry()
    approval_tool = ApprovalTool()
    registry.register(approval_tool)
    executor = ToolExecutor(registry)

    denied = _run(executor.execute("approval_tool", {"value": "x"}))
    assert denied.status == "approval_required"
    assert denied.permission == "write"
    assert approval_tool.executed == 0

    approved = _run(executor.execute("approval_tool", {"value": "x"}, approved=True))
    assert approved.status == "success"
    assert approval_tool.executed == 1
    assert approved.result is not None
    assert approved.result.content == "wrote x"


def test_executor_timeout_and_safe_errors():
    registry = build_default_registry()
    registry.register(SlowTool())
    registry.register(FailingTool())
    registry.register(UnexpectedFailingTool())
    executor = ToolExecutor(registry)

    timed_out = _run(executor.execute("slow_tool", {"delay": 0.2}, request_id="r1"))
    assert timed_out.status == "timeout"
    assert timed_out.result is None
    assert "timed out" in (timed_out.error or "").lower()
    assert timed_out.request_id == "r1"

    failed = _run(executor.execute("failing_tool", {"value": "x"}))
    assert failed.status == "error"
    assert failed.error == "Expected failure."

    unexpected = _run(executor.execute("unexpected_failing_tool", {"value": "x"}))
    assert unexpected.status == "error"
    assert "secret internal detail" not in (unexpected.error or "")
    assert "failed during execution" in (unexpected.error or "")


def test_executor_records_timestamps_and_duration():
    executor = ToolExecutor(build_default_registry())
    record = _run(executor.execute("calculator", {"expression": "2+2"}, conversation_id="c1"))
    assert record.started_at.tzinfo is not None
    assert record.completed_at.tzinfo is not None
    assert record.completed_at >= record.started_at
    assert record.duration_ms >= 0
    assert record.arguments == {"expression": "2+2"}
    assert record.permission == "read_only"
    assert record.status == "success"


def test_trace_service_persists_traces_with_conversation(tmp_path):
    db = Database(f"sqlite:///{tmp_path / 'traces.db'}")
    db.create_schema()
    executor = ToolExecutor(build_default_registry())

    with db.session() as session:
        conversations = ConversationService(session, "test-owner")
        conversation = conversations.create("Trace test")
        conversation_id = conversation.id

    record = _run(
        executor.execute(
            "calculator",
            {"expression": "3 * 3"},
            request_id="req-1",
            conversation_id=conversation_id,
        )
    )
    with db.session() as session:
        trace = TraceService(session, "test-owner").record(record)
        assert trace.tool_name == "calculator"
        assert trace.status == "success"
        assert trace.request_id == "req-1"
        assert trace.duration_ms >= 0
        assert trace.result is not None
        assert trace.result["data"]["result"] == 9

    with db.session() as session:
        conversations = ConversationService(session, "test-owner")
        traces = conversations.tool_executions(conversation_id)
        assert len(traces) == 1
        assert traces[0].tool_name == "calculator"

        detail = conversations.get(conversation_id)
        assert len(detail.tool_executions) == 1
        conversations.clear_messages(conversation_id)
        assert conversations.tool_executions(conversation_id) == []
    db.dispose()
