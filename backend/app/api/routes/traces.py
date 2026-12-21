from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, get_tool_registry
from app.core.exceptions import NotFoundError
from app.database.repositories.repos import TraceRepository
from app.tools.registry import ToolRegistry
from app.traces.replay import prepare_safe_replay

router = APIRouter(prefix="/traces", tags=["Traces & Replay"])


@router.get("")
def list_traces(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[dict]:
    traces = TraceRepository(db).list_all(limit=limit, offset=offset)
    return [
        {
            "id": str(t.id),
            "run_id": str(t.run_id),
            "goal": t.trace_data.get("goal"),
            "agent_level": t.trace_data.get("agent_level"),
            "status": t.trace_data.get("status"),
            "total_steps": t.trace_data.get("total_steps", 0),
            "trace_file_path": t.trace_file_path,
            "created_at": t.created_at.isoformat() if t.created_at else None,
        }
        for t in traces
    ]


@router.get("/{run_id}")
def get_trace(run_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    trace = TraceRepository(db).get_by_run_id(run_id)
    if not trace:
        raise NotFoundError(f"Trace for run '{run_id}' not found.")
    return {
        "id": str(trace.id),
        "run_id": str(trace.run_id),
        "trace_file_path": trace.trace_file_path,
        "created_at": trace.created_at.isoformat() if trace.created_at else None,
        "trace_data": trace.trace_data,
    }


@router.get("/{run_id}/download")
def download_trace(run_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    trace = TraceRepository(db).get_by_run_id(run_id)
    if not trace:
        raise NotFoundError(f"Trace for run '{run_id}' not found.")
    content = json.dumps(trace.trace_data, indent=2, default=str)
    return Response(
        content=content,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="trace-{run_id}.json"'},
    )


@router.post("/{run_id}/replay-plan")
def replay_plan(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
    registry: ToolRegistry = Depends(get_tool_registry),
) -> dict:
    trace = TraceRepository(db).get_by_run_id(run_id)
    if not trace:
        raise NotFoundError(f"Trace for run '{run_id}' not found.")
    return prepare_safe_replay(trace.trace_data, registry)
