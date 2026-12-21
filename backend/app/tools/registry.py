from __future__ import annotations

import asyncio
import inspect
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.core.exceptions import SecurityViolationError, ToolExecutionError, ValidationError
from app.guards.approval import ApprovalGuard
from app.guards.timeout import run_with_timeout
from app.guards.validation import validate_tool_arguments


@dataclass
class ToolDefinition:
    name: str
    description: str
    argument_schema: dict[str, Any]
    func: Callable[..., Any]
    requires_approval: bool = False
    is_enabled: bool = True
    timeout_seconds: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "argument_schema": self.argument_schema,
            "required": self.argument_schema.get("required", []),
            "requires_approval": self.requires_approval,
            "is_enabled": self.is_enabled,
            "timeout_seconds": self.timeout_seconds,
        }


class ToolRegistry:
    """Typed registry of executable agent tools with schema validation, timeout, and approval enforcement."""

    def __init__(self, default_timeout_seconds: float = 5.0) -> None:
        self._tools: dict[str, ToolDefinition] = {}
        self.default_timeout_seconds = default_timeout_seconds

    def register(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def list_tools(self) -> list[ToolDefinition]:
        return list(self._tools.values())

    def describe_tools(self) -> str:
        """Generate a human/LLM-readable summary of all enabled tools and their JSON schemas."""
        lines: list[str] = []
        for tool in self._tools.values():
            if not tool.is_enabled:
                continue
            approval_tag = " [REQUIRES APPROVAL]" if tool.requires_approval else ""
            required = ", ".join(tool.argument_schema.get("required", [])) or "none"
            lines.append(
                f"- {tool.name}{approval_tag}: {tool.description}\n"
                f"  required: [{required}]\n"
                f"  schema: {tool.argument_schema}"
            )
        return "\n".join(lines)

    def validate(self, tool_name: str, arguments: Any) -> ToolDefinition:
        tool = self._tools.get(tool_name)
        if tool is None:
            raise ValidationError(
                f"Unknown tool '{tool_name}'. Available tools: {', '.join(sorted(self._tools))}.",
                details={"tool_name": tool_name},
            )
        if not tool.is_enabled:
            raise ToolExecutionError(f"Tool '{tool_name}' is currently disabled.")
        validate_tool_arguments(tool_name, tool.argument_schema, arguments)
        return tool

    async def execute(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        *,
        db: Session | None = None,
        run_id: uuid.UUID | None = None,
        approval_id: uuid.UUID | None = None,
        timeout_override: float | None = None,
    ) -> Any:
        tool = self.validate(tool_name, arguments)

        if tool.requires_approval:
            if db is None:
                raise SecurityViolationError(
                    f"Tool '{tool_name}' requires explicit approval backed by a database session."
                )
            ApprovalGuard(db).require_approval(
                tool_name=tool.name,
                requested_action=f"Execute '{tool.name}' with validated arguments",
                arguments=arguments,
                run_id=run_id,
                approval_id=approval_id,
            )

        effective_timeout = timeout_override or tool.timeout_seconds or self.default_timeout_seconds

        async def _call() -> Any:
            if inspect.iscoroutinefunction(tool.func):
                return await tool.func(**arguments)
            return await asyncio.to_thread(tool.func, **arguments)

        return await run_with_timeout(_call, effective_timeout, tool.name)
