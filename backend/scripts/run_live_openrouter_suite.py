"""Runs ALL assessment demonstrations against LIVE OpenRouter (refuses demo-fallback)."""
from __future__ import annotations

import asyncio
import json
import subprocess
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


async def main() -> int:
    settings = get_settings()
    if not settings.has_live_llm_credentials:
        print("ERROR: No live LLM credentials configured in backend/.env.")
        return 1

    print(f"Using LIVE provider={settings.effective_llm_provider} model={settings.llm_model}")
    connection.init_db()
    db = connection.SessionLocal()
    registry = create_default_tool_registry(session_factory=connection.SessionLocal)
    guardrails = GuardrailRepository(db)

    try:
        print("\n=== LIVE 1: L0 Stateless Assistant ===")
        l0 = await StatelessAssistant().ask("How many words are in the file notes.txt?")
        print(f"[{l0.llm_provider}] {l0.reply}")

        print("\n=== LIVE 2: L3 Autonomous Agent (notes.txt sum) ===")
        agent = AutonomousAgent(db=db, registry=registry)
        r_sum = await agent.run("Read notes.txt, sum every number in it, and report the total.")
        print(f"Run {r_sum.id} [{r_sum.llm_provider}] status={r_sum.status} steps={r_sum.total_steps} answer={r_sum.final_answer}")

        print("\n=== LIVE 3: L3 Step-Limit Guardrail (MAX_STEPS=3) ===")
        r_limit = await AutonomousAgent(db=db, registry=registry, max_steps=3).run(
            "Find the secret file 'mars_secret_vault_999.txt' in the workspace, retry reading it with variations, and do not return final until you actually read its contents."
        )
        print(f"Run {r_limit.id} [{r_limit.llm_provider}] status={r_limit.status} steps={r_limit.total_steps}")

        print("\n=== LIVE 4: L3 Cross-Process Memory (remember in Process 1 -> recall in Process 2) ===")
        r_mem = await agent.run(
            "Save this fact into long-term memory using the remember tool with key='project_deadline', value='30 December 2026', and allow_overwrite=true, then confirm."
        )
        print(f"Process 1 Remember [{r_mem.llm_provider}] status={r_mem.status}: {r_mem.final_answer}")
        recall_script = "\n".join([
            "import asyncio",
            "from app.agents.agent import AutonomousAgent",
            "from app.database import connection",
            "from app.tools import create_default_tool_registry",
            "async def go():",
            "    connection.init_db()",
            "    db = connection.SessionLocal()",
            "    reg = create_default_tool_registry(session_factory=connection.SessionLocal)",
            "    r = await AutonomousAgent(db=db, registry=reg).run('Use the recall tool for key project_deadline and report the exact date.')",
            "    print(f'Process 2 Recall [{r.llm_provider}] run={r.id} status={r.status}: {r.final_answer}')",
            "    db.close()",
            "asyncio.run(go())",
        ])
        print(subprocess.check_output([sys.executable, "-c", recall_script], cwd=str(BACKEND_ROOT), text=True).strip())

        print("\n=== LIVE 5: Scenario B (LLM Classification + Approval Gate + routing.csv) ===")
        scenario = SupportTicketRouterScenario(db=db, registry=registry)
        paused = await scenario.execute()
        print(f"Phase 1: mode={paused['classification_mode']} status={paused['status']} total={paused['total_tickets']} escalated={paused['escalated_count']}")
        req = ApprovalRepository(db).get(uuid.UUID(paused["approval_id"]))
        if req:
            ApprovalRepository(db).resolve(req, "approved")
            guardrails.record(
                run_id=req.run_id,
                event_type="approval_approved",
                severity="info",
                description=f"Explicit approval granted for live Scenario B run ({req.id}).",
            )
            done = await scenario.execute(
                approval_id=req.id,
                existing_run=agent.runs.get(req.run_id),
            )
            print(f"Phase 2: run={done['run_id']} mode={done['classification_mode']} status={done['status']} sha256={done['csv_sha256']}")

        print("\n=== LIVE 6: L4 Multi-Agent Self-Correction (Planner + Live Executor + Replan) ===")
        orch = MultiAgentOrchestrator(db=db, registry=registry, max_steps=12, max_replans=3)
        r_l4 = await orch.run(
            "Step 1: try reading 'missing_q4_draft.txt' from the workspace. When that fails, revise the plan to read 'notes.txt', count its words, and sum every number in it."
        )
        print(f"Run {r_l4.id} [{r_l4.llm_provider}] status={r_l4.status} steps={r_l4.total_steps}: {r_l4.final_answer}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
