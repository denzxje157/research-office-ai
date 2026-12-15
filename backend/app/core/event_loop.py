"""Windows-safe asyncio SelectorEventLoop helpers for psycopg3 async compatibility.

Note for running FastAPI on Windows with PostgreSQL (psycopg3 async):
    uvicorn app.main:app --host 0.0.0.0 --port 8000 --loop asyncio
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


def run_async_main[T](coro: Coroutine[Any, Any, T]) -> T:
    """Run an async entrypoint with SelectorEventLoop on Windows and default loop elsewhere."""
    if sys.platform == "win32":
        return asyncio.run(
            coro,
            loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()),
        )
    return asyncio.run(coro)
