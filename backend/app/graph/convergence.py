"""ConvergenceGuard & Circuit Breaker preventing infinite multi-agent retry loops."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import AgentId
from app.schemas.escalation import EscalationOption, EscalationReason, EscalationRequest
from app.schemas.review import ReviewIssue, ReviewReport
from app.schemas.state import ExperimentConfig

GuardAction = Literal["pass", "targeted_retry", "escalate"]


class ConvergenceDecision(BaseModel):
    """Deterministic routing decision produced after each Reviewer round."""

    model_config = ConfigDict(extra="forbid")

    action: GuardAction
    target_agents: list[AgentId] = Field(default_factory=list)
    updated_retry_counts: dict[str, int] = Field(default_factory=dict)
    updated_error_history: dict[str, list[list[str]]] = Field(default_factory=dict)
    escalation: EscalationRequest | None = None


def _default_escalation_options(reason: EscalationReason) -> list[EscalationOption]:
    options = [
        EscalationOption(
            option_id="opt_override_brief",
            label="Điều chỉnh EventBrief và chạy lại",
            description="Cập nhật ngân sách/thông số trong EventBrief để giải quyết xung đột.",
            action_type="override_brief",
        ),
        EscalationOption(
            option_id="opt_accept_current",
            label="Chấp nhận bản hiện tại và duyệt cuối",
            description="Bỏ qua cảnh báo hiện tại để chuyển sang bước duyệt phát hành cuối cùng.",
            action_type="accept_current",
        ),
        EscalationOption(
            option_id="opt_abort",
            label="Dừng phiên xử lý",
            description="Hủy luồng xử lý hiện tại để kiểm tra thủ công.",
            action_type="abort",
        ),
    ]
    if reason == "budget_exceeded":
        options[0] = EscalationOption(
            option_id="opt_increase_cap",
            label="Chấp nhận bản hiện tại (đã đạt trần chi phí LLM)",
            description="Giữ các tệp đã tạo và chuyển sang bước duyệt cuối.",
            action_type="accept_current",
        )
        return [options[0], options[2]]
    return options


class ConvergenceGuard:
    """Enforces 4 deterministic loop-breaking invariants (0 LLM tokens):

    1. retry_counts[agent] >= experiment_config.max_retries
    2. Non-converging errors: |E_{t+1}| >= |E_t| after at least 1 retry round
    3. Oscillation detection: current error_signature set equals any earlier round
    4. Budget cap exceeded or unresolvable conflict
    """

    def evaluate(
        self,
        *,
        run_id: str,
        report: ReviewReport,
        retry_counts: dict[str, int],
        error_history: dict[str, list[list[str]]],
        config: ExperimentConfig,
        total_cost_usd: float = 0.0,
        budget_exceeded: bool = False,
    ) -> ConvergenceDecision:
        """Decide whether to PASS, perform TARGETED RETRY, or ESCALATE to human."""
        critical_by_agent = report.critical_signatures_by_agent()

        # MINOR-only or 0 issues -> PASS immediately
        if not critical_by_agent:
            return ConvergenceDecision(action="pass")

        # 4. Budget cap exceeded -> escalate immediately
        if budget_exceeded or total_cost_usd >= config.max_cost_usd:
            escalation = EscalationRequest(
                escalation_id=f"esc_{uuid.uuid4().hex[:10]}",
                run_id=run_id,
                reason="budget_exceeded",
                triggered_by_agent=AgentId(next(iter(critical_by_agent.keys()))),
                blocking_issues=report.critical_issues,
                summary=(
                    f"Đã chạm trần chi phí LLM "
                    f"(${total_cost_usd:.4f} / ${config.max_cost_usd:.4f}) "
                    "khi vẫn còn lỗi CRITICAL cần xử lý."
                ),
                options=_default_escalation_options("budget_exceeded"),
            )
            return ConvergenceDecision(action="escalate", escalation=escalation)

        # Record this round's CRITICAL error_signature list per failing agent
        new_history_delta: dict[str, list[list[str]]] = {}
        new_retry_delta: dict[str, int] = {}
        target_agents: list[AgentId] = []

        for agent_name, current_sigs in critical_by_agent.items():
            agent_id = AgentId(agent_name)
            prev_rounds = error_history.get(agent_name, [])
            current_retry = retry_counts.get(agent_name, 0)
            new_history_delta[agent_name] = [list(current_sigs)]

            blocking_for_agent: list[ReviewIssue] = [
                iss for iss in report.critical_issues if iss.target_agent == agent_id
            ]

            # Condition 1: max_retries reached
            if current_retry >= config.max_retries:
                return self._build_escalation(
                    run_id=run_id,
                    reason="max_retries_reached",
                    agent_id=agent_id,
                    blocking_issues=blocking_for_agent,
                    summary=(
                        f"Phòng '{agent_name}' đã đạt giới hạn sửa lại "
                        f"({current_retry}/{config.max_retries}) nhưng vẫn còn "
                        f"{len(current_sigs)} lỗi CRITICAL."
                    ),
                    history_delta=new_history_delta,
                )

            if config.enable_loop_guard and len(prev_rounds) >= 1:
                current_set = set(current_sigs)

                # Condition 3: Oscillation (error signature set repeated from an earlier round)
                if any(set(prev) == current_set for prev in prev_rounds):
                    return self._build_escalation(
                        run_id=run_id,
                        reason="oscillation_detected",
                        agent_id=agent_id,
                        blocking_issues=blocking_for_agent,
                        summary=(
                            f"Phát hiện dao động lặp lỗi tại phòng '{agent_name}': "
                            f"tập lỗi {sorted(current_set)} lặp lại từ vòng trước."
                        ),
                        history_delta=new_history_delta,
                    )

                # Condition 2: Non-converging errors (|E_{t+1}| >= |E_t|)
                prev_count = len(prev_rounds[-1])
                if len(current_sigs) >= prev_count:
                    return self._build_escalation(
                        run_id=run_id,
                        reason="non_converging_errors",
                        agent_id=agent_id,
                        blocking_issues=blocking_for_agent,
                        summary=(
                            f"Lỗi tại phòng '{agent_name}' không giảm sau vòng sửa "
                            f"(|E_new|={len(current_sigs)} >= |E_old|={prev_count})."
                        ),
                        history_delta=new_history_delta,
                    )

            target_agents.append(agent_id)
            new_retry_delta[agent_name] = current_retry + 1

        return ConvergenceDecision(
            action="targeted_retry",
            target_agents=target_agents,
            updated_retry_counts=new_retry_delta,
            updated_error_history=new_history_delta,
        )

    @staticmethod
    def _build_escalation(
        *,
        run_id: str,
        reason: EscalationReason,
        agent_id: AgentId,
        blocking_issues: list[ReviewIssue],
        summary: str,
        history_delta: dict[str, list[list[str]]],
    ) -> ConvergenceDecision:
        escalation = EscalationRequest(
            escalation_id=f"esc_{uuid.uuid4().hex[:10]}",
            run_id=run_id,
            reason=reason,
            triggered_by_agent=agent_id,
            blocking_issues=blocking_issues,
            summary=summary,
            options=_default_escalation_options(reason),
        )
        return ConvergenceDecision(
            action="escalate",
            updated_error_history=history_delta,
            escalation=escalation,
        )
