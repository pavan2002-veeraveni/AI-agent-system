from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ValidationError
from app.database.models.entities import MemoryRecord
from app.database.repositories.repos import MemoryRepository


class LongTermMemory:
    """Durable PostgreSQL-backed long-term key-value memory store."""

    def __init__(self, db: Session) -> None:
        self.repo = MemoryRepository(db)

    def remember(
        self,
        key: str,
        value: str,
        *,
        memory_type: str = "fact",
        scope: str = "global",
        allow_overwrite: bool = True,
    ) -> MemoryRecord:
        clean_key = key.strip()
        if not clean_key:
            raise ValidationError("Memory key cannot be empty.")
        if len(clean_key) > 191:
            raise ValidationError("Memory key must be 191 characters or fewer.")
        clean_value = str(value).strip()
        if not clean_value:
            raise ValidationError("Memory value cannot be empty.")

        record, written = self.repo.upsert(
            key=clean_key,
            value=clean_value,
            memory_type=memory_type.strip() or "fact",
            scope=scope.strip() or "global",
            allow_overwrite=allow_overwrite,
        )
        if not written:
            raise ConflictError(
                f"Memory key '{clean_key}' already exists and overwrite is disabled."
            )
        return record

    def recall(self, key: str) -> MemoryRecord | None:
        return self.repo.get_by_key(key.strip())

    def list_memories(
        self,
        scope: str | None = None,
        memory_type: str | None = None,
    ) -> list[MemoryRecord]:
        return self.repo.list_all(scope=scope, memory_type=memory_type)

    def delete(self, key: str) -> bool:
        return self.repo.delete(key.strip())
