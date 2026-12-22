"""
Task 6 — Real-World Scenario B: Support Ticket Router.

Standalone script matching the Topic 1 assessment specification:
  - Reads backend/workspace/tickets.json via tools.read_file
  - Classifies each ticket (billing / bug / how-to) and escalates outages
    using the live configured LLM (with policy enforcement & rule fallback)
  - Cross-checks total count via tools.calculator (2nd distinct tool)
  - Requires explicit confirmation via guards.require_confirmation before writing routing.csv
  - Writes backend/artifacts/routing.csv and exports backend/traces/run_<id>.json

Run:
    python backend/scenario_support_router.py
    python backend/scenario_support_router.py --approve   # non-interactive explicit approval flag
"""
from __future__ import annotations

import asyncio
import sys
import uuid
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import connection
from app.database.repositories.repos import ApprovalRepository, GuardrailRepository
from app.scenarios.support_ticket_router import SupportTicketRouterScenario
from app.tools import create_default_tool_registry
from guards import require_confirmation
from memory import snapshot


async def run_scenario(*, auto_approve: bool | None = None) -> dict:
    connection.init_db()
    db = connection.SessionLocal()
    registry = create_default_tool_registry(session_factory=connection.SessionLocal)
    scenario = SupportTicketRouterScenario(db=db, registry=registry)
    try:
        paused = await scenario.execute()
        if paused["status"] != "awaiting_approval":
            return paused

        approved = require_confirmation(
            "write_file:artifacts/routing.csv",
            {
                "total_tickets": paused["total_tickets"],
                "escalated_count": paused["escalated_count"],
                "sha256": paused["csv_sha256"],
            },
            auto_approve=auto_approve,
        )
        approval_id = uuid.UUID(paused["approval_id"])
        approvals = ApprovalRepository(db)
        guardrails = GuardrailRepository(db)
        req = approvals.get(approval_id)
        if not approved:
            if req:
                approvals.resolve(req, "rejected")
                guardrails.record(
                    run_id=req.run_id,
                    event_type="approval_rejected",
                    severity="warning",
                    description="Standalone CLI user rejected routing.csv write.",
                )
            return {"status": "cancelled", "message": "User declined approval; routing.csv was NOT written."}

        if req:
            approvals.resolve(req, "approved")
            guardrails.record(
                run_id=req.run_id,
                event_type="approval_approved",
                severity="info",
                description="Standalone CLI user approved routing.csv write.",
            )
            completed = await scenario.execute(
                approval_id=req.id,
                existing_run=scenario.runs.get(req.run_id),
            )
            trace_file = snapshot(completed["run_id"], completed)
            completed["trace_file"] = str(trace_file)
            return completed
        return paused
    finally:
        db.close()


if __name__ == "__main__":
    explicit_flag = True if "--approve" in sys.argv else (False if "--reject" in sys.argv else None)
    import json

    result = asyncio.run(run_scenario(auto_approve=explicit_flag))
    print(json.dumps(result, indent=2))
