from __future__ import annotations

import time
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.agents.executor import ExecutorAgent
from app.agents.planner import PlannerAgent
from app.core.config import get_settings
from app.core.security import sanitize_arguments
from app.database.models.entities import AgentRun
from app.database.repositories.repos import AgentRunRepository, GuardrailRepository
from app.llm.client import LLMClient
from app.tools.registry import ToolRegistry
from app.traces.recorder import TraceRecorder


class MultiAgentOrchestrator:
    """
    Stretch Task – Level L4 Planner-Executor Multi-Agent Orchestrator with Self-Correction.
    Coordinates PlannerAgent and ExecutorAgent with bounded step and replan limits,
    explicit handoffs, shared execution context, and full traceability.
    """

    def __init__(
        self,
        db: Session,
        registry: ToolRegistry,
        llm_client: LLMClient | None = None,
        max_steps: int | None = None,
        max_replans: int | None = None,
    ) -> None:
        self.db = db
        self.registry = registry
        self.settings = get_settings()
        self.llm = llm_client or LLMClient(settings=self.settings)
        self.max_steps = max_steps or self.settings.max_steps
        self.max_replans = self.settings.max_replans if max_replans is None else max_replans
        self.runs = AgentRunRepository(db)
        self.guardrails = GuardrailRepository(db)
        self.tracer = TraceRecorder(db)

    async def run(
        self,
        goal: str,
        *,
        conversation_id: uuid.UUID | None = None,
    ) -> AgentRun:
        run = self.runs.create(
            goal=goal,
            agent_level="L4",
            llm_provider=self.llm.provider_name,
            conversation_id=conversation_id,
            status="running",
        )
        planner = PlannerAgent(self.llm, self.registry.describe_tools())
        executor = ExecutorAgent(self.db, self.registry, llm_client=self.llm)

        step_num = 0
        replans_used = 0
        context: dict[str, Any] = {}
        completed_results: list[dict[str, Any]] = []
        plan_history: list[dict[str, Any]] = []

        try:
            t0 = time.perf_counter()
            plan = await planner.create_plan(goal)
            plan_history.append(plan.model_dump())
            step_num += 1
            self.runs.add_step(
                run_id=run.id,
                step_number=step_num,
                role="planner",
                action="create_plan",
                observation=f"Created initial plan with {len(plan.tasks)} task(s): "
                + ", ".join(t.task_id for t in plan.tasks),
                status="success",
                execution_duration=time.perf_counter() - t0,
            )

            while step_num < self.max_steps:
                next_task = next((t for t in plan.tasks if t.status == "pending"), None)
                if next_task is None:
                    break

                # Executor runs task
                t_exec = time.perf_counter()
                result = await executor.execute_task(next_task, context, run_id=run.id)
                step_num += 1
                self.runs.add_step(
                    run_id=run.id,
                    step_number=step_num,
                    role="executor",
                    action=f"execute:{next_task.task_id}",
                    tool_name=result.tool_name,
                    tool_arguments=sanitize_arguments(result.arguments),
                    observation=result.observation,
                    status=result.status,
                    execution_duration=time.perf_counter() - t_exec,
                )

                if result.status == "success":
                    next_task.status = "completed"
                    completed_results.append(
                        {
                            "task_id": result.task_id,
                            "tool_name": result.tool_name,
                            "observation": result.observation,
                        }
                    )
                else:
                    next_task.status = "failed"

                if step_num >= self.max_steps:
                    break

                # Planner reviews result and optionally replans
                t_rev = time.perf_counter()
                review = await planner.review_and_replan(
                    goal=goal,
                    plan=plan,
                    last_task=next_task,
                    last_observation=result.observation,
                    last_status=result.status,
                    completed_results=completed_results,
                )
                step_num += 1

                if review.outcome == "replan" and review.revised_tasks:
                    if replans_used >= self.max_replans:
                        msg = f"Replan limit ({self.max_replans}) reached after failure in {next_task.task_id}."
                        self.guardrails.record(
                            run_id=run.id,
                            event_type="step_limit",
                            severity="warning",
                            description=msg,
                        )
                        self.runs.add_step(
                            run_id=run.id,
                            step_number=step_num,
                            role="planner",
                            action="replan_limit_reached",
                            observation=msg,
                            status="error",
                            execution_duration=time.perf_counter() - t_rev,
                        )
                        run = self.runs.update(
                            run,
                            status="failed",
                            total_steps=step_num,
                            error_message=msg,
                            completed=True,
                        )
                        self.tracer.build_and_save(run, extra={"plan_history": plan_history, "replans_used": replans_used})
                        return run

                    replans_used += 1
                    plan.tasks = review.revised_tasks
                    plan.revision_reason = review.summary
                    plan_history.append(plan.model_dump())
                    self.runs.add_step(
                        run_id=run.id,
                        step_number=step_num,
                        role="planner",
                        action=f"replan#{replans_used}",
                        observation=review.summary,
                        status="success",
                        execution_duration=time.perf_counter() - t_rev,
                    )
                    continue

                if review.outcome == "complete":
                    self.runs.add_step(
                        run_id=run.id,
                        step_number=step_num,
                        role="planner",
                        action="complete",
                        observation=review.final_answer or review.summary,
                        status="success",
                        execution_duration=time.perf_counter() - t_rev,
                    )
                    run = self.runs.update(
                        run,
                        status="completed",
                        total_steps=step_num,
                        final_answer=review.final_answer or review.summary,
                        completed=True,
                    )
                    self.tracer.build_and_save(
                        run,
                        extra={"plan_history": plan_history, "replans_used": replans_used},
                    )
                    return run

                if review.outcome == "fail":
                    self.runs.add_step(
                        run_id=run.id,
                        step_number=step_num,
                        role="planner",
                        action="fail",
                        observation=review.summary,
                        status="error",
                        execution_duration=time.perf_counter() - t_rev,
                    )
                    run = self.runs.update(
                        run,
                        status="failed",
                        total_steps=step_num,
                        error_message=review.summary,
                        completed=True,
                    )
                    self.tracer.build_and_save(
                        run,
                        extra={"plan_history": plan_history, "replans_used": replans_used},
                    )
                    return run

                # continue
                self.runs.add_step(
                    run_id=run.id,
                    step_number=step_num,
                    role="planner",
                    action="review_continue",
                    observation=review.summary,
                    status="success",
                    execution_duration=time.perf_counter() - t_rev,
                )

            # Out of steps
            msg = f"L4 orchestrator hit max_steps ({self.max_steps})."
            self.guardrails.record(
                run_id=run.id,
                event_type="step_limit",
                severity="warning",
                description=msg,
            )
            status = "completed" if completed_results and not any(t.status == "pending" for t in plan.tasks) else "step_limit_reached"
            final_answer = (
                "Completed planned tasks: " + " | ".join(f"{r['task_id']}={r['observation']}" for r in completed_results)
                if status == "completed"
                else msg
            )
            run = self.runs.update(
                run,
                status=status,
                total_steps=step_num,
                final_answer=final_answer,
                error_message=None if status == "completed" else msg,
                completed=True,
            )
            self.tracer.build_and_save(
                run,
                extra={"plan_history": plan_history, "replans_used": replans_used},
            )
            return run
        except Exception as exc:
            run = self.runs.update(
                run,
                status="failed",
                total_steps=step_num,
                error_message=str(exc),
                completed=True,
            )
            self.tracer.build_and_save(run, extra={"plan_history": plan_history, "replans_used": replans_used})
            return run
