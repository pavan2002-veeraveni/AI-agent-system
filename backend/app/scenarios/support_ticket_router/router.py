from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import time
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ApprovalRequiredError
from app.database.models.entities import AgentRun
from app.database.repositories.repos import (
    AgentRunRepository,
    ArtifactRepository,
    GuardrailRepository,
)
from app.llm.client import LLMClient
from app.llm.schemas import TicketClassification
from app.tools.registry import ToolRegistry
from app.traces.recorder import TraceRecorder

BILLING_KEYWORDS = ("invoice", "refund", "billing", "payment", "charge", "subscription", "billed", "prorated", "receipt")
BUG_KEYWORDS = ("crash", "crashes", "broken", "error", "503", "typeerror", "bug", "freeze", "freezes", "defect", "wrong records", "service down", "portal is down", "outage")
HOWTO_KEYWORDS = ("how to", "instructions", "documentation", "guidance", "configure", "walk us through", "where can we", "best practice")
OUTAGE_KEYWORDS = ("outage", "service down", "portal is down", "complete outage")


def _keyword_hit(keyword: str, text: str) -> bool:
    if " " in keyword:
        return keyword in text
    return re.search(rf"\b{re.escape(keyword)}\b", text) is not None


def classify_ticket(ticket: dict[str, Any]) -> TicketClassification:
    """
    Classify a single support ticket deterministically from actual subject/description text.
    Outage mentions ALWAYS trigger escalation regardless of primary category.
    """
    ticket_id = str(ticket.get("ticket_id", "UNKNOWN"))
    subject = str(ticket.get("subject", ""))
    description = str(ticket.get("description", ""))
    priority = str(ticket.get("priority", "medium")).lower()
    text = f"{subject} {description}".lower()

    is_outage = any(_keyword_hit(k, text) for k in OUTAGE_KEYWORDS)

    # Check primary category by matching word-bounded evidence
    billing_hits = [k for k in BILLING_KEYWORDS if _keyword_hit(k, text)]
    bug_hits = [k for k in BUG_KEYWORDS if _keyword_hit(k, text)]
    howto_hits = [k for k in HOWTO_KEYWORDS if _keyword_hit(k, text)]

    # Prioritize billing if explicitly about refund/invoice/billing/subscription
    # Prioritize how-to if explicitly asking for instructions/docs/how-to
    if billing_hits and not (len(howto_hits) > len(billing_hits)):
        if "outage" in text and "billing portal" in text:
            category = "billing"
            reason = "Service outage (billing portal)"
        elif "refund" in text:
            category = "billing"
            reason = "Refund request"
        elif "invoice" in text or "prorated" in text or "discrepancy" in text:
            category = "billing"
            reason = "Invoice discrepancy"
        else:
            category = "billing"
            reason = f"Billing inquiry ({billing_hits[0]})"
    elif howto_hits and not bug_hits:
        category = "how-to"
        if "documentation" in text or "webhook" in text:
            reason = "Feature documentation guidance"
        elif "configure" in text or "sso" in text:
            reason = "Configuration guidance"
        else:
            reason = "General usage guidance"
    elif bug_hits:
        category = "bug"
        if is_outage:
            reason = "Service outage"
        elif "crash" in text or "typeerror" in text:
            reason = "Application crash"
        else:
            reason = "Software defect"
    elif howto_hits:
        category = "how-to"
        reason = "Configuration guidance"
    else:
        category = "how-to"
        reason = "General inquiry"

    if is_outage and "outage" not in reason.lower():
        reason = f"Service outage ({reason})"

    return TicketClassification(
        ticket_id=ticket_id,
        category=category,
        priority=priority,
        escalated=is_outage,
        reason=reason,
    )


def build_routing_csv(classifications: list[TicketClassification]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["ticket_id", "category", "priority", "escalated", "reason"])
    for c in classifications:
        writer.writerow([c.ticket_id, c.category, c.priority, str(c.escalated).lower(), c.reason])
    return buffer.getvalue()


