"""Pydantic v2 request and response schemas for FastAPI REST & SSE endpoints."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.artifact import DepartmentArtifact
from app.schemas.common import Language, RoomStatus, TaskType, WorkflowStatus
from app.schemas.escalation import EscalationRequest
from app.schemas.event_brief import EventBrief, SourceCitation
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


class RecoveredEventBrief(BaseModel):
    """Read-only EventBrief view preserving original brief_hash during disk recovery."""

    model_config = ConfigDict(extra="forbid")

    request_id: str
    version: int = 1
    task_type: TaskType
    language: Language = Language.VI
    title: str
    organization_unit: str = "Trường Đại học Lạc Hồng"
    event_date: str | None = None
    event_time: str | None = None
    location: str | None = None
    attendee_count: int | None = None
    budget_vnd: float | None = None
    project_code: str | None = None
    principal_investigator: str | None = None
    brand_colors: list[str] = Field(default_factory=lambda: ["#003366", "#F2A900"])
    attachments: list[str] = Field(default_factory=list)
    citations: list[SourceCitation] = Field(default_factory=list)
    field_sources: dict[str, list[str]] = Field(default_factory=dict)
    brief_hash: str


class RunDetailResponse(BaseModel):
    """Full run state returned by GET /api/runs/{run_id}, /resolve, and /approve."""

    model_config = ConfigDict(extra="forbid")

    run_id: str
    status: WorkflowStatus
    room_statuses: dict[str, RoomStatus]
    event_brief: EventBrief | RecoveredEventBrief | None = None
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
