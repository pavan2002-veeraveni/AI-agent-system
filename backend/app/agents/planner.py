from __future__ import annotations

from typing import Any

from app.llm.client import LLMClient
from app.llm.prompts import build_planner_review_prompt, build_planner_system_prompt
from app.llm.schemas import ExecutionPlan, PlanReview, PlanTask


class PlannerAgent:
    """L4 Planner Agent responsible for task decomposition, review, and replanning on failure."""

    def __init__(self, llm_client: LLMClient, tools_description: str) -> None:
        self.llm = llm_client
        self.tools_description = tools_description

    async def create_plan(self, goal: str) -> ExecutionPlan:
        system_prompt = build_planner_system_prompt(self.tools_description)
        return await self.llm.create_plan(system_prompt, goal)

    async def review_and_replan(
        self,
        *,
        goal: str,
        plan: ExecutionPlan,
        last_task: PlanTask,
        last_observation: str,
        last_status: str,
        completed_results: list[dict[str, Any]],
    ) -> PlanReview:
        system_prompt = build_planner_review_prompt()
        return await self.llm.review_step(
            system_prompt=system_prompt,
            goal=goal,
            plan=plan,
            last_task=last_task,
            last_observation=last_observation,
            last_status=last_status,
            completed_results=completed_results,
        )
