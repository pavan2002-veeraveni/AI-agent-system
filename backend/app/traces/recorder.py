from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.security import sanitize_arguments
from app.database.models.entities import AgentRun, ExecutionTrace
from app.database.repositories.repos import AgentRunRepository, TraceRepository
from app.traces.exporter import export_trace_to_file


class TraceRecorder:
    """Builds structured JSON execution traces, persists them to PostgreSQL, and exports to disk."""

    def __init__(self, db: Session) -> None:
        self.runs = AgentRunRepository(db)
        self.traces = TraceRepository(db)

    def build_and_save(self, run: AgentRun, extra: dict[str, Any] | None = None) -> ExecutionTrace:
        steps = self.runs.get_steps(run.id)
        trace_steps = [
            {
                "step": s.step_number,
                "role": s.role,
                "action": s.action,
                "tool_name": s.tool_name,
                "arguments": sanitize_arguments(s.tool_arguments),
                "observation": s.observation,
                "status": s.status,
                "duration_seconds": round(s.execution_duration, 4),
                "timestamp": s.created_at.isoformat() if s.created_at else None,
            }
            for s in steps
        ]
        trace_data: dict[str, Any] = {
            "run_id": str(run.id),
            "goal": run.goal,
            "agent_level": run.agent_level,
            "status": run.status,
            "llm_provider": run.llm_provider,
            "total_steps": run.total_steps,
            "final_answer": run.final_answer,
            "error_message": run.error_message,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            "steps": trace_steps,
        }
        if extra:
            trace_data.update(extra)

        file_path = export_trace_to_file(str(run.id), trace_data)
        return self.traces.upsert(run.id, trace_data, trace_file_path=file_path)

    def get_trace(self, run_id: uuid.UUID) -> ExecutionTrace | None:
        return self.traces.get_by_run_id(run_id)
