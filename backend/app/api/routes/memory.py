from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.api.schemas import MemoryCreateRequest
from app.core.exceptions import NotFoundError
from app.database.models.entities import MemoryRecord
from app.database.repositories.repos import GuardrailRepository
from app.memory.long_term import LongTermMemory

router = APIRouter(prefix="/memory", tags=["Memory (L1)"])


def _serialize_memory(m: MemoryRecord) -> dict:
    return {
        "id": str(m.id),
        "memory_key": m.memory_key,
        "memory_value": m.memory_value,
        "memory_type": m.memory_type,
        "scope": m.scope,
        "created_at": m.created_at.isoformat() if m.created_at else None,
        "updated_at": m.updated_at.isoformat() if m.updated_at else None,
    }


@router.get("")
def list_memories(
    scope: str | None = None,
    memory_type: str | None = None,
    db: Session = Depends(get_db),
) -> list[dict]:
    records = LongTermMemory(db).list_memories(scope=scope, memory_type=memory_type)
    return [_serialize_memory(r) for r in records]


@router.post("", status_code=201)
def create_or_update_memory(payload: MemoryCreateRequest, db: Session = Depends(get_db)) -> dict:
    record = LongTermMemory(db).remember(
        key=payload.key,
        value=payload.value,
        memory_type=payload.memory_type,
        scope=payload.scope,
        allow_overwrite=payload.allow_overwrite,
    )
    GuardrailRepository(db).record(
        event_type="memory_audit",
        severity="info",
        description=f"Memory key '{record.memory_key}' saved (type={record.memory_type}, scope={record.scope}).",
    )
    return _serialize_memory(record)


@router.get("/{key}")
def get_memory(key: str, db: Session = Depends(get_db)) -> dict:
    record = LongTermMemory(db).recall(key)
    if not record:
        raise NotFoundError(f"Memory key '{key}' not found.")
    return _serialize_memory(record)


@router.delete("/{key}")
def delete_memory(key: str, db: Session = Depends(get_db)) -> dict:
    deleted = LongTermMemory(db).delete(key)
    if not deleted:
        raise NotFoundError(f"Memory key '{key}' not found.")
    GuardrailRepository(db).record(
        event_type="memory_audit",
        severity="info",
        description=f"Memory key '{key}' deleted via API.",
    )
    return {"deleted": True, "memory_key": key}
