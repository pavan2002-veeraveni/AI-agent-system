from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models.entities import AgentRun, AgentStep, GuardrailEvent, MemoryRecord


def get_dashboard_summary(db: Session) -> dict[str, Any]:
    total_runs = int(db.scalar(select(func.count(AgentRun.id))) or 0)
    successful_runs = int(
        db.scalar(select(func.count(AgentRun.id)).where(AgentRun.status == "completed")) or 0
    )
    failed_runs = int(
        db.scalar(
            select(func.count(AgentRun.id)).where(
                AgentRun.status.in_(["failed", "step_limit_reached", "cancelled"])
            )
        )
        or 0
    )
    active_runs = int(
        db.scalar(
            select(func.count(AgentRun.id)).where(
                AgentRun.status.in_(["running", "awaiting_approval"])
            )
        )
        or 0
    )
    total_tool_executions = int(
        db.scalar(select(func.count(AgentStep.id)).where(AgentStep.tool_name.is_not(None))) or 0
    )
    memory_records = int(db.scalar(select(func.count(MemoryRecord.id))) or 0)
    guardrail_events = int(db.scalar(select(func.count(GuardrailEvent.id))) or 0)

    # Average execution duration across completed runs
    completed_runs = list(
        db.scalars(
            select(AgentRun).where(AgentRun.completed_at.is_not(None))
        ).all()
    )
    durations: list[float] = []
    for r in completed_runs:
        if r.started_at and r.completed_at:
            start = r.started_at if r.started_at.tzinfo else r.started_at.replace(tzinfo=timezone.utc)
            end = r.completed_at if r.completed_at.tzinfo else r.completed_at.replace(tzinfo=timezone.utc)
            durations.append(max(0.0, (end - start).total_seconds()))
    avg_duration = round(sum(durations) / len(durations), 3) if durations else 0.0

    return {
        "total_runs": total_runs,
        "successful_runs": successful_runs,
        "failed_runs": failed_runs,
        "active_runs": active_runs,
        "total_tool_executions": total_tool_executions,
        "avg_execution_time_seconds": avg_duration,
        "memory_records": memory_records,
        "guardrail_events": guardrail_events,
    }


def get_dashboard_analytics(db: Session) -> dict[str, Any]:
    runs = list(db.scalars(select(AgentRun).order_by(AgentRun.started_at.asc())).all())
    steps = list(db.scalars(select(AgentStep).where(AgentStep.tool_name.is_not(None))).all())

    # Execution trends grouped by date
    trend_map: dict[str, dict[str, Any]] = {}
    level_counter: Counter[str] = Counter()
    status_counter: Counter[str] = Counter()
    duration_series: list[dict[str, Any]] = []

    for r in runs:
        level_counter[r.agent_level] += 1
        status_counter[r.status] += 1
        day = r.started_at.strftime("%Y-%m-%d") if r.started_at else datetime.now(timezone.utc).strftime("%Y-%m-%d")
        bucket = trend_map.setdefault(day, {"date": day, "total": 0, "completed": 0, "failed": 0})
        bucket["total"] += 1
        if r.status == "completed":
            bucket["completed"] += 1
        elif r.status in ("failed", "step_limit_reached", "cancelled"):
            bucket["failed"] += 1

        if r.started_at and r.completed_at:
            start = r.started_at if r.started_at.tzinfo else r.started_at.replace(tzinfo=timezone.utc)
            end = r.completed_at if r.completed_at.tzinfo else r.completed_at.replace(tzinfo=timezone.utc)
            duration_series.append(
                {
                    "run_id": str(r.id)[:8],
                    "level": r.agent_level,
                    "duration_seconds": round(max(0.0, (end - start).total_seconds()), 3),
                    "steps": r.total_steps,
                }
            )

    tool_counter: Counter[str] = Counter(s.tool_name for s in steps if s.tool_name)

    return {
        "execution_trends": list(trend_map.values()),
        "status_distribution": [
            {"name": name, "value": count} for name, count in status_counter.items()
        ],
        "tool_usage": [
            {"name": name, "count": count} for name, count in tool_counter.most_common()
        ],
        "level_distribution": [
            {"level": level, "count": count} for level, count in sorted(level_counter.items())
        ],
        "duration_series": duration_series[-20:],
    }
