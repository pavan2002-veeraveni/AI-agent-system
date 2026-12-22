from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import guards
import memory
import tools


def _hang(seconds: float) -> str:
    time.sleep(seconds)
    return "done"


class TestStandaloneModules:
    def test_tools_describe_and_calculator(self):
        desc = tools.describe_tools()
        for name in ("read_file", "word_count", "calculator", "remember", "recall"):
            assert name in desc
        assert tools.calculator("2**10") == "1024"
        with pytest.raises(Exception):
            tools.calculator("__import__('os')")
        assert tools.read_file("../requirements.txt").startswith("denied:")
        assert tools.word_count("one two three") == "3"

    def test_guards_retry_timeout_schema_confirmation_secrets(self):
        # Retry with exponential backoff
        count = 0

        @guards.with_retry(attempts=3, base=0.01)
        def flaky() -> str:
            nonlocal count
            count += 1
            if count < 3:
                raise RuntimeError("transient")
            return "ok"

        assert flaky() == "ok"
        assert count == 3

        # Isolated-process timeout kills hanging function
        out = guards.call_with_timeout(_hang, {"seconds": 10.0}, seconds=0.25)
        assert "timeout after" in out

        # Schema check rejects missing keys
        assert guards.validate_args("calculator", {}, ["expression"]) is not None
        assert guards.validate_args("calculator", {"expression": "1+1"}, ["expression"]) is None

        # Explicit confirmation gate
        assert guards.require_confirmation("write_file", {"path": "x.txt"}, auto_approve=False) is False
        assert guards.require_confirmation("write_file", {"path": "x.txt"}, auto_approve=True) is True

        # Secret hygiene redaction
        assert "sk-proj-abcdefghijklmnop" not in guards.redact_secrets("key=sk-proj-abcdefghijklmnop")

    def test_memory_snapshot_writes_run_prefix_file(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(memory, "TRACES_DIR", tmp_path)
        path = memory.snapshot("abc123", [{"step": 1, "action": "final"}])
        assert path.name == "run_abc123.json"
        assert json.loads(path.read_text(encoding="utf-8"))[0]["action"] == "final"

    def test_memory_remember_and_recall_with_json_fallback(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(memory, "STORE", tmp_path / "memory.json")
        from app.core.config import get_settings

        fake_settings = get_settings().model_copy(update={"database_url": "custom://fallback"})
        monkeypatch.setattr(memory, "get_settings", lambda: fake_settings)
        assert memory.remember("deadline", "30 December 2026") == "stored deadline"
        assert memory.recall("deadline") == "30 December 2026"
        assert memory.recall("missing") == "not found"
