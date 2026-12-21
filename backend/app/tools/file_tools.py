from __future__ import annotations

from app.core.config import get_settings
from app.core.exceptions import ToolExecutionError, ValidationError
from app.core.security import resolve_safe_path
from app.tools.registry import ToolDefinition


def read_workspace_file(path: str) -> str:
    """Safely read a UTF-8 text file inside the permitted workspace directory."""
    settings = get_settings()
    target = resolve_safe_path(settings.resolved_workspace_dir, path)
    if not target.exists() or not target.is_file():
        raise ToolExecutionError(f"File '{path}' was not found in the workspace.")
    file_size = target.stat().st_size
    if file_size > settings.max_file_read_bytes:
        raise ValidationError(
            f"File '{path}' ({file_size} bytes) exceeds maximum read limit of {settings.max_file_read_bytes} bytes."
        )
    return target.read_text(encoding="utf-8")


MAX_WORD_COUNT_CHARS = 1_000_000


def count_words(text: str) -> str:
    """Count whitespace-separated words in the supplied text."""
    if not isinstance(text, str):
        raise ValidationError("Argument 'text' must be a string.")
    if len(text) > MAX_WORD_COUNT_CHARS:
        raise ValidationError(
            f"Input text exceeds maximum length of {MAX_WORD_COUNT_CHARS} characters."
        )
    return str(len(text.split()))


def build_read_file_tool() -> ToolDefinition:
    return ToolDefinition(
        name="read_file",
        description="Read a UTF-8 text file from the sandboxed workspace directory. Blocks path traversal and oversized files.",
        argument_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Relative file path inside workspace/, e.g. 'notes.txt'.",
                }
            },
            "required": ["path"],
            "additionalProperties": False,
        },
        func=read_workspace_file,
        requires_approval=False,
    )


def build_word_count_tool() -> ToolDefinition:
    return ToolDefinition(
        name="word_count",
        description="Count whitespace-separated words in a text string and return the numerical count.",
        argument_schema={
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "description": "Text content whose words will be counted.",
                }
            },
            "required": ["text"],
            "additionalProperties": False,
        },
        func=count_words,
        requires_approval=False,
    )
