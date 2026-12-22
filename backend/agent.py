"""
Task 3 — The Autonomous Agent Loop (Level L3).

Standalone module matching the Topic 1 assessment specification:
  - Strict JSON decision per step (action, args, summary, answer)
  - Reason -> Act -> Observe loop capped at MAX_STEPS (default 8)
  - Wired with guards.py for EVERY model call (with_retry) and EVERY tool call
    (validate_args, call_with_timeout, require_confirmation for mutating tools)
  - Snapshots every run to backend/traces/run_<id>.json via memory.snapshot()

Run:
    python backend/agent.py
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from openai import OpenAI

from app.core.config import get_settings
from guards import MAX_STEPS, call_with_timeout, require_confirmation, validate_args, with_retry
from memory import snapshot
from tools import TOOLS, describe_tools

SYSTEM = f"""You are an autonomous agent. Work step by step toward the user's goal.
Tools:
{describe_tools()}
Reply with ONLY one JSON object (no markdown fences, no hidden chain-of-thought):
{{"summary": "<concise action explanation>", "action": "tool_name|final", "args": {{}}, "answer": "<only when action=final>"}}"""


def _get_client() -> tuple[OpenAI, str]:
    settings = get_settings()
    api_key = settings.effective_api_key or os.environ.get("OPENROUTER_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "No LLM API key found. Set OPENROUTER_API_KEY or OPENAI_API_KEY in backend/.env or environment."
        )
    headers = {}
    if settings.is_openrouter:
        headers = {
            "HTTP-Referer": settings.openrouter_site_url,
            "X-Title": settings.openrouter_app_name,
        }
    client = OpenAI(
        api_key=api_key,
        base_url=settings.effective_base_url,
        default_headers=headers or None,
        timeout=settings.llm_request_timeout_seconds,
        max_retries=0,
    )
    return client, settings.llm_model


@with_retry(attempts=3, base=0.8)
def _call_model(client: OpenAI, model: str, history: list[dict[str, str]]) -> str:
    resp = client.chat.completions.create(
        model=model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=history,
    )
    return resp.choices[0].message.content or ""


def run(goal: str, *, max_steps: int = MAX_STEPS, timeout_seconds: float = 5.0) -> dict[str, Any]:
    """Execute the guarded Reason -> Act -> Observe loop and snapshot the trace."""
    client, model = _get_client()
    run_id = uuid.uuid4().hex[:12]
    history: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": goal},
    ]
    trace: list[dict[str, Any]] = []

    for step in range(1, max_steps + 1):
        raw = _call_model(client, model, history)
        try:
            decision = json.loads(raw)
        except json.JSONDecodeError:
            history.append({"role": "user", "content": "Invalid JSON. Reply with one JSON object only."})
            trace.append({"step": step, "action": "invalid_json", "observation": raw[:200]})
            continue

        action = str(decision.get("action", "")).strip()
        args = decision.get("args", {})
        trace.append({"step": step, "summary": decision.get("summary", ""), "action": action, "args": args})

        if action == "final":
            answer = str(decision.get("answer", ""))
            trace[-1]["observation"] = answer
            trace_file = snapshot(run_id, {"run_id": run_id, "goal": goal, "status": "completed", "answer": answer, "trace": trace})
            return {"run_id": run_id, "status": "completed", "answer": answer, "trace_file": str(trace_file), "trace": trace}

        tool = TOOLS.get(action)
        if tool is None:
            observation = f"Unknown tool: {action}"
        else:
            schema_err = validate_args(action, args, tool["args"])
            if schema_err is not None:
                observation = schema_err
            elif tool.get("requires_approval") and not require_confirmation(action, args):
                observation = f"Denied: user did not approve '{action}'."
            else:
                observation = call_with_timeout(tool["fn"], args, seconds=timeout_seconds)

        trace[-1]["observation"] = observation
        history.append({"role": "assistant", "content": raw})
        history.append({"role": "user", "content": f"Observation: {observation}"})

    msg = f"Step limit reached ({max_steps}) without a final answer."
    trace_file = snapshot(run_id, {"run_id": run_id, "goal": goal, "status": "step_limit_reached", "answer": msg, "trace": trace})
    return {"run_id": run_id, "status": "step_limit_reached", "answer": msg, "trace_file": str(trace_file), "trace": trace}


if __name__ == "__main__":
    goal_arg = " ".join(sys.argv[1:]) or "Read notes.txt, sum every number in it, report the total."
    print(json.dumps(run(goal_arg), indent=2))
