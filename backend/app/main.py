"""FastAPI application entrypoint with CORS, lifecycle-managed RunManager, and REST/SSE routes."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.runs import router as runs_router
from app.core.config import Settings, get_settings
from app.core.event_loop import configure_windows_event_loop
from app.services.run_manager import RunManager

# Ensure Windows uses SelectorEventLoop for psycopg3 async compatibility.
# On Windows, launch uvicorn with: uvicorn app.main:app --reload --loop asyncio
configure_windows_event_loop()


def create_app(
    *,
    settings: Settings | None = None,
    run_manager: RunManager | None = None,
    use_postgres_checkpointer: bool = True,
) -> FastAPI:
    """Build and configure the ResearchOffice AI FastAPI application."""
    cfg = settings or get_settings()
    external_manager = run_manager is not None
    manager = run_manager or RunManager(
        settings=cfg,
        use_postgres_checkpointer=use_postgres_checkpointer,
        allow_db_fallback=True,
    )

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.run_manager = manager
        if not external_manager:
            await manager.startup()
        try:
            yield
        finally:
            if not external_manager:
                await manager.shutdown()

    application = FastAPI(
        title="ResearchOffice AI API",
        version="0.3.0",
        description="Multi-Agent Academic Research & Event Office Backend",
        lifespan=lifespan,
    )
    application.state.run_manager = manager

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(runs_router)

    @application.get("/health")
    async def healthcheck() -> dict[str, object]:
        """Return service liveness and non-sensitive active routing configuration."""
        return {
            "status": "ok",
            "experiment_mode": cfg.experiment_mode.value,
            "models": {
                "orchestrator": cfg.orchestrator_model,
                "fast": cfg.fast_model,
                "strong": cfg.strong_model,
                "vision": cfg.vision_model,
            },
            "max_retries": cfg.max_retries,
            "max_cost_usd_per_run": cfg.max_cost_usd_per_run,
            "postgres_checkpointer": manager.using_postgres_checkpointer,
        }

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        loop="app.core.event_loop:selector_loop_factory",
    )
