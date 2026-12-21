from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, get_tool_registry
from app.core.exceptions import ConflictError, NotFoundError
from app.database.models.entities import ApprovalRequest
from app.database.repositories.repos import (
    AgentRunRepository,
    ApprovalRepository,
    GuardrailRepository,
)
from app.scenarios.support_ticket_router import SupportTicketRouterScenario
from app.tools.registry import ToolRegistry

router = APIRouter(prefix="/approvals", tags=["Approvals"])


def _serialize_approval(req: ApprovalRequest) -> dict:
    return {
        "id": str(req.id),
        "run_id": str(req.run_id) if req.run_id else None,
        "tool_name": req.tool_name,
        "requested_action": req.requested_action,
        "arguments": req.arguments,
        "status": req.status,
        "requested_at": req.requested_at.isoformat() if req.requested_at else None,
        "resolved_at": req.resolved_at.isoformat() if req.resolved_at else None,
    }


@router.get("/pending")
def list_pending_approvals(db: Session = Depends(get_db)) -> list[dict]:
    items = ApprovalRepository(db).list_by_status("pending")
    return [_serialize_approval(i) for i in items]


@router.get("")
def list_all_approvals(
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict]:
    items = ApprovalRepository(db).list_by_status(status)
    return [_serialize_approval(i) for i in items]


@router.post("/{approval_id}/approve")
async def approve_request(
    approval_id: uuid.UUID,
    db: Session = Depends(get_db),
    registry: ToolRegistry = Depends(get_tool_registry),
) -> dict:
    approvals = ApprovalRepository(db)
    guardrails = GuardrailRepository(db)
    runs = AgentRunRepository(db)

    req = approvals.get(approval_id)
    if not req:
        raise NotFoundError(f"Approval request '{approval_id}' not found.")
    if req.status != "pending":
        raise ConflictError(f"Approval request '{approval_id}' is already '{req.status}'.")

    req = approvals.resolve(req, "approved")
    guardrails.record(
        run_id=req.run_id,
        event_type="approval_approved",
        severity="info",
        description=f"User approved '{req.tool_name}' (approval_id={req.id}).",
    )

    execution_result = None
    if req.run_id is not None:
        run = runs.get(req.run_id)
        if run and run.agent_level == "SCENARIO_B":
            execution_result = await SupportTicketRouterScenario(db, registry).execute(
                approval_id=req.id,
                existing_run=run,
            )
            return {
                "approval": _serialize_approval(req),
                "executed": True,
                "result": execution_result,
            }

    # For direct write_file requests (including L3 agent pauses), execute safely with verified approval_id
    if req.tool_name == "write_file" and isinstance(req.arguments, dict) and "path" in req.arguments and "content" in req.arguments:
        execution_result = await registry.execute(
            req.tool_name,
            req.arguments,
            db=db,
            run_id=req.run_id,
            approval_id=req.id,
        )
        if req.run_id:
            run = runs.get(req.run_id)
            if run and run.status == "awaiting_approval":
                existing_steps = len(runs.get_steps(run.id))
                runs.add_step(
                    run_id=run.id,
                    step_number=existing_steps + 1,
                    role="agent",
                    action=f"Approved execution of '{req.tool_name}'",
                    tool_name=req.tool_name,
                    tool_arguments=req.arguments,
                    observation=str(execution_result),
                    status="success",
                )
                run = runs.update(
                    run,
                    status="completed",
                    total_steps=existing_steps + 1,
                    final_answer=str(execution_result),
                    completed=True,
                )
                from app.traces.recorder import TraceRecorder

                TraceRecorder(db).build_and_save(run)

    return {
        "approval": _serialize_approval(req),
        "executed": execution_result is not None,
        "result": execution_result,
    }


@router.post("/{approval_id}/reject")
def reject_request(approval_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    approvals = ApprovalRepository(db)
    guardrails = GuardrailRepository(db)
    runs = AgentRunRepository(db)

    req = approvals.get(approval_id)
    if not req:
        raise NotFoundError(f"Approval request '{approval_id}' not found.")
    if req.status != "pending":
        raise ConflictError(f"Approval request '{approval_id}' is already '{req.status}'.")

    req = approvals.resolve(req, "rejected")
    guardrails.record(
        run_id=req.run_id,
        event_type="approval_rejected",
        severity="warning",
        description=f"User rejected '{req.tool_name}' (approval_id={req.id}). Action was NOT executed.",
    )
    if req.run_id:
        run = runs.get(req.run_id)
        if run and run.status == "awaiting_approval":
            runs.update(
                run,
                status="cancelled",
                final_answer=f"Operation '{req.tool_name}' rejected by user; nothing was written.",
                error_message="Approval rejected by user.",
                completed=True,
            )
    return {"approval": _serialize_approval(req), "executed": False}
