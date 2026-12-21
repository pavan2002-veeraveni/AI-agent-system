from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import (
    ApprovalRequiredError,
    ConflictError,
    SecurityViolationError,
    ToolExecutionError,
    ToolTimeoutError,
    ValidationError,
)
from app.core.security import sanitize_arguments
from app.database.models.entities import AgentRun
from app.database.repositories.repos import AgentRunRepository, GuardrailRepository
from app.llm.client import LLMClient
from app.llm.prompts import build_agent_system_prompt
from app.memory.short_term import ShortTermMemory
from app.tools.registry import ToolRegistry
from app.traces.recorder import TraceRecorder

logger = logging.getLogger(__name__)


class AutonomousAgent:
    """
    Task 3 – Level L3 Autonomous Agent (and L2 single-step tool execution).
    Executes a bounded Reason -> Act -> Observe loop with strict JSON validation,
    tool schema validation, timeouts, retries, step limits, approval gating, and tracing.
    """

    def __init__(
        self,
        db: Session,
        registry: ToolRegistry,
        llm_client: LLMClient | None = None,
        max_steps: int | None = None,
    ) -> None:
        self.db = db
        self.registry = registry
        self.settings = get_settings()
        self.max_steps = max_steps or self.settings.max_steps
        self.runs = AgentRunRepository(db)
        self.guardrails = GuardrailRepository(db)
        self.tracer = TraceRecorder(db)
        self._active_run_id: uuid.UUID | None = None

        self.llm = llm_client or LLMClient(
            settings=self.settings,
            on_retry=self._record_retry_event,
        )

    def _record_retry_event(self, attempt: int, delay: float, exc: Exception) -> None:
        self.guardrails.record(
            run_id=self._active_run_id,
            event_type="model_retry",
            severity="warning",
            description=(
                f"LLM retry triggered after attempt {attempt} ({type(exc).__name__}); "
                f"waiting {delay:.2f}s before next attempt."
            ),
        )

    async def run(
        self,
        goal: str,
        *,
        agent_level: str = "L3",
        conversation_id: uuid.UUID | None = None,
        approved_ids: dict[str, uuid.UUID] | None = None,
        existing_run: AgentRun | None = None,
    ) -> AgentRun:
        run = existing_run or self.runs.create(
            goal=goal,
            agent_level=agent_level,
            llm_provider=self.llm.provider_name,
            conversation_id=conversation_id,
            status="running",
        )
        self._active_run_id = run.id
        short_term = ShortTermMemory(goal=goal, run_id=str(run.id))
        system_prompt = build_agent_system_prompt(self.registry.describe_tools())
        max_steps = 2 if agent_level == "L2" else self.max_steps

        step_number = 0
        try:
            for iteration in range(1, max_steps + 1):
                step_number = iteration
                step_start = time.perf_counter()

                raw_output, decision = await self.llm.decide_action(
                    system_prompt=system_prompt,
                    goal=goal,
                    history=short_term.to_prompt_history(),
                )

                if decision is None:
                    duration = time.perf_counter() - step_start
                    msg = f"Invalid JSON decision returned by model: {raw_output[:300]}"
                    self.guardrails.record(
                        run_id=run.id,
                        event_type="schema_validation",
                        severity="warning",
                        description=msg,
                    )
                    self.runs.add_step(
                        run_id=run.id,
                        step_number=step_number,
                        role="agent",
                        action="invalid_decision",
                        observation=msg,
                        status="error",
                        execution_duration=duration,
                    )
                    short_term.add_observation(step_number, "llm_output", msg, status="error")
                    continue

                if decision.action.lower() == "final":
                    duration = time.perf_counter() - step_start
                    answer = decision.answer or decision.summary or "Completed."
                    self.runs.add_step(
                        run_id=run.id,
                        step_number=step_number,
                        role="agent",
                        action="final",
                        observation=answer,
                        status="success",
                        execution_duration=duration,
                    )
                    run = self.runs.update(
                        run,
                        status="completed",
                        total_steps=step_number,
                        final_answer=answer,
                        completed=True,
                    )
                    self.tracer.build_and_save(run)
                    return run

                safe_args = sanitize_arguments(decision.args)
                short_term.add_decision(step_number, decision.action, safe_args, decision.summary)
                approval_id = (approved_ids or {}).get(decision.action)

                try:
                    result = await self.registry.execute(
                        decision.action,
                        decision.args,
                        db=self.db,
                        run_id=run.id,
                        approval_id=approval_id,
                    )
                    duration = time.perf_counter() - step_start
                    observation = str(result)
                    self.runs.add_step(
                        run_id=run.id,
                        step_number=step_number,
                        role="agent",
                        action=decision.summary or f"Invoke tool '{decision.action}'",
                        tool_name=decision.action,
                        tool_arguments=safe_args,
                        observation=observation,
                        status="success",
                        execution_duration=duration,
                    )
                    short_term.add_observation(step_number, decision.action, observation, status="success")

                except ApprovalRequiredError as exc:
                    duration = time.perf_counter() - step_start
                    obs = f"Paused awaiting explicit approval (approval_id={exc.details.get('approval_id')})."
                    self.runs.add_step(
                        run_id=run.id,
                        step_number=step_number,
                        role="agent",
                        action=decision.summary or f"Approval requested for '{decision.action}'",
                        tool_name=decision.action,
                        tool_arguments=safe_args,
                        observation=obs,
                        status="awaiting_approval",
                        execution_duration=duration,
                    )
                    run = self.runs.update(
                        run,
                        status="awaiting_approval",
                        total_steps=step_number,
                        error_message=None,
                    )
                    self.tracer.build_and_save(run, extra={"pending_approval": exc.details})
                    return run

                except ToolTimeoutError as exc:
                    duration = time.perf_counter() - step_start
                    self.guardrails.record(
                        run_id=run.id,
                        event_type="tool_timeout",
                        severity="warning",
                        description=exc.message,
                    )
                    self.runs.add_step(
                        run_id=run.id,
                        step_number=step_number,
                        role="agent",
                        action=decision.summary or f"Tool timeout on '{decision.action}'",
                        tool_name=decision.action,
                        tool_arguments=safe_args,
                        observation=exc.message,
                        status="timeout",
                        execution_duration=duration,
                    )
                    short_term.add_observation(step_number, decision.action, exc.message, status="timeout")

                except SecurityViolationError as exc:
                    duration = time.perf_counter() - step_start
                    self.guardrails.record(
                        run_id=run.id,
                        event_type="security_violation",
                        severity="critical",
                        description=exc.message,
                    )
                    self.runs.add_step(
                        run_id=run.id,
                        step_number=step_number,
                        role="agent",
                        action=f"Security block on '{decision.action}'",
                        tool_name=decision.action,
                        tool_arguments=safe_args,
                        observation=exc.message,
                        status="blocked",
                        execution_duration=duration,
                    )
                    short_term.add_observation(step_number, decision.action, exc.message, status="blocked")

                except (ValidationError, ToolExecutionError, ConflictError) as exc:
                    duration = time.perf_counter() - step_start
                    ev_type = "schema_validation" if isinstance(exc, ValidationError) else "tool_error"
                    self.guardrails.record(
                        run_id=run.id,
                        event_type=ev_type,
                        severity="warning",
                        description=exc.message,
                    )
                    self.runs.add_step(
                        run_id=run.id,
                        step_number=step_number,
                        role="agent",
                        action=decision.summary or f"Error calling '{decision.action}'",
                        tool_name=decision.action,
                        tool_arguments=safe_args,
                        observation=exc.message,
                        status="error",
                        execution_duration=duration,
                    )
                    short_term.add_observation(step_number, decision.action, exc.message, status="error")

            # Reached MAX_STEPS without final answer
            reason = f"Terminated after reaching MAX_STEPS limit ({max_steps}) without a final answer."
            self.guardrails.record(
                run_id=run.id,
                event_type="step_limit",
                severity="warning",
                description=reason,
            )
            run = self.runs.update(
                run,
                status="step_limit_reached",
                total_steps=step_number,
                final_answer=reason,
                error_message=reason,
                completed=True,
            )
            self.tracer.build_and_save(run)
            return run

        except Exception as exc:
            logger.exception("Agent run %s failed unexpectedly", run.id)
            run = self.runs.update(
                run,
                status="failed",
                total_steps=step_number,
                error_message=str(exc),
                completed=True,
            )
            self.tracer.build_and_save(run)
            return run
