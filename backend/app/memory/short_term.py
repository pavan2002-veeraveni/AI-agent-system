from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ShortTermMemory:
    """In-run working memory tracking goal, state, and step observations."""

    goal: str
    run_id: str | None = None
    conversation_history: list[dict[str, str]] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    context: dict[str, Any] = field(default_factory=dict)

    def add_decision(self, step: int, action: str, args: dict[str, Any], summary: str = "") -> None:
        self.events.append(
            {
                "type": "decision",
                "step": step,
                "action": action,
                "args": args,
                "summary": summary,
            }
        )

    def add_observation(
        self,
        step: int,
        tool_name: str,
        observation: str,
        status: str = "success",
    ) -> None:
        self.events.append(
            {
                "type": "observation",
                "step": step,
                "tool_name": tool_name,
                "observation": observation,
                "status": status,
            }
        )

    def to_prompt_history(self) -> list[dict[str, Any]]:
        return list(self.events)
