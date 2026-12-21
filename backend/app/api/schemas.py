from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=10000)
    mode: Literal["L0", "L1"] = "L0"
    conversation_id: uuid.UUID | None = None
    title: str | None = None


class AgentRunRequest(BaseModel):
    goal: str = Field(..., min_length=1, max_length=5000)
    agent_level: Literal["L2", "L3", "L4"] = "L3"
    conversation_id: uuid.UUID | None = None
    max_steps: int | None = Field(default=None, ge=1, le=25)


class ToolExecuteRequest(BaseModel):
    arguments: dict[str, Any] = Field(default_factory=dict)
    approval_id: uuid.UUID | None = None
    run_id: uuid.UUID | None = None


class MemoryCreateRequest(BaseModel):
    key: str = Field(..., min_length=1, max_length=191)
    value: str = Field(..., min_length=1)
    memory_type: str = Field(default="fact", max_length=64)
    scope: str = Field(default="global", max_length=128)
    allow_overwrite: bool = True


class ScenarioRunRequest(BaseModel):
    input_file: str = "tickets.json"
    output_file: str = "routing.csv"
    approval_id: uuid.UUID | None = None
