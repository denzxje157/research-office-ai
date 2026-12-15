"""ReviewIssue and ReviewReport schemas for Two-Tier Independent Review."""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import AgentId

ReviewSeverity = Literal["CRITICAL", "MINOR"]
ReviewSourceLayer = Literal["PYTHON_DETERMINISTIC", "LLM_RUBRIC"]
ReviewStatus = Literal["PASS", "FAIL"]


class ReviewIssue(BaseModel):
    """Single structured issue identified by Layer 1 (Python) or Layer 2 (LLM Rubric)."""

    model_config = ConfigDict(extra="forbid")

    severity: ReviewSeverity
    source_layer: ReviewSourceLayer
    target_agent: AgentId
    field: str = Field(..., min_length=1)
    rule_code: str = Field(..., min_length=1)
    error_signature: str = Field(
        default="",
        description="Normalized deterministic key '{target_agent}:{field}:{rule_code}'.",
    )
    expected: str | None = None
    actual: str | None = None
    message: str = Field(..., min_length=1)
    instruction: str | None = Field(
        default=None,
        description="Targeted patch instruction; mandatory and non-empty for CRITICAL issues.",
    )

    @model_validator(mode="after")
    def validate_signature_and_instruction(self) -> "ReviewIssue":
        """Enforce normalized error_signature and mandatory instruction for CRITICAL issues."""
        expected_signature = f"{self.target_agent.value}:{self.field}:{self.rule_code}"
        if not self.error_signature:
            self.error_signature = expected_signature
        elif self.error_signature != expected_signature:
            raise ValueError(
                f"error_signature must match '{expected_signature}', got '{self.error_signature}'."
            )

        if self.severity == "CRITICAL" and (
            self.instruction is None or not self.instruction.strip()
        ):
            raise ValueError("CRITICAL ReviewIssue must provide a non-empty patch instruction.")
        return self


class ReviewReport(BaseModel):
    """Structured output of the Independent Reviewer department."""

    model_config = ConfigDict(extra="forbid")

    report_id: str = Field(..., min_length=1)
    run_id: str = Field(..., min_length=1)
    round_index: int = Field(default=1, ge=1)
    status: ReviewStatus
    issues: list[ReviewIssue] = Field(default_factory=list)
    checked_artifacts: list[str] = Field(default_factory=list)
    tier2_skipped_agents: list[str] = Field(
        default_factory=list,
        description="Agents skipped from Tier 2 LLM review after failing Tier 1 check.",
    )
    summary: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def validate_status_matches_issues(self) -> "ReviewReport":
        """CRITICAL issues must cause FAIL; MINOR-only issues must PASS (no retry loop)."""
        has_critical = any(issue.severity == "CRITICAL" for issue in self.issues)
        if has_critical and self.status != "FAIL":
            raise ValueError("ReviewReport status must be 'FAIL' when CRITICAL issues exist.")
        if not has_critical and self.status == "FAIL":
            raise ValueError(
                "ReviewReport status cannot be 'FAIL' without at least one CRITICAL issue."
            )
        return self

    @property
    def critical_issues(self) -> list[ReviewIssue]:
        """Return only CRITICAL issues requiring targeted patching."""
        return [issue for issue in self.issues if issue.severity == "CRITICAL"]

    @property
    def minor_issues(self) -> list[ReviewIssue]:
        """Return only MINOR advisory issues (never trigger retry)."""
        return [issue for issue in self.issues if issue.severity == "MINOR"]

    def critical_signatures_by_agent(self) -> dict[str, list[str]]:
        """Group sorted unique CRITICAL error_signatures by target_agent."""
        grouped: dict[str, set[str]] = {}
        for issue in self.critical_issues:
            grouped.setdefault(issue.target_agent.value, set()).add(issue.error_signature)
        return {agent: sorted(sigs) for agent, sigs in grouped.items()}
