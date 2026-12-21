"""Captures verified, reproducible assessment evidence logs for all guardrails, tools, and memory."""
from __future__ import annotations

import asyncio
import pathlib
import re
import subprocess
import sys
import tempfile

BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.exceptions import (
    ApprovalRequiredError,
    SecurityViolationError,
    ToolTimeoutError,
    ValidationError,
)
from app.core.logging import configure_logging
from app.database import connection
from app.guards.retry import retry_async
from app.guards.timeout import run_with_timeout
from app.tools import create_default_tool_registry


async def main() -> None:
    configure_logging()
    reg = create_default_tool_registry()

    print("=== DESCRIBE_TOOLS ===")
    print(reg.describe_tools())

    print("\n=== GUARDRAIL: TOOL TIMEOUT ===")
    async def hang() -> str:
        await asyncio.sleep(2.0)
        return "done"

    try:
        await run_with_timeout(hang, 0.05, "slow_tool")
    except ToolTimeoutError as exc:
        print(f"[TIMEOUT] {exc.message}")

    print("\n=== GUARDRAIL: MODEL RETRY (EXPONENTIAL BACKOFF) ===")
    attempts = 0

    async def flaky() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise ConnectionError("simulated transient network error")
        return "ok"

    res = await retry_async(
        flaky,
        max_attempts=3,
        base_delay=0.05,
        retryable_exceptions=(ConnectionError,),
        on_retry=lambda a, d, e: print(
            f"[RETRY {a}/3] {type(e).__name__}: {e} (waiting {d:.2f}s)"
        ),
    )
    print(f"[RETRY RESOLVED] result={res} attempts={attempts}")

    print("\n=== GUARDRAIL: SCHEMA & AST VALIDATION ===")
    try:
        await reg.execute("calculator", {})
    except ValidationError as exc:
        print(f"[SCHEMA REJECT] {exc.message}")
    try:
        await reg.execute("calculator", {"expression": "__import__('os')"})
    except SecurityViolationError as exc:
        print(f"[AST SECURITY REJECT] {exc.message}")
    try:
        await reg.execute("read_file", {"path": "../requirements.txt"})
    except SecurityViolationError as exc:
        print(f"[PATH TRAVERSAL REJECT] {exc.message}")

    print("\n=== GUARDRAIL: APPROVAL CONFIRMATION ===")
    with tempfile.TemporaryDirectory() as td:
        db_url = f"sqlite:///{(pathlib.Path(td) / 'approval_demo.db').as_posix()}"
        connection.reconfigure_database(db_url)
        connection.init_db()
        db = connection.SessionLocal()
        try:
            await reg.execute(
                "write_file",
                {"path": "routing.csv", "content": "ticket_id,category\nT001,billing\n"},
                db=db,
            )
        except ApprovalRequiredError as exc:
            print(f"[APPROVAL REQUIRED] {exc.message} (approval_id={exc.details.get('approval_id')})")
        finally:
            db.close()
            connection.engine.dispose()

    print("\n=== GUARDRAIL: SECRET HYGIENE SCAN ===")
    pat = re.compile(r"sk-proj-[A-Za-z0-9_\-]{10,}|sk-or-v1-[A-Za-z0-9_\-]{10,}")
    hits: list[str] = []
    exts = {".py", ".ts", ".tsx", ".js", ".jsx", ".md", ".json", ".csv", ".yml", ".yaml", ".txt"}
    for root in [
        "backend/app",
        "backend/scripts",
        "backend/tests",
        "backend/traces",
        "backend/artifacts",
        "frontend/src",
        "docs",
        "README.md",
        "docker-compose.yml",
    ]:
        target = REPO_ROOT / root
        files = [target] if target.is_file() else [p for p in target.rglob("*") if p.is_file() and p.suffix in exts]
        for p in files:
            if pat.search(p.read_text(encoding="utf-8", errors="ignore")):
                hits.append(str(p.relative_to(REPO_ROOT)))
    print(f"[SECRET SCAN] files_with_keys={len(hits)} hits={hits}")

    print("\n=== TRANSCRIPT A & B (CROSS-PROCESS PERSISTENT MEMORY) ===")
    with tempfile.TemporaryDirectory() as td:
        db_url = f"sqlite:///{(pathlib.Path(td) / 'mem.db').as_posix()}"
        sa = (
            "from app.database import connection;"
            "from app.memory.long_term import LongTermMemory;"
            f"connection.reconfigure_database({db_url!r});"
            "connection.init_db();"
            "db = connection.SessionLocal();"
            "r = LongTermMemory(db).remember('project_deadline', '30 December 2026');"
            "print('Transcript A (Process 1) stored:', r.memory_key, '=', r.memory_value);"
            "db.close()"
        )
        sb = (
            "from app.database import connection;"
            "from app.memory.long_term import LongTermMemory;"
            f"connection.reconfigure_database({db_url!r});"
            "db = connection.SessionLocal();"
            "r = LongTermMemory(db).recall('project_deadline');"
            "print('Transcript B (Process 2) recalled:', r.memory_key, '=', r.memory_value if r else 'MISSING');"
            "db.close()"
        )
        print(subprocess.check_output([sys.executable, "-c", sa], cwd=str(BACKEND_ROOT), text=True).strip())
        print(subprocess.check_output([sys.executable, "-c", sb], cwd=str(BACKEND_ROOT), text=True).strip())


if __name__ == "__main__":
    asyncio.run(main())
