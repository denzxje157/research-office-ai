"""FastAPI application entrypoint (Phase 1 minimal healthcheck scaffold)."""

from fastapi import FastAPI

from app.core.config import get_settings

app = FastAPI(
    title="ResearchOffice AI API",
    version="0.1.0",
    description="Multi-Agent Academic Research & Event Office Backend",
)


@app.get("/health")
async def healthcheck() -> dict[str, object]:
    """Return service liveness and non-sensitive active routing configuration."""
    settings = get_settings()
    return {
        "status": "ok",
        "experiment_mode": settings.experiment_mode.value,
        "models": {
            "orchestrator": settings.orchestrator_model,
            "fast": settings.fast_model,
            "strong": settings.strong_model,
            "vision": settings.vision_model,
        },
        "max_retries": settings.max_retries,
        "max_cost_usd_per_run": settings.max_cost_usd_per_run,
    }