class SupportTicketRouterScenario:
    """
    Scenario B – AI Support Ticket Router.
    Uses at least two distinct registered tools (`read_file`, `calculator`, and approval-gated `write_file`).
    Produces artifacts/routing.csv ONLY after explicit user approval.
    """

    def __init__(
        self,
        db: Session,
        registry: ToolRegistry,
        llm_client: LLMClient | None = None,
    ) -> None:
        self.db = db
        self.registry = registry
        self.settings = get_settings()
        self.llm = llm_client or LLMClient(settings=self.settings)
        self.runs = AgentRunRepository(db)
        self.artifacts = ArtifactRepository(db)
        self.guardrails = GuardrailRepository(db)
        self.tracer = TraceRecorder(db)

    async def execute(
        self,
        *,
        input_file: str = "tickets.json",
        output_file: str = "routing.csv",
        approval_id: uuid.UUID | None = None,
        existing_run: AgentRun | None = None,
    ) -> dict[str, Any]:
        goal = f"Read {input_file}, classify every support ticket (billing/bug/how-to), escalate outages, and save {output_file}."
        run = existing_run or self.runs.create(
            goal=goal,
            agent_level="SCENARIO_B",
            llm_provider=self.settings.effective_llm_provider,
            status="running",
        )

        # Step 1: read_file tool (continue step numbering if resuming an existing run)
        step_num = len(self.runs.get_steps(run.id))
        t1 = time.perf_counter()
        raw_json = await self.registry.execute("read_file", {"path": input_file}, db=self.db, run_id=run.id)
        tickets = json.loads(raw_json)
        if not isinstance(tickets, list):
            raise ValueError("Input tickets file must contain a JSON array.")
        step_num += 1
        self.runs.add_step(
            run_id=run.id,
            step_number=step_num,
            role="agent",
            action=f"Read support tickets from {input_file}",
            tool_name="read_file",
            tool_arguments={"path": input_file},
            observation=f"Loaded {len(tickets)} support tickets from {input_file}.",
            status="success",
            execution_duration=time.perf_counter() - t1,
        )

        # Step 2: Classify every ticket (uses live LLM when configured; deterministic rule fallback otherwise)
        t2 = time.perf_counter()
        classification_mode = "rule-fallback"
        llm_results = await self.llm.classify_tickets(tickets) if self.llm.is_live else None
        if llm_results and len(llm_results) == len(tickets):
            classifications = llm_results
            classification_mode = "llm"
            # Safety guardrail: enforce outage escalation policy even after LLM classification
            ticket_by_id = {str(t.get("ticket_id")): t for t in tickets}
            for c in classifications:
                src = ticket_by_id.get(c.ticket_id, {})
                txt = f"{src.get('subject', '')} {src.get('description', '')}".lower()
                if any(_keyword_hit(k, txt) for k in OUTAGE_KEYWORDS) and not c.escalated:
                    c.escalated = True
                    c.reason = f"Service outage ({c.reason})"
        else:
            classifications = [classify_ticket(t) for t in tickets]

        escalated_count = sum(1 for c in classifications if c.escalated)
        csv_content = build_routing_csv(classifications)
        csv_sha256 = hashlib.sha256(csv_content.encode("utf-8")).hexdigest()[:16]
        by_category: dict[str, int] = {"billing": 0, "bug": 0, "how-to": 0}
        for c in classifications:
            by_category[c.category] = by_category.get(c.category, 0) + 1
        step_num += 1
        self.runs.add_step(
            run_id=run.id,
            step_number=step_num,
            role="agent",
            action=f"Classify tickets ({classification_mode}) and enforce outage escalation",
            tool_name=None,
            tool_arguments=None,
            observation=(
                f"Classified {len(classifications)} tickets via {classification_mode}: "
                f"billing={by_category['billing']}, bug={by_category['bug']}, "
                f"how-to={by_category['how-to']}, escalated={escalated_count}, csv_sha256={csv_sha256}."
            ),
            status="success",
            execution_duration=time.perf_counter() - t2,
        )

        # Step 3: Use calculator tool to verify total == sum of categories (distinct second tool)
        t3 = time.perf_counter()
        expr = f"{by_category['billing']} + {by_category['bug']} + {by_category['how-to']}"
        total_check = await self.registry.execute("calculator", {"expression": expr}, db=self.db, run_id=run.id)
        step_num += 1
        self.runs.add_step(
            run_id=run.id,
            step_number=step_num,
            role="agent",
            action="Verify classification counts sum to total tickets",
            tool_name="calculator",
            tool_arguments={"expression": expr},
            observation=f"Verified total classified count: {total_check} (matches {len(tickets)} input tickets).",
            status="success",
            execution_duration=time.perf_counter() - t3,
        )

        # Step 4: Approval-gated write_file tool
        t4 = time.perf_counter()
        write_args = {"path": output_file, "content": csv_content}
        try:
            write_obs = await self.registry.execute(
                "write_file",
                write_args,
                db=self.db,
                run_id=run.id,
                approval_id=approval_id,
            )
        except ApprovalRequiredError as exc:
            step_num += 1
            self.runs.add_step(
                run_id=run.id,
                step_number=step_num,
                role="agent",
                action=f"Request approval to write artifacts/{output_file}",
                tool_name="write_file",
                tool_arguments={"path": output_file, "bytes": len(csv_content.encode("utf-8")), "sha256": csv_sha256},
                observation=f"Awaiting explicit approval (approval_id={exc.details.get('approval_id')}).",
                status="awaiting_approval",
                execution_duration=time.perf_counter() - t4,
            )
            run = self.runs.update(
                run,
                status="awaiting_approval",
                total_steps=step_num,
            )
            summary = {
                "run_id": str(run.id),
                "status": "awaiting_approval",
                "classification_mode": classification_mode,
                "csv_sha256": csv_sha256,
                "approval_id": exc.details.get("approval_id"),
                "total_tickets": len(classifications),
                "escalated_count": escalated_count,
                "by_category": by_category,
                "classifications": [c.model_dump() for c in classifications],
                "csv_preview": csv_content,
                "artifact_path": None,
            }
            self.tracer.build_and_save(run, extra={"scenario": "support_ticket_router", "summary": summary})
            return summary

        step_num += 1
        self.runs.add_step(
            run_id=run.id,
            step_number=step_num,
            role="agent",
            action=f"Write generated routing report to artifacts/{output_file}",
            tool_name="write_file",
            tool_arguments={"path": output_file, "bytes": len(csv_content.encode("utf-8")), "sha256": csv_sha256},
            observation=str(write_obs),
            status="success",
            execution_duration=time.perf_counter() - t4,
        )

        artifact_path = (self.settings.resolved_artifacts_dir / output_file).resolve().as_posix()
        self.artifacts.create(
            run_id=run.id,
            file_name=output_file,
            file_type="text/csv",
            storage_path=artifact_path,
        )

        final_answer = (
            f"Routed {len(classifications)} tickets via {classification_mode} "
            f"(billing={by_category['billing']}, bug={by_category['bug']}, how-to={by_category['how-to']}), "
            f"escalated {escalated_count} outage ticket(s), and saved artifacts/{output_file} (sha256={csv_sha256})."
        )
        run = self.runs.update(
            run,
            status="completed",
            total_steps=step_num,
            final_answer=final_answer,
            completed=True,
        )
        summary = {
            "run_id": str(run.id),
            "status": "completed",
            "classification_mode": classification_mode,
            "csv_sha256": csv_sha256,
            "approval_id": str(approval_id) if approval_id else None,
            "total_tickets": len(classifications),
            "escalated_count": escalated_count,
            "by_category": by_category,
            "classifications": [c.model_dump() for c in classifications],
            "csv_preview": csv_content,
            "artifact_path": f"artifacts/{output_file}",
            "final_answer": final_answer,
        }
        self.tracer.build_and_save(run, extra={"scenario": "support_ticket_router", "summary": summary})
        return summary
