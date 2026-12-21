from __future__ import annotations

from pathlib import Path
from typing import Any

from app.core.exceptions import SecurityViolationError
from app.core.logging import redact_secrets

SENSITIVE_ARG_KEYS = {"api_key", "apikey", "password", "secret", "token", "authorization"}


def resolve_safe_path(base_dir: Path, relative_path: str) -> Path:
    """
    Resolve a user/model-supplied path safely inside base_dir.
    Blocks absolute paths, directory traversal ('..'), null bytes, and symlink escapes.
    """
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise SecurityViolationError("File path must be a non-empty string.")
    if "\x00" in relative_path:
        raise SecurityViolationError("Null bytes are not permitted in file paths.")

    cleaned = relative_path.strip()
    candidate_input = Path(cleaned)
    if candidate_input.is_absolute():
        raise SecurityViolationError(
            f"Absolute paths are not permitted: '{cleaned}'."
        )

    base_resolved = base_dir.resolve()
    target = (base_resolved / candidate_input).resolve()

    try:
        target.relative_to(base_resolved)
    except ValueError as exc:
        raise SecurityViolationError(
            f"Path traversal blocked: '{cleaned}' escapes permitted directory."
        ) from exc

    return target


def sanitize_arguments(args: dict[str, Any] | None) -> dict[str, Any]:
    """Return a copy of tool arguments with sensitive fields redacted for logs/UI/traces."""
    if not args:
        return {}
    sanitized: dict[str, Any] = {}
    for key, value in args.items():
        if key.lower() in SENSITIVE_ARG_KEYS:
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, str):
            sanitized[key] = redact_secrets(value)
        elif isinstance(value, dict):
            sanitized[key] = sanitize_arguments(value)
        elif isinstance(value, list):
            sanitized[key] = [
                redact_secrets(v) if isinstance(v, str) else v for v in value
            ]
        else:
            sanitized[key] = value
    return sanitized
