"""Windows-safe asyncio SelectorEventLoop helpers for psycopg3 async compatibility.

Note for running FastAPI on Windows with PostgreSQL (psycopg3 async):
    uv run python -m app.main
or:
    uv run uvicorn app.main:app --port 8000 \\
        --loop app.core.event_loop:selector_loop_factory
"""

from __future__ import annotations

import asyncio
import selectors
import sys
from collections.abc import Coroutine
from typing import Any


def configure_windows_event_loop() -> None:
    """Configure WindowsSelectorEventLoopPolicy on win32 so psycopg3 async never hits Proactor."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def selector_loop_factory(use_subprocess: bool = False) -> asyncio.AbstractEventLoop:
    """Uvicorn `--loop` factory forcing SelectorEventLoop on Windows for psycopg3 async."""
    _ = use_subprocess
    if sys.platform == "win32":
        return asyncio.SelectorEventLoop(selectors.SelectSelector())
    return asyncio.new_event_loop()


def run_async_main[T](coro: Coroutine[Any, Any, T]) -> T:
    """Run an async entrypoint with SelectorEventLoop on Windows and default loop elsewhere."""
    if sys.platform == "win32":
        return asyncio.run(
            coro,
            loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()),
        )
    return asyncio.run(coro)
