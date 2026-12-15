"""Vendor-agnostic LiteLLM wrapper with per-run concurrency-safe budget tracking."""

import asyncio
import json
import logging
import re
import time
from collections.abc import Awaitable, Callable
from typing import Any

import litellm
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.config import Settings
from app.schemas.common import ModelRole

logger = logging.getLogger(__name__)

_LOCAL_MODEL_PREFIXES = ("ollama/", "ollama_chat/", "vllm/", "hosted_vllm/")
_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", flags=re.IGNORECASE)
_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", flags=re.DOTALL | re.IGNORECASE)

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
    queue_wait_ms: float = Field(default=0.0, ge=0.0)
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


def _is_retryable_llm_error(exc: Exception) -> bool:
    """Return True for HTTP 429 rate limits and transient network/service errors."""
    non_retryable = (
        litellm.BadRequestError,
        litellm.UnsupportedParamsError,
        litellm.AuthenticationError,
    )
    if isinstance(exc, non_retryable):
        return False
    retryable_types = (
        litellm.RateLimitError,
        litellm.APIConnectionError,
        litellm.ServiceUnavailableError,
        litellm.Timeout,
        ConnectionError,
        TimeoutError,
    )
    if isinstance(exc, retryable_types):
        return True
    status_code = getattr(exc, "status_code", None)
    return status_code in {429, 502, 503, 504}


