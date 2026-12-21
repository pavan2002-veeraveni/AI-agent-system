from __future__ import annotations

from typing import Any

from jsonschema import Draft202012Validator, ValidationError as JsonSchemaError

from app.core.exceptions import ValidationError


def validate_tool_arguments(
    tool_name: str,
    schema: dict[str, Any],
    arguments: Any,
) -> dict[str, Any]:
    """Validate tool arguments strictly against the tool's JSON Schema."""
    if not isinstance(arguments, dict):
        raise ValidationError(
            f"Tool '{tool_name}' arguments must be a JSON object.",
            details={"tool_name": tool_name},
        )

    strict_schema = dict(schema)
    strict_schema.setdefault("additionalProperties", False)
    validator = Draft202012Validator(strict_schema)
    errors = sorted(validator.iter_errors(arguments), key=lambda e: list(e.path))
    if errors:
        messages = [err.message for err in errors]
        raise ValidationError(
            f"Schema validation failed for tool '{tool_name}': {'; '.join(messages)}",
            details={"tool_name": tool_name, "errors": messages},
        )
    return arguments
