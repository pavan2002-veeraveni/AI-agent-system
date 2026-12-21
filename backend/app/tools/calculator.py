from __future__ import annotations

import ast
import math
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
MAX_RESULT_DIGITS = 1000
MAX_MAGNITUDE = 10**MAX_RESULT_DIGITS


def _check_magnitude(val: int | float) -> None:
    if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
        raise ValidationError("Result is not a finite number.")
    if abs(val) > MAX_MAGNITUDE:
        raise ValidationError(
            f"Numeric result exceeds safety limit ({MAX_RESULT_DIGITS} digits)."
        )


def safe_calculate(expression: str) -> str:
    """
    Safely evaluate an arithmetic expression using Python AST parsing.
    Supports +, -, *, /, **, unary +/- and numeric constants only.
    Guards against chained exponentiation DoS and overflow. Never calls eval() or exec().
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
            _check_magnitude(node.value)
            return node.value
        if isinstance(node, ast.BinOp):
            op_type = type(node.op)
            if op_type not in _BINARY_OPS:
                raise SecurityViolationError(
                    f"Unsupported binary operator '{op_type.__name__}' in calculator."
                )
            left = _eval_node(node.left)
            right = _eval_node(node.right)
            if op_type is ast.Pow:
                if abs(right) > MAX_EXPONENT:
                    raise ValidationError(f"Exponent magnitude exceeds safety limit ({MAX_EXPONENT}).")
                if left != 0 and right > 0:
                    try:
                        est_digits = right * math.log10(abs(left))
                    except (ValueError, OverflowError) as exc:
                        raise ValidationError("Exponentiation exceeds safety limits.") from exc
                    if est_digits > MAX_RESULT_DIGITS:
                        raise ValidationError(
                            f"Exponentiation result would exceed {MAX_RESULT_DIGITS} digits."
                        )
            if op_type is ast.Div and right == 0:
                raise ValidationError("Division by zero is not permitted.")
            try:
                value = _BINARY_OPS[op_type](left, right)
            except (OverflowError, ZeroDivisionError, ValueError) as exc:
                raise ValidationError(f"Arithmetic error: {exc}") from exc
            _check_magnitude(value)
            return value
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
