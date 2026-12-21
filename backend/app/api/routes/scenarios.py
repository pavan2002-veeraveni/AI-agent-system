from __future__ import annotations

import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, get_tool_registry
from app.api.schemas import ScenarioRunRequest
from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.security import resolve_safe_path
from app.database.repositories.repos import ArtifactRepository, TraceRepository
from app.scenarios.support_ticket_router import SupportTicketRouterScenario
from app.tools.registry import ToolRegistry

router = APIRouter(prefix="/scenarios/support-router", tags=["Scenario B – Support Ticket Router"])


@router.get("/input")
def preview_tickets() -> dict:
    settings = get_settings()
    path = resolve_safe_path(settings.resolved_workspace_dir, "tickets.json")
    if not path.exists():
        raise NotFoundError("Sample tickets.json not found in workspace.")
    tickets = json.loads(path.read_text(encoding="utf-8"))
    return {"file": "tickets.json", "count": len(tickets), "tickets": tickets}


@router.post("/run")
async def run_support_router(
    payload: ScenarioRunRequest | None = None,
    db: Session = Depends(get_db),
    registry: ToolRegistry = Depends(get_tool_registry),
) -> dict:
    req = payload or ScenarioRunRequest()
    scenario = SupportTicketRouterScenario(db=db, registry=registry)
    return await scenario.execute(
        input_file=req.input_file,
        output_file=req.output_file,
        approval_id=req.approval_id,
    )


@router.get("/results/{run_id}")
def get_scenario_results(run_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    trace = TraceRepository(db).get_by_run_id(run_id)
    if not trace:
        raise NotFoundError(f"Scenario results for run '{run_id}' not found.")
    summary = trace.trace_data.get("summary")
    if not summary:
        raise NotFoundError(f"Run '{run_id}' does not contain support-router summary data.")
    return summary


@router.get("/artifacts/{run_id}")
def download_scenario_artifact(run_id: uuid.UUID, db: Session = Depends(get_db)) -> FileResponse:
    artifacts = ArtifactRepository(db).list_by_run(run_id)
    if not artifacts:
        raise NotFoundError(f"No generated artifact found for run '{run_id}'. Approve the write request first.")
    art = artifacts[0]
    path = Path(art.storage_path)
    if not path.exists():
        raise NotFoundError(f"Artifact file '{art.file_name}' is missing on disk.")
    return FileResponse(
        path=str(path),
        media_type=art.file_type or "text/csv",
        filename=art.file_name,
    )
