from __future__ import annotations

import asyncio
import logging
import multiprocessing
from typing import Any, Awaitable, Callable, TypeVar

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
    Note: for synchronous untrusted/CPU-bound callables that must be forcibly terminated,
    use run_callable_in_isolated_process().
    """
    try:
        return await asyncio.wait_for(coro_factory(), timeout=timeout_seconds)
    except asyncio.TimeoutError as exc:
        logger.warning("Tool '%s' timed out after %.2fs", tool_name, timeout_seconds)
        raise ToolTimeoutError(
            f"Tool '{tool_name}' exceeded timeout limit of {timeout_seconds}s.",
            details={"tool_name": tool_name, "timeout_seconds": timeout_seconds},
        ) from exc


def _process_worker(conn: Any, fn: Callable[..., Any], kwargs: dict[str, Any]) -> None:
    try:
        result = fn(**kwargs)
        conn.send(("ok", result))
    except Exception as exc:
        conn.send(("err", f"{type(exc).__name__}: {exc}"))
    finally:
        conn.close()


def run_callable_in_isolated_process(
    fn: Callable[..., Any],
    kwargs: dict[str, Any],
    timeout_seconds: float,
    tool_name: str,
) -> Any:
    """
    Execute a top-level picklable synchronous callable in a separate OS process and
    forcibly terminate it if it exceeds timeout_seconds.
    """
    ctx = multiprocessing.get_context("spawn")
    parent_conn, child_conn = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=_process_worker, args=(child_conn, fn, kwargs))
    proc.start()
    child_conn.close()
    try:
        proc.join(timeout=timeout_seconds)
        if proc.is_alive():
            proc.terminate()
            proc.join(timeout=2)
            if proc.is_alive():
                proc.kill()
                proc.join(timeout=1)
            logger.warning(
                "Isolated tool process '%s' forcefully terminated after %.2fs",
                tool_name,
                timeout_seconds,
            )
            raise ToolTimeoutError(
                f"Tool '{tool_name}' exceeded timeout limit of {timeout_seconds}s and was terminated.",
                details={"tool_name": tool_name, "timeout_seconds": timeout_seconds},
            )
        if parent_conn.poll():
            status, payload = parent_conn.recv()
            if status == "ok":
                return payload
            raise RuntimeError(payload)
        raise RuntimeError(f"Tool '{tool_name}' exited unexpectedly with code {proc.exitcode}.")
    finally:
        parent_conn.close()
