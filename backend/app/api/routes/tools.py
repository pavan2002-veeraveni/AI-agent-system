from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, get_tool_registry
from app.api.schemas import ToolExecuteRequest
from app.core.exceptions import (
    ApprovalRequiredError,
    NotFoundError,
    SecurityViolationError,
    ToolTimeoutError,
    ValidationError,
)
from app.database.repositories.repos import GuardrailRepository, ToolRepository
from app.tools.registry import ToolRegistry

router = APIRouter(prefix="/tools", tags=["Tools Registry (L2)"])


@router.get("")
def list_tools(
    db: Session = Depends(get_db),
    registry: ToolRegistry = Depends(get_tool_registry),
) -> list[dict]:
    counts = ToolRepository(db).execution_counts()
    return [
        {**t.to_dict(), "execution_count": counts.get(t.name, 0)}
        for t in registry.list_tools()
    ]


@router.get("/{name}")
def get_tool(
    name: str,
    db: Session = Depends(get_db),
    registry: ToolRegistry = Depends(get_tool_registry),
) -> dict:
    tool = registry.get(name)
    if not tool:
        raise NotFoundError(f"Tool '{name}' not found.")
    counts = ToolRepository(db).execution_counts()
    return {**tool.to_dict(), "execution_count": counts.get(tool.name, 0)}


@router.post("/{name}/execute")
async def execute_tool(
    name: str,
    payload: ToolExecuteRequest,
    db: Session = Depends(get_db),
    registry: ToolRegistry = Depends(get_tool_registry),
) -> dict:
    if not registry.get(name):
        raise NotFoundError(f"Tool '{name}' not found.")
    guardrails = GuardrailRepository(db)
    try:
        output = await registry.execute(
            name,
            payload.arguments,
            db=db,
            run_id=payload.run_id,
            approval_id=payload.approval_id,
        )
        return {"tool_name": name, "status": "success", "output": output}
    except ApprovalRequiredError:
        raise
    except SecurityViolationError as exc:
        guardrails.record(
            run_id=payload.run_id,
            event_type="security_violation",
            severity="critical",
            description=f"Direct tool call blocked for '{name}': {exc.message}",
        )
        raise
    except ValidationError as exc:
        guardrails.record(
            run_id=payload.run_id,
            event_type="schema_validation",
            severity="warning",
            description=f"Direct tool schema violation for '{name}': {exc.message}",
        )
        raise
    except ToolTimeoutError as exc:
        guardrails.record(
            run_id=payload.run_id,
            event_type="tool_timeout",
            severity="warning",
            description=f"Direct tool timeout for '{name}': {exc.message}",
        )
        raise
