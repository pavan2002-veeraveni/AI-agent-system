"""
Task 2 — Tools with Real Schemas.

Standalone module matching the Topic 1 assessment specification:
  - read_file(path)     : sandboxed read inside backend/workspace/ (no traversal)
  - word_count(text)    : whitespace-separated word count (length-bounded)
  - calculator(expr)    : hardened AST evaluator (NO eval/exec, nested-exponent DoS blocked)
  - remember(key, val)  : persistent PostgreSQL / JSON long-term memory write
  - recall(key)         : persistent PostgreSQL / JSON long-term memory read
  - TOOLS dict          : declares fn, args, desc, requires_approval for every tool
  - describe_tools()    : readable listing of all tools and required arguments
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.exceptions import SecurityViolationError, ToolExecutionError, ValidationError
from app.tools.calculator import safe_calculate
from app.tools.file_tools import count_words, read_workspace_file
from memory import recall, remember


def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression safely using Python AST parsing (never eval)."""
    return safe_calculate(expression)


def read_file(path: str) -> str:
    """Read a UTF-8 text file safely inside the sandboxed workspace directory."""
    try:
        return read_workspace_file(path)[:4000]
    except SecurityViolationError as exc:
        return f"denied: {exc.message}"
    except (ToolExecutionError, ValidationError) as exc:
        return f"error: {exc.message}"


def word_count(text: str) -> str:
    """Count whitespace-separated words."""
    return count_words(text)


TOOLS: dict[str, dict[str, Any]] = {
    "read_file": {
        "fn": read_file,
        "args": ["path"],
        "desc": "Read a UTF-8 text file inside the sandboxed workspace directory.",
        "requires_approval": False,
    },
    "word_count": {
        "fn": word_count,
        "args": ["text"],
        "desc": "Count whitespace-separated words.",
        "requires_approval": False,
    },
    "calculator": {
        "fn": calculator,
        "args": ["expression"],
        "desc": "Evaluate an arithmetic expression safely using AST (no eval).",
        "requires_approval": False,
    },
    "remember": {
        "fn": remember,
        "args": ["key", "value"],
        "desc": "Persist a durable fact into long-term memory across processes.",
        "requires_approval": False,
    },
    "recall": {
        "fn": recall,
        "args": ["key"],
        "desc": "Retrieve a durable fact by key from long-term memory.",
        "requires_approval": False,
    },
}


def describe_tools() -> str:
    """Return a readable list of registered tools, their required args, and descriptions."""
    return "\n".join(
        f"- {name}({', '.join(meta['args'])}): {meta['desc']}"
        for name, meta in TOOLS.items()
    )


if __name__ == "__main__":
    print(describe_tools())
