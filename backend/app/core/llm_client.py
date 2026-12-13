"""Vendor-agnostic LiteLLM wrapper with per-run concurrency-safe budget tracking."""

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any

import litellm
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import Settings
from app.schemas.common import ModelRole

_LOCAL_MODEL_PREFIXES = ("ollama/", "ollama_chat/", "vllm/", "hosted_vllm/")

AsyncCompletionFn = Callable[..., Awaitable[Any]]
CostCalculatorFn = Callable[[Any], float]


class BudgetExceededError(RuntimeError):
    """Raised when a run reaches or exceeds its configured max_cost_usd."""

    def __init__(self, run_id: str, spent_cost_usd: float, max_cost_usd: float) -> None:
        self.run_id = run_id
        self.spent_cost_usd = spent_cost_usd
        self.max_cost_usd = max_cost_usd
        super().__init__(
            f"Run '{run_id}' exceeded budget cap: "
            f"spent=${spent_cost_usd:.6f} > max=${max_cost_usd:.6f}."
        )


class LLMCallResult(BaseModel):
    """Structured result from a single LiteLLM invocation."""

    model_config = ConfigDict(extra="forbid")

    content: str
    role: ModelRole
    requested_model: str
    resolved_model: str
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    total_tokens: int = Field(ge=0)
    cost_usd: float = Field(ge=0.0)
    latency_ms: float = Field(ge=0.0)
    is_local_model: bool = False


