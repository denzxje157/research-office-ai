"""LangGraph ResearchOfficeState, parallel fan-in reducers, and ExperimentConfig."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.artifact import DepartmentArtifact
from app.schemas.common import ExperimentMode, WorkflowStatus
from app.schemas.escalation import EscalationRequest, HumanResolution
from app.schemas.event_brief import EventBrief
from app.schemas.review import ReviewReport
from app.schemas.routing import RoutingPlan
from app.schemas.telemetry import TelemetryEvent


def merge_artifacts(
    left: dict[str, list[DepartmentArtifact]],
    right: dict[str, list[DepartmentArtifact]],
) -> dict[str, list[DepartmentArtifact]]:
    """Reducer merging per-agent artifact lists across parallel LangGraph branches."""
    merged: dict[str, list[DepartmentArtifact]] = {
        agent: list(items) for agent, items in left.items()
    }
    for agent, incoming in right.items():
        existing = merged.setdefault(agent, [])
        key_to_idx = {(item.artifact_id, item.version): idx for idx, item in enumerate(existing)}
        for item in incoming:
            key = (item.artifact_id, item.version)
            if key not in key_to_idx:
                # Supersede older versions of the same artifact_type for this agent
                for idx, prev in enumerate(existing):
                    if (
                        prev.artifact_type == item.artifact_type
                        and prev.version < item.version
                        and prev.is_latest
                    ):
                        existing[idx] = prev.model_copy(
                            update={"is_latest": False, "superseded_by": item.artifact_id}
                        )
                key_to_idx[key] = len(existing)
                existing.append(item)
            elif item.approved and not existing[key_to_idx[key]].approved:
                existing[key_to_idx[key]] = item
    return merged


def merge_telemetry_events(
    left: list[TelemetryEvent],
    right: list[TelemetryEvent],
) -> list[TelemetryEvent]:
    """Reducer appending telemetry events across parallel branches without duplicate event_id."""
    merged = list(left)
    seen_ids = {event.event_id for event in merged}
    for event in right:
        if event.event_id not in seen_ids:
            merged.append(event)
            seen_ids.add(event.event_id)
    return merged


def merge_retry_counts(
    left: dict[str, int],
    right: dict[str, int],
) -> dict[str, int]:
    """Reducer merging per-agent retry counters across parallel branches."""
    merged = dict(left)
    for agent, count in right.items():
        merged[agent] = max(merged.get(agent, 0), count)
    return merged


def merge_error_history(
    left: dict[str, list[list[str]]],
    right: dict[str, list[list[str]]],
) -> dict[str, list[list[str]]]:
    """Reducer appending per-agent error signature rounds across parallel branches."""
    merged: dict[str, list[list[str]]] = {
        agent: [list(round_sigs) for round_sigs in rounds] for agent, rounds in left.items()
    }
    for agent, incoming_rounds in right.items():
        target = merged.setdefault(agent, [])
        for round_sigs in incoming_rounds:
            target.append(list(round_sigs))
    return merged


class ExperimentConfig(BaseModel):
    """Reproducible experiment & ablation flags controllable via config (no code edits)."""

    model_config = ConfigDict(extra="forbid")

    mode: ExperimentMode = ExperimentMode.E_MULTI_FULL
    enable_routing: bool = True
    enable_reviewer: bool = True
    enable_python_validator: bool = True
    enable_loop_guard: bool = True
    enable_memory: bool = True
    seed: int = 42
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
        description=(
            "Operational default is 2; schema allows 0..5 for Phase 6 sensitivity analysis."
        ),
    )
    max_cost_usd: float = Field(default=1.0, gt=0.0)


class ResearchOfficeState(BaseModel):
    """Central Hub-and-Spoke state object managed by LangGraph with fan-in reducers."""

    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(..., min_length=1)
    workflow_status: WorkflowStatus = WorkflowStatus.PENDING
    experiment_config: ExperimentConfig = Field(default_factory=ExperimentConfig)
    event_brief: EventBrief | None = None
    routing_plan: RoutingPlan | None = None
    artifacts: Annotated[dict[str, list[DepartmentArtifact]], merge_artifacts] = Field(
        default_factory=dict
    )
    review_reports: list[ReviewReport] = Field(default_factory=list)
    retry_counts: Annotated[dict[str, int], merge_retry_counts] = Field(
        default_factory=dict,
        description="Per-agent retry counter merged safely across parallel branches.",
    )
    error_history: Annotated[dict[str, list[list[str]]], merge_error_history] = Field(
        default_factory=dict,
        description=(
            "Per-agent history of CRITICAL error_signature lists across rounds "
            "for oscillation checks."
        ),
    )
    pending_escalation: EscalationRequest | None = None
    human_resolution: HumanResolution | None = None
    telemetry_events: Annotated[list[TelemetryEvent], merge_telemetry_events] = Field(
        default_factory=list
    )
    total_cost_usd: float = Field(default=0.0, ge=0.0)
