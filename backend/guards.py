"""
Task 5 — Robustness and Guardrails.

Standalone module matching the Topic 1 assessment specification with all 6 controls:
  1. Step limit (MAX_STEPS constant)
  2. Timeout (call_with_timeout — isolated process kill for blocking callables)
  3. Retry (with_retry — up to 3 attempts with exponential backoff)
  4. Schema check (validate_args — rejects missing required args before execution)
  5. Confirmation (require_confirmation — explicit user approval for write/delete)
  6. Secret hygiene (redact_secrets + environment-only API keys)
"""
from __future__ import annotations

import functools
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable

BACKEND_ROOT = Path(__file__).resolve().parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.exceptions import ToolTimeoutError
from app.core.logging import redact_secrets
from app.guards.timeout import run_callable_in_isolated_process

logger = logging.getLogger(__name__)

MAX_STEPS = int(os.environ.get("MAX_STEPS", "8"))


def with_retry(attempts: int = 3, base: float = 0.8) -> Callable[..., Any]:
    """Retry a callable up to `attempts` times with exponential backoff."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            for i in range(attempts):
                try:
                    return fn(*args, **kwargs)
                except Exception as exc:
                    if i == attempts - 1:
                        raise
                    delay = round(base * (2**i), 4)
                    print(f"[retry {i + 1}/{attempts}] {type(exc).__name__}: {redact_secrets(str(exc))} (sleep {delay}s)")
                    time.sleep(delay)

        return wrapper

    return decorator


def call_with_timeout(
    fn: Callable[..., Any],
    kwargs: dict[str, Any],
    seconds: float = 5.0,
) -> str:
    """
    Execute a synchronous tool function in an isolated OS process with a hard timeout.
    Forcibly terminates hanging/blocking calls if they exceed `seconds`.
    """
    try:
        return str(run_callable_in_isolated_process(fn, kwargs, seconds, getattr(fn, "__name__", "tool")))
    except ToolTimeoutError:
        msg = f"timeout after {seconds}s"
        print(f"[timeout] {getattr(fn, '__name__', 'tool')}: {msg}")
        return msg


def validate_args(tool_name: str, args: Any, required: list[str]) -> str | None:
    """Validate that tool arguments are a dict containing all required keys."""
    if not isinstance(args, dict):
        msg = f"Invalid args for {tool_name}: expected JSON object"
        print(f"[schema_check] {msg}")
        return msg
    missing = [k for k in required if k not in args]
    if missing:
        msg = f"Missing args for {tool_name}: {missing}"
        print(f"[schema_check] {msg}")
        return msg
    return None


def require_confirmation(
    action: str,
    args: dict[str, Any],
    *,
    auto_approve: bool | None = None,
) -> bool:
    """
    Require explicit user confirmation before executing any write or delete operation.
    Pass auto_approve=False/True only in non-interactive automated tests.
    """
    print(f"[confirmation required] action={action} args={args}")
    if auto_approve is not None:
        decision = "y" if auto_approve else "n"
        print(f"[confirmation decision] {decision} (explicit parameter)")
        return auto_approve
    if not sys.stdin.isatty():
        print("[confirmation denied] Non-interactive session without explicit approval.")
        return False
    reply = input(f"Approve '{action}' with {args}? [y/N]: ").strip().lower()
    return reply in {"y", "yes"}


__all__ = [
    "MAX_STEPS",
    "with_retry",
    "call_with_timeout",
    "validate_args",
    "require_confirmation",
    "redact_secrets",
]
