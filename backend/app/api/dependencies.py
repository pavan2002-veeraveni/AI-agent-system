from __future__ import annotations

from functools import lru_cache

from fastapi import Depends
from sqlalchemy.orm import Session

from app.database.connection import SessionLocal, get_db
from app.tools import ToolRegistry, create_default_tool_registry


@lru_cache(maxsize=1)
def get_tool_registry() -> ToolRegistry:
    return create_default_tool_registry(session_factory=SessionLocal)


def get_session() -> Session:
    return next(get_db())


__all__ = ["get_db", "get_tool_registry", "get_session", "Depends"]
