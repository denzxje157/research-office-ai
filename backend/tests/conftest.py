"""Shared pytest fixtures isolating unit/integration tests from local developer .env overrides."""

from __future__ import annotations

import pytest

_ISOLATED_ENV_VARS = (
    "ORCHESTRATOR_MODEL",
    "FAST_MODEL",
    "STRONG_MODEL",
    "VISION_MODEL",
    "MAX_RETRIES",
    "MAX_COST_USD_PER_RUN",
    "LLM_MAX_RATE_LIMIT_RETRIES",
    "LLM_RETRY_BASE_DELAY_SECONDS",
    "LLM_REQUEST_TIMEOUT_SECONDS",
    "OLLAMA_DISABLE_THINKING",
    "OLLAMA_MAX_CONCURRENCY",
    "EXPERIMENT_MODE",
)


@pytest.fixture(autouse=True)
def _isolate_settings_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent local developer .env (e.g. ollama_chat/qwen3:4b) from leaking into pytest."""
    for key in _ISOLATED_ENV_VARS:
        monkeypatch.delenv(key, raising=False)
