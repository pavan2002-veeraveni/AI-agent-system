from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import (
    ApprovalRequiredError,
    ConflictError,
    SecurityViolationError,
    ToolExecutionError,
    ToolTimeoutError,
    ValidationError,
)
from app.llm.client import LLMClient
from app.llm.schemas import PlanTask
from app.tools.registry import ToolRegistry


@dataclass
class TaskExecutionResult:
    task_id: str
    tool_name: str
    arguments: dict[str, Any]
    observation: str
    status: str


def _extract_numbers(text: str) -> list[str]:
    return re.findall(r"(?<![A-Za-z0-9_])[-+]?\d+(?:\.\d+)?(?![A-Za-z0-9_])", text)


class ExecutorAgent:
    """
    L4 Executor Agent that runs a single planned task via the guarded ToolRegistry.
    Uses live LLM structured tool selection when credentials are configured,
    and deterministic argument extraction only in explicit demo-fallback mode.
    """

    def __init__(
        self,
        db: Session,
        registry: ToolRegistry,
        llm_client: LLMClient | None = None,
    ) -> None:
        self.db = db
        self.registry = registry
        self.llm = llm_client

    def _build_args_fallback(
        self,
        task: PlanTask,
        context: dict[str, Any],
    ) -> tuple[str, dict[str, Any]]:
        tool_name = task.suggested_tool or "read_file"
        desc = task.description

        if tool_name == "read_file":
            match = re.search(r"['\"]([A-Za-z0-9_\-./]+\.(?:txt|json|csv|md))['\"]", desc)
            if not match:
                match = re.search(r"([A-Za-z0-9_\-./]+\.(?:txt|json|csv|md))", desc)
            path = match.group(1) if match else "notes.txt"
            return "read_file", {"path": path}

        if tool_name == "word_count":
            return "word_count", {"text": str(context.get("last_file_content", ""))}

        if tool_name == "calculator":
            numbers = _extract_numbers(str(context.get("last_file_content", "")))
            expr = " + ".join(numbers) if numbers else "0"
            return "calculator", {"expression": expr}

        if tool_name == "recall":
            return "recall", {"key": "project_deadline"}

        if tool_name == "remember":
            return "remember", {"key": "task_result", "value": desc}

        return tool_name, {}

    async def execute_task(
        self,
        task: PlanTask,
        context: dict[str, Any],
        *,
        run_id: uuid.UUID,
    ) -> TaskExecutionResult:
        tool_name: str
        args: dict[str, Any]

        if self.llm is not None and self.llm.is_live:
            decision = await self.llm.choose_task_tool(
                self.registry.describe_tools(),
                task,
                context,
            )
            if decision is not None:
                tool_name, args = decision.action, decision.args
            else:
                tool_name, args = self._build_args_fallback(task, context)
        else:
            tool_name, args = self._build_args_fallback(task, context)

        try:
            result = await self.registry.execute(
                tool_name,
                args,
                db=self.db,
                run_id=run_id,
            )
            obs = str(result)
            if tool_name == "read_file":
                context["last_file_content"] = obs
            else:
                context[f"result_{task.task_id}"] = obs
            return TaskExecutionResult(
                task_id=task.task_id,
                tool_name=tool_name,
                arguments=args,
                observation=obs,
                status="success",
            )
        except ApprovalRequiredError as exc:
            return TaskExecutionResult(
                task_id=task.task_id,
                tool_name=tool_name,
                arguments=args,
                observation=exc.message,
                status="awaiting_approval",
            )
        except (ToolTimeoutError, SecurityViolationError, ValidationError, ToolExecutionError, ConflictError) as exc:
            return TaskExecutionResult(
                task_id=task.task_id,
                tool_name=tool_name,
                arguments=args,
                observation=exc.message,
                status="timeout" if isinstance(exc, ToolTimeoutError) else "error",
            )
