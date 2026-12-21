from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable, TypeVar

logger = logging.getLogger(__name__)
T = TypeVar("T")


async def retry_async(
    operation: Callable[[], Awaitable[T]],
    *,
    max_attempts: int = 3,
    base_delay: float = 0.8,
    retryable_exceptions: tuple[type[BaseException], ...] = (Exception,),
    on_retry: Callable[[int, float, Exception], None] | None = None,
) -> T:
    """
    Execute an async operation with bounded exponential backoff retries.
    Example with max_attempts=3, base_delay=0.8:
      Attempt 1 -> immediate
      Attempt 2 -> wait 0.8s
      Attempt 3 -> wait 1.6s
    """
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return await operation()
        except retryable_exceptions as exc:
            if isinstance(exc, BaseException) and not isinstance(exc, Exception):
                raise
            last_exc = exc
            if attempt >= max_attempts:
                break
            delay = round(base_delay * (2 ** (attempt - 1)), 4)
            logger.warning(
                "Transient failure on attempt %d/%d (%s). Retrying in %.2fs.",
                attempt,
                max_attempts,
                type(exc).__name__,
                delay,
            )
            if on_retry is not None:
                on_retry(attempt, delay, exc)
            await asyncio.sleep(delay)
    assert last_exc is not None
    raise last_exc