class RunBudgetSnapshot(BaseModel):
    """Immutable snapshot of a run's accumulated token and cost metrics."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str
    max_cost_usd: float = Field(gt=0.0)
    spent_cost_usd: float = Field(ge=0.0)
    remaining_cost_usd: float = Field(ge=0.0)
    total_input_tokens: int = Field(ge=0)
    total_output_tokens: int = Field(ge=0)
    call_count: int = Field(ge=0)


class RunBudgetTracker:
    """Concurrency-safe token & cost accumulator scoped to a single run_id."""

    def __init__(self, run_id: str, max_cost_usd: float) -> None:
        if not run_id.strip():
            raise ValueError("run_id must be a non-empty string.")
        if max_cost_usd <= 0.0:
            raise ValueError("max_cost_usd must be strictly positive.")

        self.run_id = run_id
        self.max_cost_usd = max_cost_usd
        self._lock = asyncio.Lock()
        self._spent_cost_usd = 0.0
        self._total_input_tokens = 0
        self._total_output_tokens = 0
        self._call_count = 0

    async def ensure_within_budget(self) -> None:
        """Fail fast before issuing a new LLM call if the budget cap is already exhausted."""
        async with self._lock:
            if self._spent_cost_usd >= self.max_cost_usd:
                raise BudgetExceededError(
                    run_id=self.run_id,
                    spent_cost_usd=self._spent_cost_usd,
                    max_cost_usd=self.max_cost_usd,
                )

    async def record_usage(
        self,
        *,
        cost_usd: float,
        input_tokens: int,
        output_tokens: int,
    ) -> RunBudgetSnapshot:
        """Atomically record usage and raise BudgetExceededError if the cap is crossed."""
        if cost_usd < 0.0:
            raise ValueError("cost_usd cannot be negative.")
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("Token counts cannot be negative.")

        async with self._lock:
            self._spent_cost_usd += cost_usd
            self._total_input_tokens += input_tokens
            self._total_output_tokens += output_tokens
            self._call_count += 1

            snapshot = self._build_snapshot()
            if self._spent_cost_usd > self.max_cost_usd:
                raise BudgetExceededError(
                    run_id=self.run_id,
                    spent_cost_usd=self._spent_cost_usd,
                    max_cost_usd=self.max_cost_usd,
                )
            return snapshot

    async def snapshot(self) -> RunBudgetSnapshot:
        """Return a thread/coroutine-safe snapshot of current run usage."""
        async with self._lock:
            return self._build_snapshot()

    def _build_snapshot(self) -> RunBudgetSnapshot:
        remaining = max(0.0, self.max_cost_usd - self._spent_cost_usd)
        return RunBudgetSnapshot(
            run_id=self.run_id,
            max_cost_usd=self.max_cost_usd,
            spent_cost_usd=round(self._spent_cost_usd, 10),
            remaining_cost_usd=round(remaining, 10),
            total_input_tokens=self._total_input_tokens,
            total_output_tokens=self._total_output_tokens,
            call_count=self._call_count,
        )


def _is_local_model(model_name: str) -> bool:
    return model_name.lower().startswith(_LOCAL_MODEL_PREFIXES)


def _is_ollama_model(model_name: str) -> bool:
    lowered = model_name.lower()
    return lowered.startswith("ollama/") or lowered.startswith("ollama_chat/")


def _default_cost_calculator(response: Any) -> float:
    cost = litellm.completion_cost(completion_response=response)
    return float(cost) if cost is not None else 0.0


def _extract_attr_or_key(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _extract_content(response: Any) -> str:
    choices = _extract_attr_or_key(response, "choices") or []
    if not choices:
        return ""
    first_choice = choices[0]
    message = _extract_attr_or_key(first_choice, "message")
    content = _extract_attr_or_key(message, "content", "")
    return content if isinstance(content, str) else str(content)


def _extract_usage_tokens(response: Any) -> tuple[int, int, int]:
    usage = _extract_attr_or_key(response, "usage")
    input_tokens = int(_extract_attr_or_key(usage, "prompt_tokens", 0) or 0)
    output_tokens = int(_extract_attr_or_key(usage, "completion_tokens", 0) or 0)
    total_tokens = int(
        _extract_attr_or_key(usage, "total_tokens", input_tokens + output_tokens)
        or (input_tokens + output_tokens)
    )
    return input_tokens, output_tokens, total_tokens


class LiteLLMClient:
    """Stateless LiteLLM wrapper delegating budget accounting to per-run trackers."""

    def __init__(
        self,
        settings: Settings,
        *,
        acompletion_fn: AsyncCompletionFn | None = None,
        cost_calculator_fn: CostCalculatorFn | None = None,
    ) -> None:
        self.settings = settings
        self._acompletion = acompletion_fn or litellm.acompletion
        self._cost_calculator = cost_calculator_fn or _default_cost_calculator

    def create_budget_tracker(
        self,
        run_id: str,
        *,
        max_cost_usd: float | None = None,
    ) -> RunBudgetTracker:
        """Create an isolated, concurrency-safe budget tracker for a specific run."""
        cap = max_cost_usd if max_cost_usd is not None else self.settings.max_cost_usd_per_run
        return RunBudgetTracker(run_id=run_id, max_cost_usd=cap)

    def resolve_model_for_role(self, role: ModelRole, model_override: str | None = None) -> str:
        """Return the LiteLLM model identifier for the requested logical role."""
        return model_override or self.settings.get_model_for_role(role)

    async def acomplete(
        self,
        *,
        role: ModelRole,
        messages: list[dict[str, Any]],
        budget_tracker: RunBudgetTracker,
        model_override: str | None = None,
        temperature: float | None = None,
        seed: int | None = None,
        max_tokens: int | None = None,
        response_format: Any | None = None,
        extra_kwargs: dict[str, Any] | None = None,
    ) -> LLMCallResult:
        """Invoke LiteLLM asynchronously with per-run budget enforcement and telemetry."""
        await budget_tracker.ensure_within_budget()

        requested_model = self.resolve_model_for_role(role, model_override=model_override)
        local_model = _is_local_model(requested_model)

        call_kwargs: dict[str, Any] = {
            "model": requested_model,
            "messages": messages,
            "temperature": (
                temperature if temperature is not None else self.settings.llm_temperature
            ),
            "seed": seed if seed is not None else self.settings.llm_seed,
            "timeout": self.settings.llm_timeout_seconds,
        }
        if max_tokens is not None:
            call_kwargs["max_tokens"] = max_tokens
        if response_format is not None:
            call_kwargs["response_format"] = response_format
        if _is_ollama_model(requested_model):
            call_kwargs["api_base"] = self.settings.local_ollama_base_url
        if extra_kwargs:
            call_kwargs.update(extra_kwargs)

        started_at = time.perf_counter()
        response = await self._acompletion(**call_kwargs)
        latency_ms = round((time.perf_counter() - started_at) * 1000.0, 3)

        input_tokens, output_tokens, total_tokens = _extract_usage_tokens(response)
        resolved_model = str(_extract_attr_or_key(response, "model") or requested_model)
        cost_usd = self._safe_calculate_cost(response, is_local=local_model)

        await budget_tracker.record_usage(
            cost_usd=cost_usd,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

        return LLMCallResult(
            content=_extract_content(response),
            role=role,
            requested_model=requested_model,
            resolved_model=resolved_model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            cost_usd=cost_usd,
            latency_ms=latency_ms,
            is_local_model=local_model,
        )

    def _safe_calculate_cost(self, response: Any, *, is_local: bool) -> float:
        """Return 0.0 safely for local models or when pricing metadata is unavailable."""
        if is_local:
            return 0.0
        try:
            computed = self._cost_calculator(response)
            return max(0.0, float(computed)) if computed is not None else 0.0
        except Exception:
            return 0.0
