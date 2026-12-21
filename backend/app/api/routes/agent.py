from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agents.agent import AutonomousAgent
from app.agents.orchestrator import MultiAgentOrchestrator
from app.api.dependencies import get_db, get_tool_registry
from app.api.schemas import AgentRunRequest
from app.core.exceptions import NotFoundError
from app.database.models.entities import AgentRun, AgentStep
from app.database.repositories.repos import AgentRunRepository, TraceRepository
from app.tools.registry import ToolRegistry

router = APIRouter(prefix="/agent", tags=["Agent (L2/L3/L4)"])


def _serialize_step(s: AgentStep) -> dict:
    return {
        "id": str(s.id),
        "step_number": s.step_number,
        "role": s.role,
        "action": s.action,
        "tool_name": s.tool_name,
        "tool_arguments": s.tool_arguments,
        "observation": s.observation,
        "status": s.status,
        "execution_duration": round(s.execution_duration, 4),
        "created_at": s.created_at.isoformat() if s.created_at else None,
    }


def _serialize_run(run: AgentRun, include_steps: bool = False) -> dict:
    duration = 0.0
    if run.started_at and run.completed_at:
        duration = round(max(0.0, (run.completed_at - run.started_at).total_seconds()), 4)
    data = {
        "id": str(run.id),
        "conversation_id": str(run.conversation_id) if run.conversation_id else None,
        "goal": run.goal,
        "agent_level": run.agent_level,
        "status": run.status,
        "total_steps": run.total_steps,
        "final_answer": run.final_answer,
        "llm_provider": run.llm_provider,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "duration_seconds": duration,
        "error_message": run.error_message,
    }
    if include_steps:
        data["steps"] = [_serialize_step(s) for s in run.steps]
    return data


@router.post("/run")
async def run_agent(
    payload: AgentRunRequest,
    db: Session = Depends(get_db),
    registry: ToolRegistry = Depends(get_tool_registry),
) -> dict:
    if payload.agent_level == "L4":
        orchestrator = MultiAgentOrchestrator(
            db=db,
            registry=registry,
            max_steps=payload.max_steps,
        )
        run = await orchestrator.run(payload.goal, conversation_id=payload.conversation_id)
    else:
        agent = AutonomousAgent(
            db=db,
            registry=registry,
            max_steps=payload.max_steps,
        )
        run = await agent.run(
            payload.goal,
            agent_level=payload.agent_level,
            conversation_id=payload.conversation_id,
        )

    trace = TraceRepository(db).get_by_run_id(run.id)
    result = _serialize_run(run, include_steps=True)
    result["trace_id"] = str(trace.id) if trace else None
    result["trace_data"] = trace.trace_data if trace else None
    return result


@router.get("/runs")
def list_runs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    agent_level: str | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
) -> list[dict]:
    runs = AgentRunRepository(db).list_all(
        limit=limit,
        offset=offset,
        agent_level=agent_level,
        status=status,
    )
    return [_serialize_run(r) for r in runs]


@router.get("/runs/{run_id}")
def get_run(run_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    run = AgentRunRepository(db).get(run_id)
    if not run:
        raise NotFoundError(f"Agent run '{run_id}' not found.")
    return _serialize_run(run, include_steps=True)


@router.get("/runs/{run_id}/steps")
def get_run_steps(run_id: uuid.UUID, db: Session = Depends(get_db)) -> list[dict]:
    repo = AgentRunRepository(db)
    if not repo.get(run_id):
        raise NotFoundError(f"Agent run '{run_id}' not found.")
    return [_serialize_step(s) for s in repo.get_steps(run_id)]


@router.post("/runs/{run_id}/cancel")
def cancel_run(run_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    repo = AgentRunRepository(db)
    run = repo.get(run_id)
    if not run:
        raise NotFoundError(f"Agent run '{run_id}' not found.")
    if run.status in ("completed", "failed", "cancelled", "step_limit_reached"):
        return _serialize_run(run)
    run = repo.update(run, status="cancelled", error_message="Cancelled by user.", completed=True)
    return _serialize_run(run)
