from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.security import sanitize_arguments


def export_trace_to_file(run_id: str, trace_data: dict[str, Any]) -> str:
    """Persist a sanitized JSON trace snapshot to backend/traces/{run_id}.json."""
    settings = get_settings()
    settings.resolved_traces_dir.mkdir(parents=True, exist_ok=True)
    trace_path: Path = settings.resolved_traces_dir / f"{run_id}.json"
    safe_trace = dict(trace_data)
    if isinstance(safe_trace.get("steps"), list):
        cleaned_steps = []
        for step in safe_trace["steps"]:
            s = dict(step)
            if isinstance(s.get("arguments"), dict):
                s["arguments"] = sanitize_arguments(s["arguments"])
            cleaned_steps.append(s)
        safe_trace["steps"] = cleaned_steps
    trace_path.write_text(json.dumps(safe_trace, indent=2, default=str), encoding="utf-8")
    return trace_path.as_posix()
