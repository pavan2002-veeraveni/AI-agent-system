from __future__ import annotations

from typing import Callable

from sqlalchemy.orm import Session

from app.memory.long_term import LongTermMemory
from app.tools.registry import ToolDefinition


def build_memory_tools(session_factory: Callable[[], Session]) -> list[ToolDefinition]:
    """Build PostgreSQL-backed remember and recall tools."""

    def remember_fact(
        key: str,
        value: str,
        memory_type: str = "fact",
        scope: str = "global",
        allow_overwrite: bool = True,
    ) -> str:
        db = session_factory()
        try:
            record = LongTermMemory(db).remember(
                key=key,
                value=value,
                memory_type=memory_type,
                scope=scope,
                allow_overwrite=allow_overwrite,
            )
            return f"Remembered '{record.memory_key}' = '{record.memory_value}' (type={record.memory_type}, scope={record.scope})."
        finally:
            db.close()

    def recall_fact(key: str) -> str:
        db = session_factory()
        try:
            record = LongTermMemory(db).recall(key=key)
            if record is None:
                return f"No memory found for key '{key}'."
            return f"{record.memory_key}: {record.memory_value} (updated {record.updated_at.isoformat()})"
        finally:
            db.close()

    remember_tool = ToolDefinition(
        name="remember",
        description="Persist a durable key-value fact into PostgreSQL long-term memory across restarts.",
        argument_schema={
            "type": "object",
            "properties": {
                "key": {"type": "string", "minLength": 1, "description": "Unique memory key."},
                "value": {"type": "string", "minLength": 1, "description": "Value to store."},
                "memory_type": {
                    "type": "string",
                    "description": "Category such as fact, preference, or project.",
                },
                "scope": {"type": "string", "description": "Scope such as global or conversation id."},
                "allow_overwrite": {
                    "type": "boolean",
                    "description": "Whether an existing key may be updated.",
                },
            },
            "required": ["key", "value"],
            "additionalProperties": False,
        },
        func=remember_fact,
        requires_approval=False,
    )

    recall_tool = ToolDefinition(
        name="recall",
        description="Retrieve a durable fact by key from PostgreSQL long-term memory.",
        argument_schema={
            "type": "object",
            "properties": {
                "key": {"type": "string", "minLength": 1, "description": "Memory key to look up."},
            },
            "required": ["key"],
            "additionalProperties": False,
        },
        func=recall_fact,
        requires_approval=False,
    )

    return [remember_tool, recall_tool]
