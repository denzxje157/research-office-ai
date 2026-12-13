"""TelemetryEvent schema shared between 3D UI SSE streaming and scientific JSONL logs."""

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import RoomId, RoomStatus

TelemetryEventType = Literal[
    "room_status_changed",
    "data_flow",
    "llm_call",
    "review_completed",
    "escalation_triggered",
    "workflow_status_changed",
]


class TelemetryEvent(BaseModel):
    """Structured telemetry event for real-time 3D SSE and IEEE experiment logging."""

    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(..., min_length=1)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    run_id: str = Field(..., min_length=1)
    event_type: TelemetryEventType
    room_id: RoomId
    target_room_id: RoomId | None = Field(
        default=None,
        description="Destination room for animated data-flow lines on the 3D office map.",
    )
    status: RoomStatus
    message: str = ""
    model_name: str | None = None
    resolved_model: str | None = None
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    latency_ms: float = Field(default=0.0, ge=0.0)
    estimated_cost_usd: float = Field(default=0.0, ge=0.0)
    retry_count: int = Field(default=0, ge=0)
    artifacts: list[str] = Field(default_factory=list)
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        """Total tokens consumed in this event."""
        return self.input_tokens + self.output_tokens

    def to_sse_payload(self) -> dict[str, Any]:
        """Serialize event into a JSON-ready dictionary for FastAPI SSE streaming."""
        return self.model_dump(mode="json")

    def to_jsonl(self) -> str:
        """Serialize event as a single-line JSON string for experiment JSONL logs."""
        return self.model_dump_json()
