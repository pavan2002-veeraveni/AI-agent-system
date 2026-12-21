from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable, TypeVar

from app.core.exceptions import ToolTimeoutError

logger = logging.getLogger(__name__)
T = TypeVar("T")


async def run_with_timeout(
    coro_factory: Callable[[], Awaitable[T]],
    timeout_seconds: float,
    tool_name: str,
) -> T:
    """
    Execute an async tool invocation with a strict timeout.
    Raises ToolTimeoutError if execution exceeds timeout_seconds.
    """
    try:
        return await asyncio.wait_for(coro_factory(), timeout=timeout_seconds)
    except asyncio.TimeoutError as exc:
        logger.warning("Tool '%s' timed out after %.2fs", tool_name, timeout_seconds)
        raise ToolTimeoutError(
            f"Tool '{tool_name}' exceeded timeout limit of {timeout_seconds}s.",
            details={"tool_name": tool_name, "timeout_seconds": timeout_seconds},
        ) from exc
