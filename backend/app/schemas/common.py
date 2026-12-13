"""Shared enumerations and core identifier types for ResearchOffice AI."""

from enum import StrEnum


class AgentId(StrEnum):
    """Executable AI agents in the Hub-and-Spoke architecture."""

    ORCHESTRATOR = "orchestrator"
    DOCUMENT = "document"
    FINANCE = "finance"
    RESEARCH = "research"
    COMPETITION = "competition"
    DESIGN = "design"
    MEDIA = "media"
    VIDEO = "video"
    SPATIAL = "spatial"
    REVIEWER = "reviewer"


class RoomId(StrEnum):
    """All rooms rendered on the 3D Isometric office map (agents + data stores)."""

    # Agent rooms
    ORCHESTRATOR = "orchestrator"
    DOCUMENT = "document"
    FINANCE = "finance"
    RESEARCH = "research"
    COMPETITION = "competition"
    DESIGN = "design"
    MEDIA = "media"
    VIDEO = "video"
    SPATIAL = "spatial"
    REVIEWER = "reviewer"

    # Data repository rooms
    TEMPLATE_REPO = "template_repo"
    EVENT_BRIEF_STORE = "event_brief_store"
    RESULT_ARCHIVE = "result_archive"

    @classmethod
    def from_agent(cls, agent_id: AgentId) -> "RoomId":
        """Convert an executable AgentId to its corresponding 3D RoomId."""
        return cls(agent_id.value)


class RoomStatus(StrEnum):
    """Per-room live state for SSE & 3D Isometric visualization."""

    IDLE = "idle"
    WAITING = "waiting"
    RUNNING = "running"
    REVIEWING = "reviewing"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    ESCALATED = "escalated"  # Business conflict / max retries -> needs human decision
    FAILED = "failed"  # Technical / runtime error


class WorkflowStatus(StrEnum):
    """Run-level LangGraph workflow status."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    REVIEWING = "REVIEWING"
    NEEDS_HUMAN_DECISION = "NEEDS_HUMAN_DECISION"
    AWAITING_FINAL_APPROVAL = "AWAITING_FINAL_APPROVAL"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class TaskType(StrEnum):
    """Supported high-level academic office task categories."""

    RESEARCH_ADMIN = "research_admin"
    BUDGET_SETTLEMENT = "budget_settlement"
    COMPETITION = "competition"
    FULL_EVENT = "full_event"
    POSTER_ONLY = "poster_only"
    CUSTOM = "custom"


class Language(StrEnum):
    """Supported document & communication languages."""

    VI = "vi"
    EN = "en"
    ZH = "zh"


class ExperimentMode(StrEnum):
    """Experimental benchmark configurations for ablation & comparative studies."""

    A_SINGLE_RAW = "A_single_raw"
    B_SINGLE_RAG = "B_single_rag"
    C_SINGLE_RAG_TOOLS = "C_single_rag_tools"
    D_MULTI_STATIC = "D_multi_static"
    E_MULTI_FULL = "E_multi_full"


class ModelRole(StrEnum):
    """Logical LLM roles configured via environment variables."""

    ORCHESTRATOR = "orchestrator"
    FAST = "fast"
    STRONG = "strong"
    VISION = "vision"
