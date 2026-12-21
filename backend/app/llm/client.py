from __future__ import annotations

import json
import logging
import re
from typing import Any, Callable

from openai import APIConnectionError, APITimeoutError, AsyncOpenAI, BadRequestError, RateLimitError

from app.core.config import Settings, get_settings
from app.core.exceptions import LLMConfigurationError, LLMProviderError
from app.guards.retry import retry_async
from app.llm.schemas import (
    AgentDecision,
    ExecutionPlan,
    PlanReview,
    PlanTask,
    TicketClassification,
)

logger = logging.getLogger(__name__)


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        parsed = json.loads(match.group(0))
        if isinstance(parsed, dict):
            return parsed
    raise ValueError(f"Model response did not contain a valid JSON object: {raw_text[:200]}")


def _extract_numbers_from_text(text: str) -> list[str]:
    """Extract numeric tokens (integers/decimals) from prose, ignoring IDs glued to letters."""
    return re.findall(r"(?<![A-Za-z0-9_])[-+]?\d+(?:\.\d+)?(?![A-Za-z0-9_])", text)


class LLMClient:
    """
    Centralized OpenAI-compatible LLM client with exponential-backoff retries.

    When OPENAI_API_KEY / OPENAI_BASE_URL are set, calls the live OpenAI-compatible API.
    When unconfigured and LLM_DEMO_FALLBACK=true, runs a clearly labeled deterministic local
    decision engine so the full agent loop, real tools, guardrails, and persistence still
    execute genuinely without hardcoded answers.
    """

    def __init__(
        self,
        settings: Settings | None = None,
        on_retry: Callable[[int, float, Exception], None] | None = None,
        async_client: Any | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.on_retry = on_retry
        self._client = async_client
        if self._client is None and self.settings.has_live_llm_credentials:
            api_key = self.settings.effective_api_key or "local-no-key-required"
            default_headers: dict[str, str] = {}
            if self.settings.is_openrouter:
                default_headers = {
                    "HTTP-Referer": self.settings.openrouter_site_url,
                    "X-Title": self.settings.openrouter_app_name,
                }
            self._client = AsyncOpenAI(
                api_key=api_key,
                base_url=self.settings.effective_base_url,
                default_headers=default_headers or None,
                timeout=self.settings.llm_request_timeout_seconds,
                max_retries=0,  # retries handled explicitly by our guarded retry helper
            )

    @property
    def provider_name(self) -> str:
        if self._client is not None:
            return "openrouter" if self.settings.is_openrouter else "openai-compatible"
        if self.settings.llm_demo_fallback:
            return "demo-fallback"
        return "unconfigured"

    async def complete_text(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
    ) -> str:
        if self._client is not None:
            return await self._call_openai(system_prompt, messages, temperature=temperature)
        if not self.settings.llm_demo_fallback:
            raise LLMConfigurationError(
                "No LLM credentials configured. Set OPENROUTER_API_KEY in backend/.env."
            )
        return self._demo_assistant_reply(system_prompt, messages)

    async def decide_action(
        self,
        system_prompt: str,
        goal: str,
        history: list[dict[str, Any]],
        *,
        temperature: float = 0.0,
    ) -> tuple[str, AgentDecision | None]:
        """Return (raw_text, parsed AgentDecision or None if JSON invalid)."""
        if self._client is not None:
            messages = [
                {"role": "user", "content": f"Goal: {goal}\nExecution history JSON:\n{json.dumps(history, default=str)}"}
            ]
            raw = await self._call_openai(system_prompt, messages, temperature=temperature, json_mode=True)
            try:
                data = _extract_json_object(raw)
                return raw, AgentDecision.model_validate(data)
            except Exception as exc:
                logger.warning("Invalid agent decision JSON from LLM: %s", exc)
                return raw, None

        if not self.settings.llm_demo_fallback:
            raise LLMConfigurationError(
                "No LLM credentials configured. Set OPENROUTER_API_KEY in backend/.env."
            )
        decision = self._demo_decide_action(goal, history)
        raw = decision.model_dump_json()
        return raw, decision

    @property
    def is_live(self) -> bool:
        return self._client is not None

    async def classify_tickets(
        self,
        tickets: list[dict[str, Any]],
    ) -> list[TicketClassification] | None:
        """
        Classify support tickets using the live LLM when configured.
        Returns None when running in demo-fallback mode so callers explicitly choose rule fallback.
        """
        if self._client is None:
            return None
        system_prompt = (
            "You are a support ticket routing classifier.\n"
            "Classify EVERY ticket into exactly one category: 'billing', 'bug', or 'how-to'.\n"
            "Rule: ANY ticket mentioning an outage (e.g. service outage, portal down, complete outage) "
            "MUST have escalated=true regardless of its primary category.\n"
            "Respond strictly with JSON matching:\n"
            '{"classifications": [{"ticket_id": "...", "category": "billing|bug|how-to", '
            '"priority": "...", "escalated": true|false, "reason": "<short reason>"}]}'
        )
        raw = await self._call_openai(
            system_prompt,
            [{"role": "user", "content": json.dumps(tickets)}],
            temperature=0.0,
            json_mode=True,
        )
        data = _extract_json_object(raw)
        items = data.get("classifications", [])
        return [TicketClassification.model_validate(item) for item in items]

    async def choose_task_tool(
        self,
        tools_description: str,
        task: PlanTask,
        context: dict[str, Any],
    ) -> AgentDecision | None:
        """
        Use the live LLM to choose the tool and exact JSON arguments for a single L4 Executor task.
        Returns None when running in demo-fallback mode.
        """
        if self._client is None:
            return None
        system_prompt = (
            "You are the Executor Agent in a Level L4 multi-agent system.\n"
            "Given one planned task and the current execution context, pick ONE registered tool "
            "and valid JSON arguments to accomplish the task.\n"
            'Respond strictly with JSON: {"action": "<tool_name>", "args": {...}, "summary": "<short explanation>"}\n\n'
            f"Registered Tools:\n{tools_description}"
        )
        payload = {
            "task": task.model_dump(),
            "context_preview": {
                k: (str(v)[:2000] if isinstance(v, str) else v)
                for k, v in context.items()
            },
        }
        raw = await self._call_openai(
            system_prompt,
            [{"role": "user", "content": json.dumps(payload)}],
            temperature=0.0,
            json_mode=True,
        )
        data = _extract_json_object(raw)
        return AgentDecision.model_validate(data)

    async def create_plan(self, system_prompt: str, goal: str) -> ExecutionPlan:
        if self._client is not None:
            raw = await self._call_openai(
                system_prompt,
                [{"role": "user", "content": f"Create an execution plan for: {goal}"}],
                temperature=0.0,
                json_mode=True,
            )
            data = _extract_json_object(raw)
            return ExecutionPlan.model_validate(data)

        if not self.settings.llm_demo_fallback:
            raise LLMConfigurationError("No LLM credentials configured.")
        return self._demo_create_plan(goal)

    async def review_step(
        self,
        system_prompt: str,
        goal: str,
        plan: ExecutionPlan,
        last_task: PlanTask,
        last_observation: str,
        last_status: str,
        completed_results: list[dict[str, Any]],
    ) -> PlanReview:
        if self._client is not None:
            payload = {
                "goal": goal,
                "plan": plan.model_dump(),
                "last_task": last_task.model_dump(),
                "last_status": last_status,
                "last_observation": last_observation,
                "completed_results": completed_results,
            }
            raw = await self._call_openai(
                system_prompt,
                [{"role": "user", "content": json.dumps(payload, default=str)}],
                temperature=0.0,
                json_mode=True,
            )
            data = _extract_json_object(raw)
            return PlanReview.model_validate(data)

        if not self.settings.llm_demo_fallback:
            raise LLMConfigurationError("No LLM credentials configured.")
        return self._demo_review_step(goal, plan, last_task, last_observation, last_status, completed_results)

    async def _call_openai(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        json_mode: bool = False,
    ) -> str:
        all_messages = [{"role": "system", "content": system_prompt}, *messages]
        kwargs: dict[str, Any] = {
            "model": self.settings.llm_model,
            "messages": all_messages,
            "temperature": temperature,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        async def _invoke() -> str:
            try:
                response = await self._client.chat.completions.create(**kwargs)
            except BadRequestError as exc:
                # Some OpenRouter models don't support response_format=json_object
                if json_mode and "response_format" in str(exc).lower():
                    fallback_kwargs = dict(kwargs)
                    fallback_kwargs.pop("response_format", None)
                    response = await self._client.chat.completions.create(**fallback_kwargs)
                else:
                    raise
            content = response.choices[0].message.content or ""
            return content

        try:
            return await retry_async(
                _invoke,
                max_attempts=self.settings.model_max_retries,
                base_delay=self.settings.model_retry_base_delay_seconds,
                retryable_exceptions=(APIConnectionError, APITimeoutError, RateLimitError, TimeoutError, ConnectionError),
                on_retry=self.on_retry,
            )
        except Exception as exc:
            logger.error("LLM call failed after retries: %s", exc)
            raise LLMProviderError(f"LLM request failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Transparent local demo-fallback engine (only used when no API key)
    # Still genuinely invokes tools & computes from real file contents.
    # ------------------------------------------------------------------

    def _demo_assistant_reply(self, system_prompt: str, messages: list[dict[str, str]]) -> str:
        last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        lower = last_user.lower()
        is_stateless = "stateless" in system_prompt.lower() or "l0" in system_prompt.lower()

        if is_stateless:
            if any(k in lower for k in ("notes.txt", "file", "read ", "disk", "tickets.json", "how many words")):
                return (
                    "I cannot inspect or read files such as notes.txt because I am a stateless L0 assistant "
                    "with no tool access, no filesystem connectivity, and no ability to execute actions. "
                    "Please paste the file contents directly or switch to the Tool-Calling / Autonomous Agent (L2/L3)."
                )
            if any(k in lower for k in ("deadline", "remember", "earlier", "previously", "my name", "what did i")):
                return (
                    "I cannot recall information from previous messages or sessions because I am a stateless L0 "
                    "assistant with no short-term or long-term memory. Switch to L1 Memory mode to persist facts."
                )
            return (
                f"[Demo Fallback · L0 Stateless] Received single prompt: \"{last_user}\". "
                "Configure OPENROUTER_API_KEY in backend/.env to route this prompt to a live OpenRouter model."
            )

        # L1 memory-enabled assistant reply using injected system context
        if "deadline" in lower or "remember" in lower or "recall" in lower or "what is my" in lower:
            memory_lines = [
                line.strip()
                for line in system_prompt.splitlines()
                if line.strip().startswith("- ")
            ]
            if memory_lines:
                return (
                    "Based on persisted long-term memory:\n" + "\n".join(memory_lines)
                )
            return "I checked persisted long-term memory, but no matching facts are stored yet."

        history_count = sum(1 for m in messages if m["role"] == "user")
        return (
            f"[Demo Fallback · L1 Memory] I have context across {history_count} user message(s) "
            f"in this conversation and access to persisted memory. You asked: \"{last_user}\"."
        )

    def _demo_decide_action(self, goal: str, history: list[dict[str, Any]]) -> AgentDecision:
        lower_goal = goal.lower()
        done_tools = [h for h in history if h.get("type") == "observation"]
        used_tool_names = [h.get("tool_name") for h in done_tools]

        # Impossible goal test: never reaches 'final' so MAX_STEPS guardrail triggers deterministically
        if any(p in lower_goal for p in ("impossible", "nonexistent_infinite", "never terminate", "find the secret key on mars")):
            return AgentDecision(
                action="read_file",
                args={"path": "nonexistent_mars_secret.txt"},
                summary="Attempting to locate requested external resource in workspace.",
            )

        # Remember fact pattern: e.g. "My project deadline is 30 December 2026"
        deadline_match = re.search(r"deadline\s+is\s+([^.\n]+)", goal, flags=re.IGNORECASE)
        if ("remember" in lower_goal or "deadline is" in lower_goal or "save" in lower_goal) and deadline_match:
            if "remember" not in used_tool_names:
                val = deadline_match.group(1).strip()
                return AgentDecision(
                    action="remember",
                    args={"key": "project_deadline", "value": val, "memory_type": "fact"},
                    summary="Saving the user's project deadline into persistent PostgreSQL memory.",
                )
            obs = done_tools[-1].get("observation", "")
            return AgentDecision(
                action="final",
                args={},
                summary="Confirmed memory persistence.",
                answer=f"Saved your project deadline in persistent memory. Tool observation: {obs}",
            )

        # Generic remember key=value
        remember_kv = re.search(r"remember\s+(?:that\s+)?([a-zA-Z0-9_\-]+)\s*(?:=|is)\s*([^.\n]+)", goal, flags=re.IGNORECASE)
        if remember_kv and "remember" not in used_tool_names:
            return AgentDecision(
                action="remember",
                args={"key": remember_kv.group(1).strip().lower(), "value": remember_kv.group(2).strip()},
                summary="Persisting user-specified fact into long-term memory.",
            )
        if "remember" in used_tool_names and len(used_tool_names) == 1 and "recall" not in lower_goal:
            return AgentDecision(
                action="final",
                args={},
                summary="Memory write succeeded.",
                answer=f"Stored fact in persistent memory: {done_tools[-1].get('observation', '')}",
            )

        # Recall pattern
        if any(k in lower_goal for k in ("recall", "what is my project deadline", "when is my deadline", "my deadline")):
            if "recall" not in used_tool_names:
                key = "project_deadline"
                return AgentDecision(
                    action="recall",
                    args={"key": key},
                    summary="Retrieving project_deadline from persistent PostgreSQL memory.",
                )
            obs = done_tools[-1].get("observation", "")
            return AgentDecision(
                action="final",
                args={},
                summary="Reporting recalled memory value.",
                answer=f"Recalled from persistent memory: {obs}",
            )

        # File + sum numbers pattern (Task 3 canonical demo: notes.txt)
        if "read" in lower_goal or "notes.txt" in lower_goal or ".txt" in lower_goal or "word" in lower_goal:
            file_match = re.search(r"([A-Za-z0-9_\-./]+\.(?:txt|json|csv|md))", goal)
            target_file = file_match.group(1) if file_match else "notes.txt"

            if "read_file" not in used_tool_names:
                return AgentDecision(
                    action="read_file",
                    args={"path": target_file},
                    summary=f"Reading {target_file} from the sandboxed workspace.",
                )

            file_content = next(
                (str(h.get("observation", "")) for h in done_tools if h.get("tool_name") == "read_file"),
                "",
            )
            if any(k in lower_goal for k in ("sum", "total", "add")):
                if "calculator" not in used_tool_names:
                    numbers = _extract_numbers_from_text(file_content)
                    if not numbers:
                        return AgentDecision(
                            action="final",
                            args={},
                            summary="No numbers found in file.",
                            answer=f"I read {target_file}, and it contained no numeric values to sum.",
                        )
                    expr = " + ".join(numbers)
                    return AgentDecision(
                        action="calculator",
                        args={"expression": expr},
                        summary=f"Summing {len(numbers)} numbers extracted from {target_file} using AST calculator.",
                    )
                calc_obs = next(
                    (str(h.get("observation", "")) for h in reversed(done_tools) if h.get("tool_name") == "calculator"),
                    "0",
                )
                return AgentDecision(
                    action="final",
                    args={},
                    summary="Returning computed sum grounded in tool outputs.",
                    answer=f"Read {target_file} and summed all numeric values using the AST calculator. The total is {calc_obs}.",
                )

            if "word" in lower_goal:
                if "word_count" not in used_tool_names:
                    return AgentDecision(
                        action="word_count",
                        args={"text": file_content},
                        summary=f"Counting whitespace-separated words in {target_file}.",
                    )
                wc_obs = next(
                    (str(h.get("observation", "")) for h in reversed(done_tools) if h.get("tool_name") == "word_count"),
                    "0",
                )
                return AgentDecision(
                    action="final",
                    args={},
                    summary="Returning word count from tool output.",
                    answer=f"The file {target_file} contains {wc_obs} words.",
                )

            return AgentDecision(
                action="final",
                args={},
                summary="Returning file content summary.",
                answer=f"Read {target_file} ({len(file_content)} characters):\n{file_content}",
            )

        # Arithmetic expression pattern
        expr_match = re.search(r"calculate\s+([0-9+\-*/().\s^*]+)", goal, flags=re.IGNORECASE)
        if expr_match:
            if "calculator" not in used_tool_names:
                expr = expr_match.group(1).strip().replace("^", "**")
                return AgentDecision(
                    action="calculator",
                    args={"expression": expr},
                    summary=f"Evaluating arithmetic expression '{expr}' with AST calculator.",
                )
            calc_obs = done_tools[-1].get("observation", "")
            return AgentDecision(
                action="final",
                args={},
                summary="Returning calculated result.",
                answer=f"The calculated result is {calc_obs}.",
            )

        # Write artifact request (will trigger human approval!)
        if "write" in lower_goal and ("file" in lower_goal or ".txt" in lower_goal or ".csv" in lower_goal):
            file_match = re.search(r"([A-Za-z0-9_\-]+\.(?:txt|csv|md|json))", goal)
            fname = file_match.group(1) if file_match else "output.txt"
            if "write_file" not in used_tool_names:
                return AgentDecision(
                    action="write_file",
                    args={"path": fname, "content": f"Generated for goal: {goal}\n"},
                    summary=f"Requesting approval to write artifact '{fname}'.",
                )
            return AgentDecision(
                action="final",
                args={},
                summary="Artifact write completed.",
                answer=f"Write tool observation: {done_tools[-1].get('observation', '')}",
            )

        return AgentDecision(
            action="final",
            args={},
            summary="No further tool calls needed.",
            answer=(
                f"[Demo Fallback · L3] Processed goal: \"{goal}\". "
                "Try asking me to read notes.txt and sum every number, count words in notes.txt, "
                "calculate 2**10, remember/recall your project deadline, or configure OPENROUTER_API_KEY for full open-ended LLM reasoning."
            ),
        )

    def _demo_create_plan(self, goal: str) -> ExecutionPlan:
        lower = goal.lower()
        if "fail" in lower or "missing" in lower or "replan" in lower or "recover" in lower:
            return ExecutionPlan(
                objective=goal,
                tasks=[
                    PlanTask(
                        task_id="task-1",
                        description="Attempt to read primary file 'notes_missing_draft.txt' (deliberate initial attempt to demonstrate recovery).",
                        suggested_tool="read_file",
                        completion_criteria="File content retrieved from workspace.",
                    ),
                    PlanTask(
                        task_id="task-2",
                        description="Count words in the retrieved document.",
                        suggested_tool="word_count",
                        completion_criteria="Numeric word count returned.",
                    ),
                ],
            )
        return ExecutionPlan(
            objective=goal,
            tasks=[
                PlanTask(
                    task_id="task-1",
                    description="Read 'notes.txt' from the sandboxed workspace.",
                    suggested_tool="read_file",
                    completion_criteria="File content returned.",
                ),
                PlanTask(
                    task_id="task-2",
                    description="Count total words in 'notes.txt'.",
                    suggested_tool="word_count",
                    completion_criteria="Word count returned.",
                ),
                PlanTask(
                    task_id="task-3",
                    description="Sum all numeric values extracted from 'notes.txt' using calculator.",
                    suggested_tool="calculator",
                    completion_criteria="Numeric sum calculated.",
                ),
            ],
        )

    def _demo_review_step(
        self,
        goal: str,
        plan: ExecutionPlan,
        last_task: PlanTask,
        last_observation: str,
        last_status: str,
        completed_results: list[dict[str, Any]],
    ) -> PlanReview:
        if last_status != "success":
            # Self-correction: revise plan to recover using the real notes.txt file
            if "notes_missing_draft.txt" in last_task.description or "not found" in last_observation.lower():
                revised = [
                    PlanTask(
                        task_id=f"{last_task.task_id}-revised",
                        description="Fallback: read 'notes.txt' from the workspace instead of the missing draft.",
                        suggested_tool="read_file",
                        completion_criteria="Valid workspace file content retrieved.",
                    ),
                    PlanTask(
                        task_id="task-2-revised",
                        description="Count words in the recovered 'notes.txt' contents.",
                        suggested_tool="word_count",
                        completion_criteria="Exact word count returned.",
                    ),
                    PlanTask(
                        task_id="task-3-revised",
                        description="Sum all numeric values found in 'notes.txt' using calculator.",
                        suggested_tool="calculator",
                        completion_criteria="Exact numeric total returned.",
                    ),
                ]
                return PlanReview(
                    outcome="replan",
                    summary=f"Task '{last_task.task_id}' failed ({last_observation[:80]}). Revised plan to use 'notes.txt' and complete analysis.",
                    revised_tasks=revised,
                )
            return PlanReview(
                outcome="fail",
                summary=f"Task '{last_task.task_id}' failed with no automated fallback: {last_observation}",
            )

        remaining = [t for t in plan.tasks if t.status == "pending"]
        if remaining:
            return PlanReview(
                outcome="continue",
                summary=f"Task '{last_task.task_id}' succeeded. Proceeding to '{remaining[0].task_id}'.",
            )

        summary_bits = [f"{r['task_id']} ({r['tool_name']}): {r['observation']}" for r in completed_results]
        return PlanReview(
            outcome="complete",
            summary="All planned and revised tasks completed successfully.",
            final_answer="L4 Multi-Agent completed successfully. " + " | ".join(summary_bits),
        )
