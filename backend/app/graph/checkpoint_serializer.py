"""Explicit msgpack allowlist serializer for LangGraph MemorySaver and AsyncPostgresSaver."""

from __future__ import annotations

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

ALLOWED_MSGPACK_MODULES: list[tuple[str, str]] = [
    ("app.schemas.common", "WorkflowStatus"),
    ("app.schemas.common", "ExperimentMode"),
    ("app.schemas.common", "AgentId"),
    ("app.schemas.common", "RoomId"),
    ("app.schemas.common", "RoomStatus"),
    ("app.schemas.common", "TaskType"),
    ("app.schemas.common", "Language"),
    ("app.schemas.state", "ExperimentConfig"),
    ("app.schemas.state", "ResearchOfficeState"),
    ("app.schemas.artifact", "DepartmentArtifact"),
    ("app.schemas.review", "ReviewReport"),
    ("app.schemas.review", "ReviewIssue"),
    ("app.schemas.telemetry", "TelemetryEvent"),
    ("app.schemas.event_brief", "EventBrief"),
    ("app.schemas.event_brief", "SourceCitation"),
    ("app.schemas.routing", "RoutingPlan"),
    ("app.schemas.routing", "ExecutionStage"),
    ("app.schemas.escalation", "EscalationRequest"),
    ("app.schemas.escalation", "EscalationOption"),
    ("app.schemas.escalation", "HumanResolution"),
    ("app.graph.workflow", "WorkflowGraphState"),
]


def build_checkpoint_serializer() -> JsonPlusSerializer:
    """Build a JsonPlusSerializer with all ResearchOffice AI schemas explicitly allowlisted."""
    return JsonPlusSerializer(allowed_msgpack_modules=ALLOWED_MSGPACK_MODULES)
