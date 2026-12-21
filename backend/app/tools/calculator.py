from __future__ import annotations

import ast
import operator
from typing import Any

from app.core.exceptions import SecurityViolationError, ValidationError
from app.tools.registry import ToolDefinition

_BINARY_OPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}

_UNARY_OPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

MAX_EXPONENT = 1000


def safe_calculate(expression: str) -> str:
    """
    Safely evaluate an arithmetic expression using Python AST parsing.
    Supports +, -, *, /, **, unary +/- and numeric constants only.
    Never calls eval() or exec().
    """
    if not isinstance(expression, str) or not expression.strip():
        raise ValidationError("Expression must be a non-empty string.")
    expr = expression.strip()
    if len(expr) > 500:
        raise ValidationError("Expression exceeds maximum length of 500 characters.")

    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise ValidationError(f"Invalid arithmetic syntax: '{expr}'.") from exc

    def _eval_node(node: ast.AST) -> int | float:
        if isinstance(node, ast.Expression):
            return _eval_node(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise SecurityViolationError(
                    f"Unsupported constant type in calculator expression: {type(node.value).__name__}."
                )
            return node.value
        if isinstance(node, ast.BinOp):
            op_type = type(node.op)
            if op_type not in _BINARY_OPS:
                raise SecurityViolationError(
                    f"Unsupported binary operator '{op_type.__name__}' in calculator."
                )
            left = _eval_node(node.left)
            right = _eval_node(node.right)
            if op_type is ast.Pow and abs(right) > MAX_EXPONENT:
                raise ValidationError(f"Exponent magnitude exceeds safety limit ({MAX_EXPONENT}).")
            if op_type is ast.Div and right == 0:
                raise ValidationError("Division by zero is not permitted.")
            return _BINARY_OPS[op_type](left, right)
        if isinstance(node, ast.UnaryOp):
            op_type = type(node.op)
            if op_type not in _UNARY_OPS:
                raise SecurityViolationError(
                    f"Unsupported unary operator '{op_type.__name__}' in calculator."
                )
            return _UNARY_OPS[op_type](_eval_node(node.operand))
        raise SecurityViolationError(
            f"Unsupported expression construct '{type(node).__name__}' rejected by AST calculator."
        )

    result = _eval_node(tree)
    if isinstance(result, float) and result.is_integer():
        return str(int(result))
    return str(result)


def build_calculator_tool() -> ToolDefinition:
    return ToolDefinition(
        name="calculator",
        description="Safely evaluate an arithmetic expression (+, -, *, /, **, unary -) using Python AST parsing.",
        argument_schema={
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Arithmetic expression to evaluate, e.g. '2**10' or '1250 + 450'.",
                }
            },
            "required": ["expression"],
            "additionalProperties": False,
        },
        func=safe_calculate,
        requires_approval=False,
    )
