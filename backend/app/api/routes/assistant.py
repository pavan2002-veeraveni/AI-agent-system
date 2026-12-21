from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agents.assistant import MemoryAssistant, StatelessAssistant
from app.api.dependencies import get_db
from app.api.schemas import ChatRequest
from app.core.exceptions import NotFoundError
from app.database.repositories.repos import ConversationRepository
from app.memory.manager import MemoryManager

router = APIRouter(prefix="/assistant", tags=["Assistant (L0/L1)"])


@router.post("/chat")
async def chat(payload: ChatRequest, db: Session = Depends(get_db)) -> dict:
    if payload.mode == "L0":
        result = await StatelessAssistant().ask(payload.prompt)
        return {
            "mode": "L0",
            "conversation_id": None,
            "reply": result.reply,
            "llm_provider": result.llm_provider,
            "memory_used": False,
        }

    memory = MemoryManager(db)
    conv = memory.get_or_create_conversation(
        conversation_id=payload.conversation_id,
        title=payload.title or payload.prompt[:60],
    )
    memory.append_message(conv.id, "user", payload.prompt)
    history = [
        {"role": m.role, "content": m.content}
        for m in memory.conversations.get_messages(conv.id)
    ]
    long_term_context = memory.format_long_term_context()
    result = await MemoryAssistant().chat(history, long_term_context=long_term_context)
    memory.append_message(conv.id, "assistant", result.reply)

    return {
        "mode": "L1",
        "conversation_id": str(conv.id),
        "reply": result.reply,
        "llm_provider": result.llm_provider,
        "memory_used": True,
        "message_count": len(history) + 1,
    }


@router.get("/conversations")
def list_conversations(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[dict]:
    repo = ConversationRepository(db)
    convs = repo.list_all(limit=limit, offset=offset)
    return [
        {
            "id": str(c.id),
            "title": c.title,
            "status": c.status,
            "created_at": c.created_at.isoformat(),
            "updated_at": c.updated_at.isoformat(),
            "message_count": len(c.messages),
        }
        for c in convs
    ]


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    repo = ConversationRepository(db)
    conv = repo.get(conversation_id)
    if not conv:
        raise NotFoundError(f"Conversation '{conversation_id}' not found.")
    return {
        "id": str(conv.id),
        "title": conv.title,
        "status": conv.status,
        "created_at": conv.created_at.isoformat(),
        "updated_at": conv.updated_at.isoformat(),
        "messages": [
            {
                "id": str(m.id),
                "role": m.role,
                "content": m.content,
                "created_at": m.created_at.isoformat(),
            }
            for m in repo.get_messages(conv.id)
        ],
    }


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    deleted = ConversationRepository(db).delete(conversation_id)
    if not deleted:
        raise NotFoundError(f"Conversation '{conversation_id}' not found.")
    return {"deleted": True, "id": str(conversation_id)}
