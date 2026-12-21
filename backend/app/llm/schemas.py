from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AgentDecision(BaseModel):
    """Structured action decision returned by the LLM in L3/L4 loops."""

    model_config = ConfigDict(extra="ignore")

    action: str = Field(..., min_length=1, description="Tool name or 'final'.")
    args: dict[str, Any] = Field(default_factory=dict, description="Tool arguments dictionary.")
    summary: str = Field(
        default="",
        description="Concise user-facing explanation of the chosen action (never hidden chain-of-thought).",
    )
    answer: str | None = Field(
        default=None,
        description="Final user-facing answer when action == 'final'.",
    )


class PlanTask(BaseModel):
    """Single task produced by the L4 Planner Agent."""

    model_config = ConfigDict(extra="ignore")

    task_id: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    suggested_tool: str | None = None
    completion_criteria: str = ""
    status: Literal["pending", "completed", "failed", "skipped"] = "pending"


class ExecutionPlan(BaseModel):
    """Ordered plan produced by the L4 Planner Agent."""

    model_config = ConfigDict(extra="ignore")

    objective: str
    tasks: list[PlanTask] = Field(default_factory=list)
    revision_reason: str | None = None


class PlanReview(BaseModel):
    """Planner review decision after an Executor task finishes."""

    model_config = ConfigDict(extra="ignore")

    outcome: Literal["continue", "replan", "complete", "fail"]
    summary: str
    revised_tasks: list[PlanTask] | None = None
    final_answer: str | None = None


class TicketClassification(BaseModel):
    """Structured classification result for Scenario B."""

    model_config = ConfigDict(extra="ignore")

    ticket_id: str
    category: Literal["billing", "bug", "how-to"]
    priority: str
    escalated: bool
    reason: str
