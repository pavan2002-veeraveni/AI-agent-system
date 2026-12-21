from __future__ import annotations

from typing import Any

from app.tools.registry import ToolRegistry


def prepare_safe_replay(trace_data: dict[str, Any], registry: ToolRegistry) -> dict[str, Any]:
    """
    Generate a safe replay plan from a stored trace.
    NEVER auto-executes write/delete operations (requires_approval=True); marks them as requiring fresh approval.
    """
    replay_steps: list[dict[str, Any]] = []
    skipped_writes = 0
    for step in trace_data.get("steps", []):
        tool_name = step.get("tool_name")
        if not tool_name:
            replay_steps.append(
                {
                    "step": step.get("step"),
                    "action": step.get("action"),
                    "replay_mode": "inspect_only",
                    "reason": "Non-tool step preserved for audit inspection.",
                }
            )
            continue

        tool = registry.get(tool_name)
        if tool and tool.requires_approval:
            skipped_writes += 1
            replay_steps.append(
                {
                    "step": step.get("step"),
                    "action": step.get("action"),
                    "tool_name": tool_name,
                    "replay_mode": "requires_fresh_approval",
                    "reason": "Mutating tool is never auto-executed during replay.",
                }
            )
        else:
            replay_steps.append(
                {
                    "step": step.get("step"),
                    "action": step.get("action"),
                    "tool_name": tool_name,
                    "replay_mode": "safe_read_only",
                    "reason": "Read-only/deterministic step eligible for re-execution.",
                }
            )

    return {
        "source_run_id": trace_data.get("run_id"),
        "goal": trace_data.get("goal"),
        "skipped_write_operations": skipped_writes,
        "steps": replay_steps,
    }
