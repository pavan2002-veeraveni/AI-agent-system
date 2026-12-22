"""Idempotently migrate all 10 tables from local SQLite (backend/agentic_ai.db) to PostgreSQL."""
from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings
from app.database.base import Base
from app.database.models import (
    AgentRun,
    AgentStep,
    ApprovalRequest,
    Conversation,
    ExecutionTrace,
    GeneratedArtifact,
    GuardrailEvent,
    MemoryRecord,
    Message,
    ToolRecord,
)

# Foreign-key safe insertion order
MODELS_IN_ORDER = [
    Conversation,
    Message,
    ToolRecord,
    MemoryRecord,
    AgentRun,
    AgentStep,
    ExecutionTrace,
    GuardrailEvent,
    ApprovalRequest,
    GeneratedArtifact,
]


def main() -> int:
    settings = get_settings()
    target_url = settings.database_url
    if not target_url.startswith("postgresql"):
        print(
            "ERROR: DATABASE_URL in backend/.env is not PostgreSQL.\n"
            "Set DATABASE_URL=postgresql+psycopg2://postgres:<PASSWORD>@127.0.0.1:5432/agentic_ai first."
        )
        return 1

    sqlite_path = BACKEND_ROOT / "agentic_ai.db"
    if not sqlite_path.exists():
        print(f"No SQLite file found at {sqlite_path}; creating empty PostgreSQL schema only.")
        pg_engine = create_engine(target_url, future=True)
        Base.metadata.create_all(bind=pg_engine)
        pg_engine.dispose()
        return 0

    src_engine = create_engine(f"sqlite:///{sqlite_path.as_posix()}", future=True)
    dst_engine = create_engine(target_url, future=True)

    # Ensure all 10 native PostgreSQL tables (UUID + JSONB) exist
    Base.metadata.create_all(bind=dst_engine)

    SrcSession = sessionmaker(bind=src_engine)
    DstSession = sessionmaker(bind=dst_engine)

    try:
        with SrcSession() as src, DstSession() as dst:
            print("=== Migrating SQLite -> PostgreSQL ===")
            for model in MODELS_IN_ORDER:
                rows = list(src.scalars(select(model)).all())
                inserted = 0
                for row in rows:
                    data = {col.name: getattr(row, col.name) for col in model.__table__.columns}
                    # Idempotent check by primary key (and unique key for tools/memories)
                    if dst.get(model, data["id"]) is not None:
                        continue
                    if model is ToolRecord and dst.scalar(select(ToolRecord).where(ToolRecord.name == data["name"])):
                        continue
                    if model is MemoryRecord and dst.scalar(select(MemoryRecord).where(MemoryRecord.memory_key == data["memory_key"])):
                        continue
                    dst.add(model(**data))
                    inserted += 1
                dst.commit()
                total_dst = len(list(dst.scalars(select(model)).all()))
                print(f"  {model.__tablename__:22s} | source={len(rows):3d} | inserted={inserted:3d} | pg_total={total_dst:3d}")
        print("=== Migration Complete ===")
        return 0
    finally:
        src_engine.dispose()
        dst_engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
