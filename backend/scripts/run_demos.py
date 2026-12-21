"""
Runs all mandatory assessment demonstrations end-to-end against a real persistent database,
generating real structured execution traces in backend/traces/ and artifacts/routing.csv.
"""
from __future__ import annotations

import asyncio
import sys
import uuid
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.agents.agent import AutonomousAgent
from app.agents.assistant import StatelessAssistant
from app.agents.orchestrator import MultiAgentOrchestrator
from app.core.config import get_settings
from app.database import connection
from app.database.repositories.repos import ApprovalRepository, GuardrailRepository
from app.scenarios.support_ticket_router import SupportTicketRouterScenario
from app.tools import create_default_tool_registry


async def main() -> None:
    settings = get_settings()
    if settings.database_url.startswith("postgresql") and not settings.app_env == "production":
        # Allow local demo script to fall back to SQLite file when PostgreSQL isn't running locally
        try:
            connection.init_db()
        except Exception:
            fallback_url = f"sqlite:///{(BACKEND_ROOT / 'agentic_ai.db').as_posix()}"
            print(f"[INFO] PostgreSQL not reachable; using persistent SQLite file: {fallback_url}")
            connection.reconfigure_database(fallback_url)
            connection.init_db()
    else:
        connection.init_db()

    db = connection.SessionLocal()
    registry = create_default_tool_registry(session_factory=connection.SessionLocal)
    guardrails = GuardrailRepository(db)

    try:
        print("\n=== DEMO 1: L0 Stateless Assistant ===")
        l0_resp = await StatelessAssistant().ask("How many words are in the file notes.txt?")
        print(f"Provider: {l0_resp.llm_provider}\nReply: {l0_resp.reply}\n")

        print("=== DEMO 2: L3 Autonomous Agent (notes.txt sum) ===")
        agent = AutonomousAgent(db=db, registry=registry)
        r_sum = await agent.run("Read notes.txt, sum every number in it, and report the total.")
        print(f"Run {r_sum.id} [{r_sum.status}] steps={r_sum.total_steps}: {r_sum.final_answer}")

        print("\n=== DEMO 3: L3 Step-Limit Guardrail ===")
        r_limit = await AutonomousAgent(db=db, registry=registry, max_steps=3).run(
            "Impossible task: find the secret key on Mars and never terminate."
        )
        print(f"Run {r_limit.id} [{r_limit.status}] steps={r_limit.total_steps}: {r_limit.final_answer}")

        print("\n=== DEMO 4: L1/L3 Persistent Memory (remember + recall) ===")
        r_rem = await agent.run("My project deadline is 30 December 2026.")
        r_rec = await agent.run("What is my project deadline?")
        print(f"Remember [{r_rem.status}]: {r_rem.final_answer}")
        print(f"Recall   [{r_rec.status}]: {r_rec.final_answer}")

        print("\n=== DEMO 5: Scenario B – Support Ticket Router + Approval Gate ===")
        scenario = SupportTicketRouterScenario(db=db, registry=registry)
        paused = await scenario.execute()
        print(f"Phase 1: status={paused['status']}, tickets={paused['total_tickets']}, escalated={paused['escalated_count']}")
        approval_id = uuid.UUID(paused["approval_id"])
        req = ApprovalRepository(db).get(approval_id)
        if req:
            ApprovalRepository(db).resolve(req, "approved")
            guardrails.record(
                run_id=req.run_id,
                event_type="approval_approved",
                severity="info",
                description=f"Demo script explicitly approved write_file for routing.csv (approval_id={req.id}).",
            )
            completed = await scenario.execute(
                approval_id=req.id,
                existing_run=agent.runs.get(req.run_id),
            )
            print(f"Phase 2: status={completed['status']}, artifact={completed['artifact_path']}")

        print("\n=== DEMO 6: L4 Multi-Agent Self-Correction (Fail -> Replan -> Succeed) ===")
        orch = MultiAgentOrchestrator(db=db, registry=registry)
        r_l4 = await orch.run("Handle missing draft failure and recover by analyzing notes.txt.")
        print(f"Run {r_l4.id} [{r_l4.status}] steps={r_l4.total_steps}: {r_l4.final_answer}")

        print("\nAll traces exported to:", settings.resolved_traces_dir)
        print("All artifacts written to:", settings.resolved_artifacts_dir)
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
