"""Unit tests for LiteLLMClient and concurrency-safe RunBudgetTracker (mock provider only)."""

import asyncio
from types import SimpleNamespace
from typing import Any

import pytest

from app.core.config import Settings
from app.core.llm_client import BudgetExceededError, LiteLLMClient
from app.schemas.common import ModelRole


def _mock_response(
    *,
    content: str = "OK",
    model: str = "deepseek/deepseek-chat-2026",
    prompt_tokens: int = 100,
    completion_tokens: int = 50,
) -> SimpleNamespace:
    return SimpleNamespace(
        model=model,
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
        ),
    )


def test_settings_env_model_routing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ORCHESTRATOR_MODEL", "gemini/gemini-2.0-flash")
    monkeypatch.setenv("FAST_MODEL", "deepseek/deepseek-chat")
    monkeypatch.setenv("STRONG_MODEL", "anthropic/claude-3-5-sonnet-20241022")
    monkeypatch.setenv("VISION_MODEL", "openai/gpt-4o-mini")
    monkeypatch.setenv("LOCAL_OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("MAX_COST_USD_PER_RUN", "0.5")

    settings = Settings(_env_file=None)
    assert settings.get_model_for_role(ModelRole.ORCHESTRATOR) == "gemini/gemini-2.0-flash"
    assert settings.get_model_for_role(ModelRole.FAST) == "deepseek/deepseek-chat"
    assert settings.get_model_for_role(ModelRole.STRONG) == "anthropic/claude-3-5-sonnet-20241022"
    assert settings.get_model_for_role(ModelRole.VISION) == "openai/gpt-4o-mini"
    assert settings.local_ollama_base_url == "http://127.0.0.1:11434"
    assert settings.max_cost_usd_per_run == 0.5


async def test_litellm_client_role_routing_and_cost_tracking() -> None:
    captured_calls: list[dict[str, Any]] = []

    async def fake_acompletion(**kwargs: Any) -> SimpleNamespace:
        captured_calls.append(kwargs)
        return _mock_response(
            content="Budget drafted",
            model=f"{kwargs['model']}-resolved",
            prompt_tokens=200,
            completion_tokens=80,
        )

    settings = Settings(
        _env_file=None,
        orchestrator_model="deepseek/deepseek-chat",
        fast_model="openai/gpt-4o-mini",
        strong_model="anthropic/claude-3-5-sonnet-20241022",
        vision_model="openai/gpt-4o",
        llm_temperature=0.1,
        llm_seed=99,
        max_cost_usd_per_run=0.25,
    )
    client = LiteLLMClient(
        settings=settings,
        acompletion_fn=fake_acompletion,
        cost_calculator_fn=lambda _resp: 0.015,
    )
    tracker = client.create_budget_tracker("run-001")

    result = await client.acomplete(
        role=ModelRole.STRONG,
        messages=[{"role": "user", "content": "Soạn kế hoạch hội thảo"}],
        budget_tracker=tracker,
    )

    assert result.content == "Budget drafted"
    assert result.requested_model == "anthropic/claude-3-5-sonnet-20241022"
    assert result.resolved_model == "anthropic/claude-3-5-sonnet-20241022-resolved"
    assert result.input_tokens == 200
    assert result.output_tokens == 80
    assert result.total_tokens == 280
    assert result.cost_usd == pytest.approx(0.015)
    assert result.latency_ms >= 0.0
    assert result.is_local_model is False

    assert captured_calls[0]["temperature"] == 0.1
    assert captured_calls[0]["seed"] == 99
    assert "api_base" not in captured_calls[0]

    snapshot = await tracker.snapshot()
    assert snapshot.spent_cost_usd == pytest.approx(0.015)
    assert snapshot.total_input_tokens == 200
    assert snapshot.total_output_tokens == 80
    assert snapshot.call_count == 1


async def test_budget_exceeded_enforced_per_run() -> None:
    async def fake_acompletion(**kwargs: Any) -> SimpleNamespace:
        return _mock_response(model=kwargs["model"], prompt_tokens=500, completion_tokens=500)

    settings = Settings(_env_file=None, max_cost_usd_per_run=0.05)
    client = LiteLLMClient(
        settings=settings,
        acompletion_fn=fake_acompletion,
        cost_calculator_fn=lambda _resp: 0.03,
    )
    tracker_run_a = client.create_budget_tracker("run-A")
    tracker_run_b = client.create_budget_tracker("run-B")

    # First call in run-A: 0.03 <= 0.05 -> OK
    await client.acomplete(
        role=ModelRole.FAST,
        messages=[{"role": "user", "content": "step 1"}],
        budget_tracker=tracker_run_a,
    )

    # Second call in run-A: 0.06 > 0.05 -> BudgetExceededError
    with pytest.raises(BudgetExceededError) as exc_info:
        await client.acomplete(
            role=ModelRole.FAST,
            messages=[{"role": "user", "content": "step 2"}],
            budget_tracker=tracker_run_a,
        )
    assert exc_info.value.run_id == "run-A"
    assert exc_info.value.spent_cost_usd == pytest.approx(0.06)

    # Third call in run-A must fail fast before calling provider
    with pytest.raises(BudgetExceededError):
        await client.acomplete(
            role=ModelRole.FAST,
            messages=[{"role": "user", "content": "step 3"}],
            budget_tracker=tracker_run_a,
        )

    # Isolated run-B is unaffected by run-A's exhausted budget
    res_b = await client.acomplete(
        role=ModelRole.FAST,
        messages=[{"role": "user", "content": "independent run"}],
        budget_tracker=tracker_run_b,
    )
    assert res_b.cost_usd == pytest.approx(0.03)
    assert (await tracker_run_b.snapshot()).call_count == 1


async def test_budget_tracker_concurrency_safety() -> None:
    async def fake_acompletion(**kwargs: Any) -> SimpleNamespace:
        await asyncio.sleep(0.005)
        return _mock_response(model=kwargs["model"], prompt_tokens=10, completion_tokens=5)

    settings = Settings(_env_file=None, max_cost_usd_per_run=1.0)
    client = LiteLLMClient(
        settings=settings,
        acompletion_fn=fake_acompletion,
        cost_calculator_fn=lambda _resp: 0.01,
    )
    tracker = client.create_budget_tracker("run-parallel")

    results = await asyncio.gather(
        *[
            client.acomplete(
                role=ModelRole.FAST,
                messages=[{"role": "user", "content": f"task-{i}"}],
                budget_tracker=tracker,
            )
            for i in range(10)
        ]
    )

    assert len(results) == 10
    snapshot = await tracker.snapshot()
    assert snapshot.call_count == 10
    assert snapshot.total_input_tokens == 100
    assert snapshot.total_output_tokens == 50
    assert snapshot.spent_cost_usd == pytest.approx(0.10)


async def test_local_ollama_model_handles_missing_pricing_and_records_telemetry() -> None:
    captured_kwargs: dict[str, Any] = {}

    async def fake_ollama_acompletion(**kwargs: Any) -> SimpleNamespace:
        captured_kwargs.update(kwargs)
        await asyncio.sleep(0.002)
        return _mock_response(
            content="Local response",
            model="ollama/qwen2.5:14b-instruct-q4_K_M",
            prompt_tokens=320,
            completion_tokens=140,
        )

    def failing_cost_calculator(_resp: Any) -> float:
        raise ValueError("Model not found in LiteLLM pricing map")

    settings = Settings(
        _env_file=None,
        fast_model="ollama/qwen2.5:14b",
        local_ollama_base_url="http://localhost:11434",
    )
    client = LiteLLMClient(
        settings=settings,
        acompletion_fn=fake_ollama_acompletion,
        cost_calculator_fn=failing_cost_calculator,
    )
    tracker = client.create_budget_tracker("run-local")

    result = await client.acomplete(
        role=ModelRole.FAST,
        messages=[{"role": "user", "content": "Test local model"}],
        budget_tracker=tracker,
    )

    assert captured_kwargs["api_base"] == "http://localhost:11434"
    assert result.is_local_model is True
    assert result.cost_usd == 0.0
    assert result.input_tokens == 320
    assert result.output_tokens == 140
    assert result.latency_ms > 0.0
    assert result.resolved_model == "ollama/qwen2.5:14b-instruct-q4_K_M"

    snapshot = await tracker.snapshot()
    assert snapshot.spent_cost_usd == 0.0
    assert snapshot.total_input_tokens == 320
    assert snapshot.total_output_tokens == 140
    assert snapshot.call_count == 1
