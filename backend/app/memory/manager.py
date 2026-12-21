from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.database.models.entities import Conversation, MemoryRecord, Message
from app.database.repositories.repos import ConversationRepository
from app.memory.long_term import LongTermMemory
from app.memory.short_term import ShortTermMemory


class MemoryManager:
    """Unified facade combining short-term conversation/run state and PostgreSQL long-term memory."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.conversations = ConversationRepository(db)
        self.long_term = LongTermMemory(db)

    def create_short_term(
        self,
        goal: str,
        run_id: str | None = None,
        conversation_id: uuid.UUID | None = None,
    ) -> ShortTermMemory:
        history: list[dict[str, str]] = []
        if conversation_id:
            msgs = self.conversations.get_messages(conversation_id)
            history = [{"role": m.role, "content": m.content} for m in msgs]
        return ShortTermMemory(goal=goal, run_id=run_id, conversation_history=history)

    def get_or_create_conversation(
        self,
        conversation_id: uuid.UUID | None = None,
        title: str = "New Conversation",
    ) -> Conversation:
        if conversation_id:
            conv = self.conversations.get(conversation_id)
            if conv:
                return conv
        return self.conversations.create(title=title)

    def append_message(self, conversation_id: uuid.UUID, role: str, content: str) -> Message:
        return self.conversations.add_message(conversation_id, role, content)

    def remember(
        self,
        key: str,
        value: str,
        *,
        memory_type: str = "fact",
        scope: str = "global",
        allow_overwrite: bool = True,
    ) -> MemoryRecord:
        return self.long_term.remember(
            key,
            value,
            memory_type=memory_type,
            scope=scope,
            allow_overwrite=allow_overwrite,
        )

    def recall(self, key: str) -> MemoryRecord | None:
        return self.long_term.recall(key)

    def format_long_term_context(self, scope: str | None = None) -> str:
        items = self.long_term.list_memories(scope=scope)
        if not items:
            return ""
        lines = ["Persisted long-term memory facts:"]
        for m in items:
            lines.append(f"- {m.memory_key}: {m.memory_value} (type={m.memory_type})")
        return "\n".join(lines)
