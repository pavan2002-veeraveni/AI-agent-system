"""
Task 4 — Memory and State.

Standalone module matching the Topic 1 assessment specification:
  - remember(key, value) -> persists durable fact in PostgreSQL (primary) or memory.json fallback
  - recall(key) -> retrieves persisted fact across independent processes
  - snapshot(run_id, history) -> saves replayable traces/run_<id>.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings
from app.database import connection
from app.memory.long_term import LongTermMemory

STORE = BACKEND_ROOT / "memory.json"
TRACES_DIR = BACKEND_ROOT / "traces"


def _load_json() -> dict[str, str]:
    return json.loads(STORE.read_text(encoding="utf-8")) if STORE.exists() else {}


def _save_json(data: dict[str, str]) -> None:
    STORE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def remember(key: str, value: str) -> str:
    """Persist a durable fact into PostgreSQL (falling back to memory.json if DB unavailable)."""
    settings = get_settings()
    if settings.database_url.startswith(("postgresql", "sqlite")):
        try:
            connection.init_db()
            db = connection.SessionLocal()
            try:
                LongTermMemory(db).remember(key=key, value=value, allow_overwrite=True)
                return f"stored {key}"
            finally:
                db.close()
        except Exception:
            pass
    data = _load_json()
    data[key] = value
    _save_json(data)
    return f"stored {key}"


def recall(key: str) -> str:
    """Retrieve a durable fact by key from PostgreSQL (falling back to memory.json if DB unavailable)."""
    settings = get_settings()
    if settings.database_url.startswith(("postgresql", "sqlite")):
        try:
            connection.init_db()
            db = connection.SessionLocal()
            try:
                rec = LongTermMemory(db).recall(key=key)
                return rec.memory_value if rec is not None else "not found"
            finally:
                db.close()
        except Exception:
            pass
    return _load_json().get(key, "not found")


def snapshot(run_id: str, history: list[dict[str, Any]] | dict[str, Any]) -> Path:
    """Write a structured, replayable trace snapshot to backend/traces/run_<run_id>.json."""
    TRACES_DIR.mkdir(parents=True, exist_ok=True)
    path = TRACES_DIR / f"run_{run_id}.json"
    path.write_text(json.dumps(history, indent=2, default=str), encoding="utf-8")
    return path


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "recall":
        print(recall(sys.argv[2]))
    elif len(sys.argv) >= 4 and sys.argv[1] == "remember":
        print(remember(sys.argv[2], " ".join(sys.argv[3:])))
    else:
        print("Usage: python backend/memory.py remember <key> <value> | recall <key>")
