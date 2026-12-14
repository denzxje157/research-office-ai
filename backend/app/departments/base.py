"""Plugin architecture for specialist departments: BaseDepartmentAgent and DepartmentRegistry."""

from __future__ import annotations

import json
import re
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.llm_client import LiteLLMClient, RunBudgetTracker
from app.schemas.artifact import DepartmentArtifact
from app.schemas.common import AgentId, RoomId, RoomStatus
from app.schemas.review import ReviewIssue
from app.schemas.routing import ExecutionStage
from app.schemas.state import ResearchOfficeState
from app.schemas.telemetry import TelemetryEvent, TelemetryEventType
from app.storage.artifact_storage import ArtifactStorage
from app.storage.template_store import TemplateRepository

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", flags=re.IGNORECASE)


def parse_llm_json[TModel: BaseModel](content: str, model_cls: type[TModel]) -> TModel:
    """Parse structured JSON returned by an LLM (stripping optional markdown fences)."""
    cleaned = _CODE_FENCE_RE.sub("", content.strip()).strip()
    data = json.loads(cleaned)
    return model_cls.model_validate(data)


def make_telemetry_event(
    *,
    run_id: str,
    event_type: TelemetryEventType,
    room_id: RoomId,
    status: RoomStatus,
    message: str = "",
    target_room_id: RoomId | None = None,
    model_name: str | None = None,
    resolved_model: str | None = None,
    input_tokens: int = 0,
    output_tokens: int = 0,
    latency_ms: float = 0.0,
    estimated_cost_usd: float = 0.0,
    retry_count: int = 0,
    artifacts: list[str] | None = None,
    error: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> TelemetryEvent:
    """Create a TelemetryEvent with a unique deterministic-prefix event_id."""
    return TelemetryEvent(
        event_id=f"evt_{uuid.uuid4().hex[:12]}",
        run_id=run_id,
        event_type=event_type,
        room_id=room_id,
        target_room_id=target_room_id,
        status=status,
        message=message,
        model_name=model_name,
        resolved_model=resolved_model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=latency_ms,
        estimated_cost_usd=estimated_cost_usd,
        retry_count=retry_count,
        artifacts=list(artifacts or []),
        error=error,
        metadata=dict(metadata or {}),
    )


@dataclass
class DepartmentExecutionContext:
    """Runtime dependencies and targeted retry context passed to a specialist department."""

    llm_client: LiteLLMClient
    budget_tracker: RunBudgetTracker
    artifact_storage: ArtifactStorage
    template_repo: TemplateRepository
    norms_path: Path | None = None
    retry_issues: list[ReviewIssue] = field(default_factory=list)
    retry_attempt: int = 0
    background_provider: Any | None = None

    @property
    def artifact_version(self) -> int:
        """Version counter starting at 1 and incrementing per retry round."""
        return self.retry_attempt + 1


class DepartmentRunResult(BaseModel):
    """Structured output returned by any BaseDepartmentAgent plugin."""

    model_config = ConfigDict(extra="forbid")

    agent_id: AgentId
    artifacts: list[DepartmentArtifact] = Field(default_factory=list)
    telemetry_events: list[TelemetryEvent] = Field(default_factory=list)
    cost_usd: float = Field(default=0.0, ge=0.0)
    summary: str = ""


class BaseDepartmentAgent(ABC):
    """Abstract plugin contract for all specialist office departments."""

    agent_id: AgentId
    room_id: RoomId
    description: str
    dependencies: tuple[AgentId, ...] = ()

    @abstractmethod
    async def run(
        self,
        state: ResearchOfficeState,
        context: DepartmentExecutionContext,
    ) -> DepartmentRunResult:
        """Execute department logic using EventBrief and deterministic tools."""


class DepartmentRegistry:
    """Dynamic plugin registry allowing Phase 4 departments to plug in without editing graph."""

    def __init__(self) -> None:
        self._agents: dict[AgentId, BaseDepartmentAgent] = {}

    def register(self, agent: BaseDepartmentAgent) -> None:
        """Register a specialist department plugin."""
        if agent.agent_id in {AgentId.ORCHESTRATOR, AgentId.REVIEWER}:
            raise ValueError(
                f"Core control agent '{agent.agent_id.value}' cannot be registered as a department."
            )
        self._agents[agent.agent_id] = agent

    def get(self, agent_id: AgentId) -> BaseDepartmentAgent:
        """Retrieve a registered department plugin by AgentId."""
        if agent_id not in self._agents:
            raise KeyError(f"Department agent '{agent_id.value}' is not registered.")
        return self._agents[agent_id]

    def has(self, agent_id: AgentId) -> bool:
        """Return True if agent_id is registered."""
        return agent_id in self._agents

    def list_agents(self) -> list[BaseDepartmentAgent]:
        """Return all registered department plugins in registration order."""
        return list(self._agents.values())

    def list_agent_ids(self) -> list[AgentId]:
        """Return all registered department AgentIds in registration order."""
        return list(self._agents.keys())

    def compute_execution_stages(self, selected_agents: list[AgentId]) -> list[ExecutionStage]:
        """Topologically group selected agents into parallel ExecutionStages by dependencies."""
        if not selected_agents:
            raise ValueError("selected_agents must contain at least one registered department.")

        selected_set = set(selected_agents)
        for aid in selected_agents:
            if aid not in self._agents:
                raise KeyError(f"Cannot schedule unregistered agent '{aid.value}'.")

        remaining = list(selected_agents)
        completed: set[AgentId] = set()
        stages: list[ExecutionStage] = []
        stage_idx = 0

        while remaining:
            ready = [
                aid
                for aid in remaining
                if all(
                    dep in completed or dep not in selected_set
                    for dep in self._agents[aid].dependencies
                )
            ]
            if not ready:
                cycle_names = [a.value for a in remaining]
                raise ValueError(f"Cyclic department dependencies detected: {cycle_names}.")

            stages.append(
                ExecutionStage(
                    stage_index=stage_idx,
                    agents=ready,
                    parallel=len(ready) > 1,
                )
            )
            completed.update(ready)
            remaining = [aid for aid in remaining if aid not in completed]
            stage_idx += 1

        return stages
