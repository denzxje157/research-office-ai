"""Pydantic v2 request and response schemas for FastAPI REST & SSE endpoints."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.artifact import DepartmentArtifact
from app.schemas.common import Language, RoomStatus, WorkflowStatus
from app.schemas.escalation import EscalationRequest
from app.schemas.event_brief import EventBrief
from app.schemas.review import ReviewReport
from app.schemas.routing import RoutingPlan
from app.schemas.state import ExperimentConfig


class CreateRunRequest(BaseModel):
    """Payload for POST /api/runs."""

    model_config = ConfigDict(extra="forbid")

    user_request: str = Field(..., min_length=1)
    language: Language = Language.VI
    attachments: list[str] = Field(default_factory=list)
    experiment_config: ExperimentConfig | None = None


class ApproveRunRequest(BaseModel):
    """Payload for POST /api/runs/{run_id}/approve."""

    model_config = ConfigDict(extra="forbid")

    approved: bool = True
    decided_by: str = Field(default="human", min_length=1)
    reviewer_name: str | None = None
    notes: str | None = None

    @property
    def effective_reviewer(self) -> str:
        """Resolve human reviewer name from reviewer_name or decided_by."""
        if self.reviewer_name and self.reviewer_name.strip():
            return self.reviewer_name.strip()
        return self.decided_by


class RunSummary(BaseModel):
    """Lightweight run metadata returned by POST /api/runs and GET /api/runs."""

    model_config = ConfigDict(extra="forbid")

    run_id: str
    status: WorkflowStatus
    user_request: str = ""
    brief_hash: str | None = None
    total_cost_usd: float = Field(default=0.0, ge=0.0)
    created_at: datetime
    updated_at: datetime


class RunDetailResponse(BaseModel):
    """Full run state returned by GET /api/runs/{run_id}, /resolve, and /approve."""

    model_config = ConfigDict(extra="forbid")

    run_id: str
    status: WorkflowStatus
    room_statuses: dict[str, RoomStatus]
    event_brief: EventBrief | None = None
    routing_plan: RoutingPlan | None = None
    artifacts: list[DepartmentArtifact] = Field(default_factory=list)
    active_artifacts: list[DepartmentArtifact] = Field(default_factory=list)
    artifact_history: list[DepartmentArtifact] = Field(default_factory=list)
    review_reports: list[ReviewReport] = Field(default_factory=list)
    escalation_request: EscalationRequest | None = None
    total_input_tokens: int = Field(default=0, ge=0)
    total_output_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    total_cost_usd: float = Field(default=0.0, ge=0.0)
    created_at: datetime | None = None
    updated_at: datetime | None = None
