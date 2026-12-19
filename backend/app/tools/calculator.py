from __future__ import annotations

import ast
import math

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .base import Tool, ToolExecutionError, ToolPermission, ToolResult

_ALLOWED_BINARY_OPERATORS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow)
_ALLOWED_UNARY_OPERATORS = (ast.UAdd, ast.USub)


def _validate_node(node: ast.AST, node_count: list[int]) -> None:
    node_count[0] += 1
    if node_count[0] > 120:
        raise ValueError("Expression is too complex.")
    if isinstance(node, ast.Expression):
        _validate_node(node.body, node_count)
        return
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("Only numeric constants are allowed.")
        return
    if isinstance(node, ast.BinOp):
        if not isinstance(node.op, _ALLOWED_BINARY_OPERATORS):
            raise ValueError("Unsupported operator.")
        _validate_node(node.left, node_count)
        _validate_node(node.right, node_count)
        return
    if isinstance(node, ast.UnaryOp):
        if not isinstance(node.op, _ALLOWED_UNARY_OPERATORS):
            raise ValueError("Unsupported unary operator.")
        _validate_node(node.operand, node_count)
        return
    raise ValueError("Unsupported expression syntax.")


def _evaluate_node(node: ast.AST) -> int | float:
    if isinstance(node, ast.Expression):
        return _evaluate_node(node.body)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.UnaryOp):
        operand = _evaluate_node(node.operand)
        if isinstance(node.op, ast.USub):
            return -operand
        return +operand
    if isinstance(node, ast.BinOp):
        left = _evaluate_node(node.left)
        right = _evaluate_node(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise ToolExecutionError("Division by zero.")
            return left / right
        if isinstance(node.op, ast.FloorDiv):
            if right == 0:
                raise ToolExecutionError("Division by zero.")
            return left // right
        if isinstance(node.op, ast.Mod):
            if right == 0:
                raise ToolExecutionError("Division by zero.")
            return left % right
        if isinstance(node.op, ast.Pow):
            if abs(right) > 100:
                raise ToolExecutionError("Exponent is too large.")
            return left**right
    raise ToolExecutionError("Unsupported expression.")


class CalculatorInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expression: str = Field(
        min_length=1,
        max_length=500,
        description=(
            "Arithmetic expression using numbers, parentheses, and + - * / // % ** operators."
        ),
    )

    @field_validator("expression")
    @classmethod
    def validate_expression(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Expression must not be empty.")
        try:
            parsed = ast.parse(cleaned, mode="eval")
        except SyntaxError as exc:
            raise ValueError("Expression is not valid arithmetic syntax.") from exc
        _validate_node(parsed, [0])
        return cleaned


class CalculatorTool(Tool):
    name = "calculator"
    description = (
        "Safely evaluate a basic arithmetic expression. Use for exact calculations such as "
        "addition, subtraction, multiplication, division, modulo, and powers."
    )
    input_model = CalculatorInput
    permission = ToolPermission.READ_ONLY
    requires_approval = False
    timeout_seconds = 2.0

    async def execute(self, arguments: BaseModel) -> ToolResult:
        if not isinstance(arguments, CalculatorInput):
            raise ToolExecutionError("Invalid calculator arguments.")
        parsed = ast.parse(arguments.expression, mode="eval")
        result = _evaluate_node(parsed)
        if isinstance(result, float):
            if not math.isfinite(result):
                raise ToolExecutionError("Result is not finite.")
            if result.is_integer():
                result = int(result)
        clean_result = f"{result:g}" if isinstance(result, float) else str(result)
        return ToolResult(
            ok=True,
            content=f"{arguments.expression} = {clean_result}",
            data={"expression": arguments.expression, "result": result, "formatted": clean_result},
        )