class LiteLLMClient:
    """Stateless LiteLLM wrapper delegating budget accounting to per-run trackers."""

    def __init__(
        self,
        settings: Settings,
        *,
        acompletion_fn: AsyncCompletionFn | None = None,
        cost_calculator_fn: CostCalculatorFn | None = None,
        on_error: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.settings = settings
        self._acompletion = acompletion_fn or litellm.acompletion
        self._cost_calculator = cost_calculator_fn or _default_cost_calculator
        self._on_error = on_error
        self._ollama_semaphores: dict[int, asyncio.Semaphore] = {}

    def _get_ollama_semaphore(self) -> asyncio.Semaphore:
        """Return a per-event-loop Semaphore serializing local Ollama calls safely."""
        loop_id = id(asyncio.get_running_loop())
        sem = self._ollama_semaphores.get(loop_id)
        if sem is None:
            sem = asyncio.Semaphore(self.settings.ollama_max_concurrency)
            self._ollama_semaphores[loop_id] = sem
        return sem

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
            "timeout": self.settings.llm_request_timeout_seconds,
        }
        if max_tokens is not None:
            call_kwargs["max_tokens"] = max_tokens
        if response_format is not None:
            call_kwargs["response_format"] = response_format
        if _is_ollama_model(requested_model):
            call_kwargs["api_base"] = self.settings.local_ollama_base_url
        if extra_kwargs:
            call_kwargs.update(extra_kwargs)

        max_retries = self.settings.llm_max_rate_limit_retries
        base_delay = self.settings.llm_retry_base_delay_seconds
        use_ollama_sem = _is_ollama_model(requested_model)
        response: Any = None
        queue_wait_ms = 0.0
        latency_ms = 0.0
        for attempt in range(max_retries + 1):
            try:
                if use_ollama_sem:
                    q_start = time.perf_counter()
                    async with self._get_ollama_semaphore():
                        queue_wait_ms += (time.perf_counter() - q_start) * 1000.0
                        inf_start = time.perf_counter()
                        response = await self._acompletion(**call_kwargs)
                        latency_ms += (time.perf_counter() - inf_start) * 1000.0
                else:
                    inf_start = time.perf_counter()
                    response = await self._acompletion(**call_kwargs)
                    latency_ms += (time.perf_counter() - inf_start) * 1000.0
                break
            except Exception as exc:
                err_type = type(exc).__name__
                err_snippet = str(exc)[:300]
                logger.warning(
                    "LLM call failed [run=%s role=%s model=%s attempt=%d/%d]: %s: %s",
                    budget_tracker.run_id,
                    role.value,
                    requested_model,
                    attempt + 1,
                    max_retries + 1,
                    err_type,
                    err_snippet,
                )
                if self._on_error is not None:
                    self._on_error(
                        {
                            "run_id": budget_tracker.run_id,
                            "role": role.value,
                            "model": requested_model,
                            "attempt": attempt + 1,
                            "max_attempts": max_retries + 1,
                            "error_type": err_type,
                            "error": err_snippet,
                        }
                    )
                if not _is_retryable_llm_error(exc) or attempt >= max_retries:
                    raise
                delay = base_delay * (2**attempt)
                if delay > 0.0:
                    await asyncio.sleep(delay)
        latency_ms = round(latency_ms, 3)
        queue_wait_ms = round(queue_wait_ms, 3)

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
            queue_wait_ms=queue_wait_ms,
            is_local_model=local_model,
        )

    async def complete_structured[TModel: BaseModel](
        self,
        *,
        role: ModelRole,
        messages: list[dict[str, Any]],
        response_model: type[TModel],
        budget_tracker: RunBudgetTracker,
        model_override: str | None = None,
        temperature: float | None = None,
        seed: int | None = None,
        max_tokens: int | None = None,
        max_format_retries: int = 2,
        extra_kwargs: dict[str, Any] | None = None,
        validation_context: dict[str, Any] | None = None,
    ) -> tuple[TModel, LLMCallResult]:
        """Call LLM and validate JSON into response_model with up to 2 self-correction retries."""
        conversation = [dict(m) for m in messages]
        total_in = 0
        total_out = 0
        total_tok = 0
        total_cost = 0.0
        total_latency = 0.0
        total_queue_wait = 0.0
        last_error: Exception | None = None

        resolved_model = self.resolve_model_for_role(role, model_override=model_override)
        merged_extra = dict(extra_kwargs or {})
        effective_response_format: Any | None = None
        if _is_ollama_model(resolved_model):
            effective_response_format = {"type": "json_object"}
            if self.settings.ollama_disable_thinking and "qwen3" in resolved_model.lower():
                merged_extra.setdefault("think", False)

        for attempt in range(max_format_retries + 1):
            result = await self.acomplete(
                role=role,
                messages=conversation,
                budget_tracker=budget_tracker,
                model_override=model_override,
                temperature=temperature,
                seed=seed,
                max_tokens=max_tokens,
                response_format=effective_response_format,
                extra_kwargs=merged_extra or None,
            )
            total_in += result.input_tokens
            total_out += result.output_tokens
            total_tok += result.total_tokens
            total_cost += result.cost_usd
            total_latency += result.latency_ms
            total_queue_wait += result.queue_wait_ms

            no_think = _THINK_BLOCK_RE.sub("", result.content).strip()
            cleaned = _JSON_FENCE_RE.sub("", no_think).strip()
            try:
                parsed_raw = json.loads(cleaned)
                validated = response_model.model_validate(parsed_raw, context=validation_context)
                aggregated = LLMCallResult(
                    content=result.content,
                    role=result.role,
                    requested_model=result.requested_model,
                    resolved_model=result.resolved_model,
                    input_tokens=total_in,
                    output_tokens=total_out,
                    total_tokens=total_tok,
                    cost_usd=round(total_cost, 10),
                    latency_ms=round(total_latency, 3),
                    queue_wait_ms=round(total_queue_wait, 3),
                    is_local_model=result.is_local_model,
                )
                return validated, aggregated
            except (json.JSONDecodeError, ValidationError) as exc:
                last_error = exc
                if attempt >= max_format_retries:
                    break
                err_summary = str(exc)[:600]
                conversation.append({"role": "assistant", "content": result.content})
                conversation.append(
                    {
                        "role": "user",
                        "content": (
                            "Your previous output failed JSON/Pydantic validation:\n"
                            f"{err_summary}\n"
                            "Return ONLY a corrected, strictly valid JSON object matching "
                            f"schema '{response_model.__name__}' with no markdown or prose."
                        ),
                    }
                )

        raise ValueError(
            f"Structured output failed validation for '{response_model.__name__}' "
            f"after {max_format_retries + 1} attempts: {last_error}"
        ) from last_error

    def _safe_calculate_cost(self, response: Any, *, is_local: bool) -> float:
        """Return 0.0 safely for local models or when pricing metadata is unavailable."""
        if is_local:
            return 0.0
        try:
            computed = self._cost_calculator(response)
            return max(0.0, float(computed)) if computed is not None else 0.0
        except Exception:
            return 0.0
