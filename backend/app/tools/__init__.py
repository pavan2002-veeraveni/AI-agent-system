from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.connection import SessionLocal
from app.tools.artifact_tools import build_write_file_tool
from app.tools.calculator import build_calculator_tool
from app.tools.file_tools import build_read_file_tool, build_word_count_tool
from app.tools.memory_tools import build_memory_tools
from app.tools.registry import ToolDefinition, ToolRegistry


def create_default_tool_registry(
    session_factory: Callable[[], Session] | None = None,
    default_timeout_seconds: float | None = None,
) -> ToolRegistry:
    settings = get_settings()
    factory = session_factory or SessionLocal
    registry = ToolRegistry(
        default_timeout_seconds=default_timeout_seconds or settings.tool_timeout_seconds
    )
    registry.register(build_read_file_tool())
    registry.register(build_word_count_tool())
    registry.register(build_calculator_tool())
    for tool in build_memory_tools(factory):
        registry.register(tool)
    registry.register(build_write_file_tool())
    return registry


__all__ = ["ToolDefinition", "ToolRegistry", "create_default_tool_registry"]
