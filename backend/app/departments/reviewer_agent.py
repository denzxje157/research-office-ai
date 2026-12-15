"""Two-Tier Independent Reviewer Agent (Layer 1 Python Deterministic + Layer 2 LLM Rubric)."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from app.core.llm_client import LiteLLMClient, RunBudgetTracker
from app.departments.base import make_telemetry_event
from app.schemas.artifact import DepartmentArtifact
from app.schemas.common import AgentId, ModelRole, RoomId, RoomStatus
from app.schemas.review import ReviewIssue, ReviewReport, ReviewSeverity
from app.schemas.state import ResearchOfficeState
from app.schemas.telemetry import TelemetryEvent
from app.validators.deterministic import DeterministicValidator


class LLMRubricIssueItem(BaseModel):
    """Single structured issue returned by the Layer 2 LLM Rubric Judge."""

    model_config = ConfigDict(extra="forbid")

    severity: ReviewSeverity
    target_agent: AgentId
    field: str = Field(..., min_length=1)
    rule_code: str = Field(..., min_length=1)
    expected: str | None = None
    actual: str | None = None
    message: str = Field(..., min_length=1)
    instruction: str | None = None


class LLMRubricResponse(BaseModel):
    """Binary rubric judgment returned by Layer 2 LLM Judge."""

    model_config = ConfigDict(extra="forbid")

    passed: bool
    summary: str = ""
    issues: list[LLMRubricIssueItem] = Field(default_factory=list)


class ReviewerRunResult(BaseModel):
    """Structured output of ReviewerAgent.run()."""

    model_config = ConfigDict(extra="forbid")

    report: ReviewReport
    telemetry_events: list[TelemetryEvent] = Field(default_factory=list)
    cost_usd: float = Field(default=0.0, ge=0.0)
    tier2_skipped_agents: list[str] = Field(default_factory=list)


def collect_latest_artifacts(
    artifacts_by_agent: dict[str, list[DepartmentArtifact]],
) -> list[DepartmentArtifact]:
    """Return only active latest artifacts (is_latest=True) per department."""
    latest: list[DepartmentArtifact] = []
    for items in artifacts_by_agent.values():
        if not items:
            continue
        active = [item for item in items if item.is_latest]
        if active:
            latest.extend(active)
        else:
            max_ver = max(item.version for item in items)
            latest.extend(item for item in items if item.version == max_ver)
    return latest


def collect_previously_passed_artifact_ids(
    state: ResearchOfficeState,
) -> set[str]:
    """Identify artifact_ids that already passed both Tier 1 and Tier 2 in an earlier round."""
    if not state.review_reports:
        return set()

    agent_by_artifact: dict[str, str] = {}
    for agent_name, items in state.artifacts.items():
        for item in items:
            agent_by_artifact[item.artifact_id] = agent_name

    passed_ids: set[str] = set()
    for prev_report in state.review_reports:
        failed_agents = {iss.target_agent.value for iss in prev_report.critical_issues}
        skipped_t2 = set(prev_report.tier2_skipped_agents)
        for art_id in prev_report.checked_artifacts:
            owner = agent_by_artifact.get(art_id)
            if owner is not None and owner not in failed_agents and owner not in skipped_t2:
                passed_ids.add(art_id)
    return passed_ids


class ReviewerAgent:
    """Two-tier independent reviewer: Tier 1 Python (0 token) -> Tier 2 LLM Structured Rubric."""

    agent_id = AgentId.REVIEWER
    room_id = RoomId.REVIEWER

    def __init__(self, norms_path: Path | str | None = None) -> None:
        self._validator = DeterministicValidator(norms_path=norms_path)

    async def run(
        self,
        *,
        state: ResearchOfficeState,
        llm_client: LiteLLMClient,
        budget_tracker: RunBudgetTracker,
        round_index: int,
    ) -> ReviewerRunResult:
        """Audit latest department artifacts using Tier 1 Python and Tier 2 LLM Rubric."""
        if state.event_brief is None:
            raise ValueError("ReviewerAgent requires state.event_brief.")

        brief = state.event_brief
        latest_artifacts = collect_latest_artifacts(state.artifacts)
        checked_ids = [a.artifact_id for a in latest_artifacts]
        all_issues: list[ReviewIssue] = []
        total_cost = 0.0

        events: list[TelemetryEvent] = [
            make_telemetry_event(
                run_id=state.run_id,
                event_type="room_status_changed",
                room_id=self.room_id,
                status=RoomStatus.REVIEWING,
                message=(
                    f"Đang kiểm duyệt vòng {round_index} "
                    f"({len(latest_artifacts)} tệp đầu ra)..."
                ),
            )
        ]

        # --- TIER 1: Deterministic Python Validator (0 LLM tokens) ---
        # Business rule for parallel Document + Finance:
        # approved_budget_cap (EventBrief.budget_vnd in Plan) vs detailed_budget_total (Excel):
        # detailed_budget_total <= approved_budget_cap is VALID.
        tier1_failed_agents: set[str] = set()
        if state.experiment_config.enable_python_validator:
            tier1_report = self._validator.validate_artifacts(
                run_id=state.run_id,
                brief=brief,
                artifacts=latest_artifacts,
                round_index=round_index,
            )
            all_issues.extend(tier1_report.issues)
            tier1_failed_agents = {
                iss.target_agent.value for iss in tier1_report.critical_issues
            }

        tier2_skipped_agents = sorted(tier1_failed_agents)
        previously_passed_ids = collect_previously_passed_artifact_ids(state)
        tier2_cached_agents = sorted(
            {
                a.producer_agent.value
                for a in latest_artifacts
                if a.producer_agent.value not in tier1_failed_agents
                and a.artifact_id in previously_passed_ids
            }
        )
        tier2_candidates = [
            a
            for a in latest_artifacts
            if a.producer_agent.value not in tier1_failed_agents
            and a.artifact_id not in previously_passed_ids
        ]

        # --- TIER 2: LLM Structured Rubric Judge (per-agent short-circuit + round caching) ---
        # Skip Tier 2 for agents that failed Tier 1 AND skip unchanged artifacts that already
        # passed Tier 1 + Tier 2 in a previous round (saves tokens & latency on retry rounds).
        if state.experiment_config.enable_reviewer and tier2_candidates:
            artifact_summaries = [
                {
                    "artifact_id": a.artifact_id,
                    "producer_agent": a.producer_agent.value,
                    "artifact_type": a.artifact_type,
                    "filename": a.filename,
                    "version": a.version,
                    "metadata": a.metadata,
                }
                for a in tier2_candidates
            ]

            messages = [
                {
                    "role": "system",
                    "content": (
                        "You are the Layer 2 Independent Reviewer (LLM Rubric Judge) of "
                        "ResearchOffice AI. Evaluate semantic completeness and tone strictly "
                        "against binary criteria and return ONLY JSON matching LLMRubricResponse: "
                        "{passed: bool, summary: str, issues: [{severity: 'CRITICAL'|'MINOR', "
                        "target_agent, field, rule_code, expected, actual, message, "
                        "instruction}]}. "
                        "IMPORTANT BUDGET RULE: Distinguish approved_budget_cap (from EventBrief "
                        "in Plan) vs detailed_budget_total (from Finance Excel). "
                        "detailed_budget_total <= approved_budget_cap is VALID — NEVER flag a "
                        "CRITICAL mismatch when detailed budget is lower than or equal to the cap. "
                        "Use MINOR for stylistic suggestions (never triggers retry). "
                        "For CRITICAL issues, instruction MUST be non-empty and targeted."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        "EventBrief:\n"
                        f"{json.dumps(brief.canonical_payload(), ensure_ascii=False)}\n"
                        "Latest artifacts:\n"
                        f"{json.dumps(artifact_summaries, ensure_ascii=False)}"
                    ),
                },
            ]

            rubric, llm_res = await llm_client.complete_structured(
                role=ModelRole.FAST,
                messages=messages,
                response_model=LLMRubricResponse,
                budget_tracker=budget_tracker,
                temperature=state.experiment_config.temperature,
                seed=state.experiment_config.seed,
            )
            total_cost += llm_res.cost_usd

            events.append(
                make_telemetry_event(
                    run_id=state.run_id,
                    event_type="llm_call",
                    room_id=self.room_id,
                    status=RoomStatus.REVIEWING,
                    message="Đã hoàn tất chấm điểm Rubric Tầng 2 (LLM Judge).",
                    model_name=llm_res.requested_model,
                    resolved_model=llm_res.resolved_model,
                    input_tokens=llm_res.input_tokens,
                    output_tokens=llm_res.output_tokens,
                    latency_ms=llm_res.latency_ms,
                    estimated_cost_usd=llm_res.cost_usd,
                    metadata={
                        "tier2_skipped_agents": tier2_skipped_agents,
                        "tier2_cached_agents": tier2_cached_agents,
                        "queue_wait_ms": llm_res.queue_wait_ms,
                    },
                )
            )

            for item in rubric.issues:
                if item.target_agent.value in tier1_failed_agents:
                    continue
                instruction = item.instruction
                if item.severity == "CRITICAL" and (not instruction or not instruction.strip()):
                    instruction = f"Fix {item.field} to satisfy {item.rule_code}: {item.message}"
                all_issues.append(
                    ReviewIssue(
                        severity=item.severity,
                        source_layer="LLM_RUBRIC",
                        target_agent=item.target_agent,
                        field=item.field,
                        rule_code=item.rule_code,
                        expected=item.expected,
                        actual=item.actual,
                        message=item.message,
                        instruction=instruction,
                    )
                )

        has_critical = any(issue.severity == "CRITICAL" for issue in all_issues)
        status = "FAIL" if has_critical else "PASS"
        crit_count = sum(1 for i in all_issues if i.severity == "CRITICAL")
        minor_count = sum(1 for i in all_issues if i.severity == "MINOR")

        summary = (
            f"Review round {round_index}: {status} ({crit_count} CRITICAL, "
            f"{minor_count} MINOR across {len(latest_artifacts)} artifacts)."
        )

        report = ReviewReport(
            report_id=f"rev_r{round_index}_{uuid.uuid4().hex[:8]}",
            run_id=state.run_id,
            round_index=round_index,
            status=status,
            issues=all_issues,
            checked_artifacts=checked_ids,
            tier2_skipped_agents=tier2_skipped_agents,
            summary=summary,
        )

        events.append(
            make_telemetry_event(
                run_id=state.run_id,
                event_type="review_completed",
                room_id=self.room_id,
                status=RoomStatus.COMPLETED if status == "PASS" else RoomStatus.REVIEWING,
                message=summary,
                metadata={
                    "report_id": report.report_id,
                    "status": report.status,
                    "critical_count": crit_count,
                    "minor_count": minor_count,
                    "tier2_skipped_agents": tier2_skipped_agents,
                    "tier2_cached_agents": tier2_cached_agents,
                },
            )
        )

        return ReviewerRunResult(
            report=report,
            telemetry_events=events,
            cost_usd=total_cost,
            tier2_skipped_agents=tier2_skipped_agents,
        )
