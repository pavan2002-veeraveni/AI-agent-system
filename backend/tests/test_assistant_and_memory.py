from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from app.agents.assistant import StatelessAssistant
from app.database.connection import reconfigure_database, SessionLocal
from app.memory.long_term import LongTermMemory


class TestStatelessAssistant:
    async def test_l0_cannot_read_notes_txt(self, temp_db):
        assistant = StatelessAssistant()
        result = await assistant.ask("How many words are in the file notes.txt?")
        assert result.agent_level == "L0"
        lower = result.reply.lower()
        assert "cannot" in lower or "no tool" in lower


class TestPersistentMemory:
    def test_memory_persists_across_independent_processes(self, tmp_path: Path):
        db_file = tmp_path / "cross_process.db"
        db_url = f"sqlite:///{db_file.as_posix()}"
        backend_dir = Path(__file__).resolve().parents[1]

        # Process A: Save project deadline
        script_a = (
            "from app.database import connection;"
            "from app.memory.long_term import LongTermMemory;"
            f"connection.reconfigure_database({db_url!r});"
            "connection.init_db();"
            "db = connection.SessionLocal();"
            "LongTermMemory(db).remember('project_deadline', '30 December 2026');"
            "db.close();"
        )
        proc_a = subprocess.run(
            [sys.executable, "-c", script_a],
            cwd=str(backend_dir),
            capture_output=True,
            text=True,
            check=True,
        )
        assert proc_a.returncode == 0

        # Process B: Fresh Python process recalls the exact stored deadline
        script_b = (
            "from app.database import connection;"
            "from app.memory.long_term import LongTermMemory;"
            f"connection.reconfigure_database({db_url!r});"
            "db = connection.SessionLocal();"
            "rec = LongTermMemory(db).recall('project_deadline');"
            "print(rec.memory_value if rec else 'MISSING');"
            "db.close();"
        )
        proc_b = subprocess.run(
            [sys.executable, "-c", script_b],
            cwd=str(backend_dir),
            capture_output=True,
            text=True,
            check=True,
        )
        assert proc_b.stdout.strip() == "30 December 2026"

    def test_overwrite_protection(self, db_session):
        mem = LongTermMemory(db_session)
        mem.remember("unique_fact", "initial", allow_overwrite=False)
        from app.core.exceptions import ConflictError
        import pytest

        with pytest.raises(ConflictError):
            mem.remember("unique_fact", "changed", allow_overwrite=False)
        assert mem.recall("unique_fact").memory_value == "initial"
