from __future__ import annotations

from app.core.config import get_settings
from app.core.exceptions import ValidationError
from app.core.security import resolve_safe_path
from app.tools.registry import ToolDefinition

MAX_WRITE_BYTES = 1_048_576


def write_artifact_file(path: str, content: str) -> str:
    """Safely write a UTF-8 file inside backend/artifacts/. Always requires explicit user approval."""
    if not isinstance(content, str):
        raise ValidationError("Argument 'content' must be a string.")
    encoded = content.encode("utf-8")
    if len(encoded) > MAX_WRITE_BYTES:
        raise ValidationError(f"Content size exceeds limit of {MAX_WRITE_BYTES} bytes.")

    settings = get_settings()
    target = resolve_safe_path(settings.resolved_artifacts_dir, path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    rel = target.relative_to(settings.resolved_artifacts_dir).as_posix()
    return f"Successfully wrote {len(encoded)} bytes to artifacts/{rel}."


def build_write_file_tool() -> ToolDefinition:
    return ToolDefinition(
        name="write_file",
        description="Write a generated output file inside the artifacts/ directory. Always requires explicit user approval before executing.",
        argument_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Relative output filename inside artifacts/, e.g. 'routing.csv'.",
                },
                "content": {
                    "type": "string",
                    "description": "UTF-8 file content to write.",
                },
            },
            "required": ["path", "content"],
            "additionalProperties": False,
        },
        func=write_artifact_file,
        requires_approval=True,
    )
