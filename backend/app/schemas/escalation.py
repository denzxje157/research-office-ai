"""Human-in-the-Loop (HITL) escalation and resolution schemas."""

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import AgentId
from app.schemas.review import ReviewIssue

EscalationReason = Literal[
    "max_retries_reached",
    "oscillation_detected",
    "non_converging_errors",
    "budget_exceeded",
    "unresolvable_conflict",
]

EscalationActionType = Literal[
    "override_brief",
    "accept_current",
    "retry_with_guidance",
    "abort",
]


class EscalationOption(BaseModel):
    """Quick-select resolution option presented to the user in the HITL modal."""

    model_config = ConfigDict(extra="forbid")

    option_id: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    action_type: EscalationActionType


class EscalationRequest(BaseModel):
    """Structured escalation payload emitted when the circuit breaker trips."""

    model_config = ConfigDict(extra="forbid")

    escalation_id: str = Field(..., min_length=1)
    run_id: str = Field(..., min_length=1)
    reason: EscalationReason
    triggered_by_agent: AgentId | None = None
    blocking_issues: list[ReviewIssue] = Field(default_factory=list)
    summary: str = Field(..., min_length=1)
    options: list[EscalationOption] = Field(..., min_length=1)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def validate_unique_option_ids(self) -> "EscalationRequest":
        """Ensure every escalation option has a unique option_id."""
        option_ids = [opt.option_id for opt in self.options]
        if len(set(option_ids)) != len(option_ids):
            raise ValueError("EscalationRequest options must have unique option_id values.")
        return self


class HumanResolution(BaseModel):
    """Decision submitted by a human reviewer to resolve an escalation."""

    model_config = ConfigDict(extra="forbid")

    escalation_id: str = Field(..., min_length=1)
    run_id: str = Field(..., min_length=1)
    selected_option_id: str = Field(..., min_length=1)
    decided_by: str = Field(..., min_length=1)
    brief_overrides: dict[str, Any] = Field(default_factory=dict)
    notes: str | None = None
    approve_as_is: bool = False
    decided_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
