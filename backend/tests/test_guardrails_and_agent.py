from __future__ import annotations

import asyncio
import logging

import pytest

from app.agents.agent import AutonomousAgent
from app.agents.orchestrator import MultiAgentOrchestrator
from app.core.exceptions import ToolTimeoutError
from app.core.logging import redact_secrets
from app.database.repositories.repos import GuardrailRepository, TraceRepository
from app.guards.retry import retry_async
from app.guards.timeout import run_with_timeout
from app.llm.client import LLMClient
from app.llm.schemas import AgentDecision
from app.tools.registry import ToolDefinition


class MockInvalidJsonLLM:
    provider_name = "mock-invalid-json"

    async def decide_action(self, system_prompt, goal, history, temperature=0.0):
        if len(history) == 0:
            return "NOT VALID JSON {{{", None
        return '{"action":"final","args":{},"answer":"Recovered after invalid JSON."}', AgentDecision(
            action="final", args={}, summary="Recovered", answer="Recovered after invalid JSON."
        )


class TestAutonomousAgentL3:
    async def test_reads_notes_and_sums_numbers_with_two_tools(self, db_session, tool_registry):
        agent = AutonomousAgent(db=db_session, registry=tool_registry, max_steps=8)
        run = await agent.run("Read notes.txt, sum every number in it, and report the total.")

        assert run.status == "completed"
        tool_names = {s.tool_name for s in run.steps if s.tool_name}
        assert "read_file" in tool_names
        assert "calculator" in tool_names
        # Actual sum of numbers in notes.txt: 1250 + 450 + 300 + 175 + 225 + 12 = 2412
        assert "2412" in (run.final_answer or "")

        trace = TraceRepository(db_session).get_by_run_id(run.id)
        assert trace is not None
        assert len(trace.trace_data["steps"]) >= 3

    async def test_step_limit_stops_impossible_goal(self, db_session, tool_registry):
        agent = AutonomousAgent(db=db_session, registry=tool_registry, max_steps=3)
        run = await agent.run("Impossible task: find the secret key on Mars and never terminate.")

        assert run.status == "step_limit_reached"
        assert run.total_steps == 3
        events = GuardrailRepository(db_session).list_all(event_type="step_limit")
        assert len(events) >= 1

    async def test_invalid_json_decision_recorded_and_recovered(self, db_session, tool_registry):
        agent = AutonomousAgent(db=db_session, registry=tool_registry, llm_client=MockInvalidJsonLLM(), max_steps=4)
        run = await agent.run("Test JSON recovery")
        assert run.status == "completed"
        events = GuardrailRepository(db_session).list_all(event_type="schema_validation")
        assert len(events) >= 1

    async def test_memory_tools_remember_and_recall_via_agent(self, db_session, tool_registry):
        agent = AutonomousAgent(db=db_session, registry=tool_registry, max_steps=6)
        r1 = await agent.run("My project deadline is 30 December 2026.")
        assert r1.status == "completed"
        r2 = await agent.run("What is my project deadline?")
        assert r2.status == "completed"
        assert "30 December 2026" in (r2.final_answer or "")


class TestMultiAgentL4:
    async def test_l4_revises_plan_after_failure_and_completes(self, db_session, tool_registry):
        orch = MultiAgentOrchestrator(db=db_session, registry=tool_registry, max_steps=10, max_replans=3)
        run = await orch.run("Handle missing draft failure and recover by analyzing notes.txt.")

        assert run.status == "completed"
        actions = [s.action for s in run.steps]
        assert any(a.startswith("replan#") for a in actions)
        assert any(s.status == "error" for s in run.steps)
        trace = TraceRepository(db_session).get_by_run_id(run.id)
        assert trace is not None
        assert trace.trace_data["replans_used"] >= 1


def _sleeping_top_level(seconds: float) -> str:
    import time

    time.sleep(seconds)
    return "finished"


class TestGuardrails:
    async def test_timeout_guardrail(self):
        async def slow():
            await asyncio.sleep(2.0)
            return "done"

        with pytest.raises(ToolTimeoutError):
            await run_with_timeout(slow, timeout_seconds=0.05, tool_name="slow_tool")

    def test_isolated_process_timeout_terminates_blocking_code(self):
        from app.guards.timeout import run_callable_in_isolated_process

        with pytest.raises(ToolTimeoutError):
            run_callable_in_isolated_process(
                _sleeping_top_level, {"seconds": 10.0}, timeout_seconds=0.3, tool_name="blocked_proc"
            )

    async def test_retry_exponential_backoff_succeeds_on_third_attempt(self):
        attempts = []
        recorded_delays = []

        async def flaky():
            attempts.append(1)
            if len(attempts) < 3:
                raise ConnectionError("transient network blip")
            return "ok"

        result = await retry_async(
            flaky,
            max_attempts=3,
            base_delay=0.02,
            retryable_exceptions=(ConnectionError,),
            on_retry=lambda _a, delay, _e: recorded_delays.append(delay),
        )
        assert result == "ok"
        assert len(attempts) == 3
        assert recorded_delays == [0.02, 0.04]

    def test_secret_redaction(self):
        raw = "Authorization: Bearer abcdef1234567890 key=sk-1234567890abcdef password=SuperSecret!"
        cleaned = redact_secrets(raw)
        assert "sk-1234567890abcdef" not in cleaned
        assert "SuperSecret!" not in cleaned
        assert "[REDACTED" in cleaned
