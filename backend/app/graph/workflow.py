"""LangGraph Hub-and-Spoke State Machine with Parallel Fan-Out, Targeted Patching & HITL Gates."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, Send, interrupt
from pydantic import Field

from app.core.llm_client import BudgetExceededError, LiteLLMClient, RunBudgetTracker
from app.departments.base import (
    DepartmentExecutionContext,
    DepartmentRegistry,
    make_telemetry_event,
)
from app.departments.orchestrator_agent import OrchestratorAgent
from app.departments.reviewer_agent import ReviewerAgent, collect_latest_artifacts
from app.graph.checkpoint_serializer import build_checkpoint_serializer
from app.graph.convergence import ConvergenceGuard, _default_escalation_options
from app.schemas.artifact import DepartmentArtifact
from app.schemas.common import AgentId, RoomId, RoomStatus, WorkflowStatus
from app.schemas.escalation import EscalationRequest, HumanResolution
from app.schemas.state import ResearchOfficeState
from app.schemas.telemetry import TelemetryEvent
from app.storage.artifact_storage import ArtifactStorage
from app.storage.template_store import TemplateRepository


def merge_unique_strings(left: list[str], right: list[str]) -> list[str]:
    """Parallel reducer merging unique string lists across Send() branches."""
    seen = list(left)
    for item in right:
        if item not in seen:
            seen.append(item)
    return seen


class WorkflowGraphState(ResearchOfficeState):
    """Extended LangGraph state carrying execution cursor and targeted retry queue."""

    user_request: str = ""
    current_stage_index: int = 0
    active_targets: list[str] = Field(default_factory=list)
    pending_review_action: str = ""
    final_approval_granted: bool = False
    budget_exceeded_agents: Annotated[list[str], merge_unique_strings] = Field(
        default_factory=list
    )


@dataclass
class WorkflowDependencies:
    """Shared runtime services injected into LangGraph nodes (never serialized in checkpoints)."""

    llm_client: LiteLLMClient
    registry: DepartmentRegistry
    artifact_storage: ArtifactStorage
    template_repo: TemplateRepository
    budget_tracker: RunBudgetTracker | None = None
    norms_path: Path | None = None
    background_provider: Any | None = None
    orchestrator: OrchestratorAgent | None = None
    reviewer: ReviewerAgent | None = None
    convergence_guard: ConvergenceGuard | None = None
    on_events: Callable[[list[TelemetryEvent]], None] | None = None


def _append_events_jsonl(
    storage: ArtifactStorage,
    run_id: str,
    events: list[TelemetryEvent],
    on_events: Callable[[list[TelemetryEvent]], None] | None = None,
) -> None:
    """Persist structured TelemetryEvents to storage/runs/{run_id}/events.jsonl and notify SSE."""
    if not events:
        return
    run_dir = storage.base_dir / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    log_path = run_dir / "events.jsonl"
    with log_path.open("a", encoding="utf-8") as fh:
        for ev in events:
            fh.write(ev.to_jsonl() + "\n")
    if on_events is not None:
        on_events(events)


def build_research_office_graph(
    deps: WorkflowDependencies,
    *,
    checkpointer: BaseCheckpointSaver | None = None,
):
    """Compile the ResearchOffice AI LangGraph StateGraph with MemorySaver / custom checkpointer."""
    orchestrator_agent = deps.orchestrator or OrchestratorAgent()
    reviewer_agent = deps.reviewer or ReviewerAgent(norms_path=deps.norms_path)
    guard = deps.convergence_guard or ConvergenceGuard()

    # Per-run budget trackers keyed by run_id when caller doesn't inject a single tracker
    trackers: dict[str, RunBudgetTracker] = {}

    def _get_tracker(state: WorkflowGraphState) -> RunBudgetTracker:
        if deps.budget_tracker is not None and deps.budget_tracker.run_id == state.run_id:
            return deps.budget_tracker
        if state.run_id not in trackers:
            trackers[state.run_id] = deps.llm_client.create_budget_tracker(
                state.run_id,
                max_cost_usd=state.experiment_config.max_cost_usd,
            )
        return trackers[state.run_id]

    def _emit(run_id: str, events: list[TelemetryEvent]) -> None:
        _append_events_jsonl(deps.artifact_storage, run_id, events, on_events=deps.on_events)

    def _build_budget_escalation(
        *,
        run_id: str,
        triggered_by: AgentId,
        spent_usd: float,
        max_usd: float,
    ) -> EscalationRequest:
        return EscalationRequest(
            escalation_id=f"esc_{uuid.uuid4().hex[:10]}",
            run_id=run_id,
            reason="budget_exceeded",
            triggered_by_agent=triggered_by,
            blocking_issues=[],
            summary=(
                f"Đã vượt trần chi phí LLM (${spent_usd:.6f} / ${max_usd:.6f}) "
                f"tại phòng '{triggered_by.value}'. Cần quyết định từ người dùng."
            ),
            options=_default_escalation_options("budget_exceeded"),
        )

    async def orchestrator_node(state: WorkflowGraphState) -> dict[str, Any]:
        tracker = _get_tracker(state)
        start_ev = make_telemetry_event(
            run_id=state.run_id,
            event_type="room_status_changed",
            room_id=RoomId.ORCHESTRATOR,
            status=RoomStatus.RUNNING,
            message="Đang phân tích yêu cầu và trích xuất EventBrief...",
        )
        _emit(state.run_id, [start_ev])
        try:
            res = await orchestrator_agent.run(
                user_request=state.user_request,
                state=state,
                registry=deps.registry,
                llm_client=deps.llm_client,
                budget_tracker=tracker,
            )
        except BudgetExceededError as exc:
            snap = await tracker.snapshot()
            esc = _build_budget_escalation(
                run_id=state.run_id,
                triggered_by=AgentId.ORCHESTRATOR,
                spent_usd=max(snap.spent_cost_usd, exc.spent_cost_usd),
                max_usd=state.experiment_config.max_cost_usd,
            )
            err_ev = make_telemetry_event(
                run_id=state.run_id,
                event_type="escalation_triggered",
                room_id=RoomId.ORCHESTRATOR,
                status=RoomStatus.ESCALATED,
                message=str(exc),
                error="BudgetExceededError",
                metadata={"reason": "budget_exceeded"},
            )
            _emit(state.run_id, [err_ev])
            return {
                "workflow_status": WorkflowStatus.NEEDS_HUMAN_DECISION,
                "pending_escalation": esc,
                "pending_review_action": "escalate",
                "telemetry_events": [err_ev],
                "total_cost_usd": max(snap.spent_cost_usd, exc.spent_cost_usd),
            }

        snap = await tracker.snapshot()
        wf_ev = make_telemetry_event(
            run_id=state.run_id,
            event_type="workflow_status_changed",
            room_id=RoomId.ORCHESTRATOR,
            status=RoomStatus.RUNNING,
            message="Bắt đầu điều phối các phòng chuyên môn.",
        )
        all_events = [*res.telemetry_events, wf_ev]
        _emit(state.run_id, all_events)
        return {
            "workflow_status": WorkflowStatus.RUNNING,
            "event_brief": res.event_brief,
            "routing_plan": res.routing_plan,
            "current_stage_index": 0,
            "active_targets": [],
            "telemetry_events": all_events,
            "total_cost_usd": snap.spent_cost_usd,
        }

    def route_after_orchestrator(state: WorkflowGraphState) -> str:
        if state.pending_escalation is not None:
            return "human_escalation_gate"
        return "dispatch_stage"

    def dispatch_stage_node(state: WorkflowGraphState) -> dict[str, Any]:
        """Pure-Python fan-out coordinator node."""
        return {}

    def fan_out_departments(state: WorkflowGraphState) -> list[Send]:
        """Fan out parallel Send() branches for current stage OR targeted retry agents."""
        if state.active_targets:
            targets = list(state.active_targets)
        elif state.routing_plan is not None and state.current_stage_index < len(
            state.routing_plan.execution_stages
        ):
            stage = state.routing_plan.execution_stages[state.current_stage_index]
            targets = [aid.value for aid in stage.agents]
        else:
            targets = []

        return [
            Send(
                "run_department",
                {
                    "target_agent": agent_name,
                    "state_snapshot": state,
                },
            )
            for agent_name in targets
        ]

    async def run_department_node(payload: dict[str, Any]) -> dict[str, Any]:
        """Execute one specialist department plugin; writes only reducer-safe parallel fields."""
        agent_id = AgentId(payload["target_agent"])
        state: WorkflowGraphState = payload["state_snapshot"]
        plugin = deps.registry.get(agent_id)
        tracker = _get_tracker(state)

        retry_attempt = state.retry_counts.get(agent_id.value, 0)
        retry_issues = []
        if state.review_reports:
            latest_report = state.review_reports[-1]
            retry_issues = [
                iss for iss in latest_report.critical_issues if iss.target_agent == agent_id
            ]

        ctx = DepartmentExecutionContext(
            llm_client=deps.llm_client,
            budget_tracker=tracker,
            artifact_storage=deps.artifact_storage,
            template_repo=deps.template_repo,
            norms_path=deps.norms_path,
            retry_issues=retry_issues,
            retry_attempt=retry_attempt,
            background_provider=deps.background_provider,
        )

        start_ev = make_telemetry_event(
            run_id=state.run_id,
            event_type="room_status_changed",
            room_id=RoomId.from_agent(agent_id),
            status=RoomStatus.RUNNING,
            message=f"Phòng {agent_id.value} bắt đầu xử lý (vòng {retry_attempt + 1})...",
            retry_count=retry_attempt,
        )
        _emit(state.run_id, [start_ev])
        try:
            result = await plugin.run(state, ctx)
            _emit(state.run_id, result.telemetry_events)
            return {
                "artifacts": {agent_id.value: result.artifacts},
                "telemetry_events": result.telemetry_events,
            }
        except BudgetExceededError as exc:
            err_ev = make_telemetry_event(
                run_id=state.run_id,
                event_type="escalation_triggered",
                room_id=RoomId.from_agent(agent_id),
                status=RoomStatus.ESCALATED,
                message=str(exc),
                error="BudgetExceededError",
                retry_count=retry_attempt,
                metadata={"reason": "budget_exceeded"},
            )
            _emit(state.run_id, [err_ev])
            return {
                "budget_exceeded_agents": [agent_id.value],
                "telemetry_events": [err_ev],
            }

    async def stage_barrier_node(state: WorkflowGraphState) -> dict[str, Any]:
        """Single fan-in barrier syncing total_cost_usd, catching budget trips & advancing stage."""
        tracker = _get_tracker(state)
        snap = await tracker.snapshot()

        if state.budget_exceeded_agents:
            triggered = AgentId(state.budget_exceeded_agents[0])
            esc = _build_budget_escalation(
                run_id=state.run_id,
                triggered_by=triggered,
                spent_usd=snap.spent_cost_usd,
                max_usd=state.experiment_config.max_cost_usd,
            )
            return {
                "workflow_status": WorkflowStatus.NEEDS_HUMAN_DECISION,
                "pending_escalation": esc,
                "pending_review_action": "escalate",
                "active_targets": [],
                "total_cost_usd": snap.spent_cost_usd,
            }

        next_stage = (
            state.current_stage_index
            if state.active_targets
            else state.current_stage_index + 1
        )
        return {
            "current_stage_index": next_stage,
            "active_targets": [],
            "total_cost_usd": snap.spent_cost_usd,
        }

    def route_after_barrier(state: WorkflowGraphState) -> str:
        """Route to HITL escalation if budget exceeded, next stage if remaining, else reviewer."""
        if state.budget_exceeded_agents or state.pending_escalation is not None:
            return "human_escalation_gate"
        if (
            state.routing_plan is not None
            and state.current_stage_index < len(state.routing_plan.execution_stages)
        ):
            return "dispatch_stage"
        return "reviewer"

    async def reviewer_node(state: WorkflowGraphState) -> dict[str, Any]:
        """Run Two-Tier Independent Reviewer (Layer 1 Python + Layer 2 LLM Rubric)."""
        tracker = _get_tracker(state)
        round_index = len(state.review_reports) + 1
        budget_hit = False

        start_ev = make_telemetry_event(
            run_id=state.run_id,
            event_type="room_status_changed",
            room_id=RoomId.REVIEWER,
            status=RoomStatus.REVIEWING,
            message=f"Phòng Kiểm duyệt bắt đầu kiểm tra vòng {round_index}...",
        )
        _emit(state.run_id, [start_ev])
        try:
            rev_res = await reviewer_agent.run(
                state=state,
                llm_client=deps.llm_client,
                budget_tracker=tracker,
                round_index=round_index,
            )
            snap = await tracker.snapshot()
            _emit(state.run_id, rev_res.telemetry_events)
            return {
                "workflow_status": WorkflowStatus.REVIEWING,
                "review_reports": [*state.review_reports, rev_res.report],
                "telemetry_events": rev_res.telemetry_events,
                "total_cost_usd": snap.spent_cost_usd,
            }
        except BudgetExceededError as exc:
            budget_hit = True
            snap = await tracker.snapshot()
            # Run Tier-1 deterministic check only (0 tokens) to capture remaining issues
            tier1_only_state = state.model_copy(
                update={
                    "experiment_config": state.experiment_config.model_copy(
                        update={"enable_reviewer": False}
                    )
                }
            )
            rev_res = await reviewer_agent.run(
                state=tier1_only_state,
                llm_client=deps.llm_client,
                budget_tracker=tracker,
                round_index=round_index,
            )
            err_ev = make_telemetry_event(
                run_id=state.run_id,
                event_type="escalation_triggered",
                room_id=RoomId.REVIEWER,
                status=RoomStatus.ESCALATED,
                message=str(exc),
                error="BudgetExceededError",
            )
            all_events = [*rev_res.telemetry_events, err_ev]
            _emit(state.run_id, all_events)
            return {
                "workflow_status": WorkflowStatus.NEEDS_HUMAN_DECISION,
                "review_reports": [*state.review_reports, rev_res.report],
                "telemetry_events": all_events,
                "total_cost_usd": max(snap.spent_cost_usd, state.experiment_config.max_cost_usd)
                if budget_hit
                else snap.spent_cost_usd,
            }

    def convergence_guard_node(state: WorkflowGraphState) -> dict[str, Any]:
        """Pure-Python Circuit Breaker & ConvergenceGuard deciding pass / retry / escalate."""
        latest_report = state.review_reports[-1]
        decision = guard.evaluate(
            run_id=state.run_id,
            report=latest_report,
            retry_counts=state.retry_counts,
            error_history=state.error_history,
            config=state.experiment_config,
            total_cost_usd=state.total_cost_usd,
            budget_exceeded=(state.total_cost_usd >= state.experiment_config.max_cost_usd),
        )

        events: list[TelemetryEvent] = []
        if decision.action == "pass":
            events.append(
                make_telemetry_event(
                    run_id=state.run_id,
                    event_type="workflow_status_changed",
                    room_id=RoomId.REVIEWER,
                    status=RoomStatus.COMPLETED,
                    message="Kiểm duyệt đạt chuẩn. Chuyển sang cổng duyệt cuối của người dùng.",
                )
            )
            _emit(state.run_id, events)
            return {
                "workflow_status": WorkflowStatus.AWAITING_FINAL_APPROVAL,
                "pending_review_action": "pass",
                "active_targets": [],
                "pending_escalation": None,
                "telemetry_events": events,
            }

        if decision.action == "targeted_retry":
            for agent_id in decision.target_agents:
                events.append(
                    make_telemetry_event(
                        run_id=state.run_id,
                        event_type="data_flow",
                        room_id=RoomId.REVIEWER,
                        target_room_id=RoomId.from_agent(agent_id),
                        status=RoomStatus.RUNNING,
                        message=(
                            f"Trả về sửa cục bộ cho phòng {agent_id.value} "
                            f"(vòng sửa {decision.updated_retry_counts[agent_id.value]})."
                        ),
                        retry_count=decision.updated_retry_counts[agent_id.value],
                    )
                )
            _emit(state.run_id, events)
            return {
                "workflow_status": WorkflowStatus.RUNNING,
                "pending_review_action": "targeted_retry",
                "active_targets": [aid.value for aid in decision.target_agents],
                "retry_counts": decision.updated_retry_counts,
                "error_history": decision.updated_error_history,
                "telemetry_events": events,
            }

        # Escalate to Human-in-the-Loop
        esc = decision.escalation
        triggered_room = (
            RoomId.from_agent(esc.triggered_by_agent)
            if esc is not None and esc.triggered_by_agent is not None
            else RoomId.REVIEWER
        )
        events.append(
            make_telemetry_event(
                run_id=state.run_id,
                event_type="escalation_triggered",
                room_id=triggered_room,
                status=RoomStatus.ESCALATED,
                message=esc.summary if esc is not None else "Cần quyết định từ người dùng.",
                metadata={"reason": esc.reason if esc is not None else "unknown"},
            )
        )
        _emit(state.run_id, events)
        return {
            "workflow_status": WorkflowStatus.NEEDS_HUMAN_DECISION,
            "pending_review_action": "escalate",
            "active_targets": [],
            "error_history": decision.updated_error_history,
            "pending_escalation": esc,
            "telemetry_events": events,
        }

    def route_after_guard(state: WorkflowGraphState) -> str:
        if state.pending_review_action == "targeted_retry":
            return "dispatch_stage"
        if state.pending_review_action == "escalate":
            return "human_escalation_gate"
        return "human_approval_gate"

    def human_escalation_gate_node(state: WorkflowGraphState) -> Command:
        """Pure-Python HITL escalation gate (NO LLM calls; safe to pause/resume via interrupt)."""
        esc_payload = (
            state.pending_escalation.model_dump(mode="json")
            if state.pending_escalation is not None
            else {"run_id": state.run_id, "reason": "unresolvable_conflict"}
        )
        raw_resolution = interrupt(esc_payload)

        resolution = (
            raw_resolution
            if isinstance(raw_resolution, HumanResolution)
            else HumanResolution.model_validate(raw_resolution)
        )

        # Resolve chosen action_type from escalation options
        action_type = "accept_current" if resolution.approve_as_is else "override_brief"
        if state.pending_escalation is not None:
            for opt in state.pending_escalation.options:
                if opt.option_id == resolution.selected_option_id:
                    action_type = opt.action_type
                    break

        if action_type == "abort":
            ev = make_telemetry_event(
                run_id=state.run_id,
                event_type="workflow_status_changed",
                room_id=RoomId.ORCHESTRATOR,
                status=RoomStatus.FAILED,
                message=f"Người dùng ({resolution.decided_by}) đã hủy phiên xử lý.",
            )
            _emit(state.run_id, [ev])
            return Command(
                update={
                    "workflow_status": WorkflowStatus.FAILED,
                    "human_resolution": resolution,
                    "pending_escalation": None,
                    "telemetry_events": [ev],
                },
                goto=END,
            )

        if action_type == "accept_current" or resolution.approve_as_is:
            ev = make_telemetry_event(
                run_id=state.run_id,
                event_type="workflow_status_changed",
                room_id=RoomId.ORCHESTRATOR,
                status=RoomStatus.COMPLETED,
                message=(
                    f"Người dùng ({resolution.decided_by}) chấp nhận bản hiện tại; "
                    "chuyển sang cổng duyệt cuối."
                ),
            )
            _emit(state.run_id, [ev])
            return Command(
                update={
                    "workflow_status": WorkflowStatus.AWAITING_FINAL_APPROVAL,
                    "human_resolution": resolution,
                    "pending_escalation": None,
                    "telemetry_events": [ev],
                },
                goto="human_approval_gate",
            )

        # override_brief / retry_with_guidance -> apply brief_overrides and rerun affected agent
        updated_brief = state.event_brief
        if updated_brief is not None and resolution.brief_overrides:
            updated_brief = updated_brief.next_version(**resolution.brief_overrides)

        retry_targets: list[str] = []
        if (
            state.pending_escalation is not None
            and state.pending_escalation.triggered_by_agent is not None
        ):
            retry_targets = [state.pending_escalation.triggered_by_agent.value]
        elif state.routing_plan is not None:
            retry_targets = [a.value for a in state.routing_plan.selected_agents]

        ev = make_telemetry_event(
            run_id=state.run_id,
            event_type="workflow_status_changed",
            room_id=RoomId.EVENT_BRIEF_STORE,
            status=RoomStatus.RUNNING,
            message=(
                f"Người dùng ({resolution.decided_by}) cập nhật EventBrief; "
                f"chạy lại {retry_targets}."
            ),
        )
        _emit(state.run_id, [ev])
        return Command(
            update={
                "workflow_status": WorkflowStatus.RUNNING,
                "event_brief": updated_brief,
                "human_resolution": resolution,
                "pending_escalation": None,
                "active_targets": retry_targets,
                "telemetry_events": [ev],
            },
            goto="dispatch_stage",
        )

    def human_approval_gate_node(state: WorkflowGraphState) -> dict[str, Any]:
        """Pure-Python final human approval gate; artifacts stay approved=False until resumed."""
        latest = collect_latest_artifacts(state.artifacts)
        approval_payload = {
            "gate": "final_approval",
            "run_id": state.run_id,
            "artifacts": [
                {
                    "artifact_id": a.artifact_id,
                    "filename": a.filename,
                    "file_path": a.file_path,
                    "approved": a.approved,
                }
                for a in latest
            ],
        }
        decision = interrupt(approval_payload)

        approved = False
        decided_by = "human"
        if isinstance(decision, bool):
            approved = decision
        elif isinstance(decision, dict):
            approved = bool(decision.get("approved", False))
            decided_by = str(decision.get("decided_by", "human"))
        elif isinstance(decision, HumanResolution):
            approved = decision.approve_as_is
            decided_by = decision.decided_by

        if not approved:
            ev = make_telemetry_event(
                run_id=state.run_id,
                event_type="workflow_status_changed",
                room_id=RoomId.RESULT_ARCHIVE,
                status=RoomStatus.FAILED,
                message=f"Người dùng ({decided_by}) từ chối phê duyệt cuối.",
            )
            _emit(state.run_id, [ev])
            return {
                "workflow_status": WorkflowStatus.FAILED,
                "final_approval_granted": False,
                "telemetry_events": [ev],
            }

        approved_map: dict[str, list[DepartmentArtifact]] = {}
        approved_paths: list[str] = []
        for agent_name, items in state.artifacts.items():
            if not items:
                continue
            approved_list = [
                item.model_copy(update={"approved": True})
                for item in items
                if item.is_latest
            ]
            approved_map[agent_name] = approved_list
            approved_paths.extend(item.file_path for item in approved_list)

        ev_archive = make_telemetry_event(
            run_id=state.run_id,
            event_type="room_status_changed",
            room_id=RoomId.RESULT_ARCHIVE,
            status=RoomStatus.COMPLETED,
            message=f"Đã phê duyệt chính thức {len(approved_paths)} tệp và lưu vào Kho kết quả.",
            artifacts=approved_paths,
            metadata={"approved_by": decided_by},
        )
        _emit(state.run_id, [ev_archive])
        return {
            "workflow_status": WorkflowStatus.COMPLETED,
            "final_approval_granted": True,
            "artifacts": approved_map,
            "telemetry_events": [ev_archive],
        }

    # --- Assemble LangGraph StateGraph ---
    builder = StateGraph(WorkflowGraphState)
    builder.add_node("orchestrator", orchestrator_node)
    builder.add_node("dispatch_stage", dispatch_stage_node)
    builder.add_node("run_department", run_department_node)
    builder.add_node("stage_barrier", stage_barrier_node)
    builder.add_node("reviewer", reviewer_node)
    builder.add_node("convergence_guard", convergence_guard_node)
    builder.add_node("human_escalation_gate", human_escalation_gate_node)
    builder.add_node("human_approval_gate", human_approval_gate_node)

    builder.add_edge(START, "orchestrator")
    builder.add_conditional_edges(
        "orchestrator",
        route_after_orchestrator,
        {
            "dispatch_stage": "dispatch_stage",
            "human_escalation_gate": "human_escalation_gate",
        },
    )
    builder.add_conditional_edges("dispatch_stage", fan_out_departments, ["run_department"])
    builder.add_edge("run_department", "stage_barrier")
    builder.add_conditional_edges(
        "stage_barrier",
        route_after_barrier,
        {
            "dispatch_stage": "dispatch_stage",
            "reviewer": "reviewer",
            "human_escalation_gate": "human_escalation_gate",
        },
    )
    builder.add_edge("reviewer", "convergence_guard")
    builder.add_conditional_edges(
        "convergence_guard",
        route_after_guard,
        {
            "dispatch_stage": "dispatch_stage",
            "human_escalation_gate": "human_escalation_gate",
            "human_approval_gate": "human_approval_gate",
        },
    )
    builder.add_edge("human_approval_gate", END)

    return builder.compile(
        checkpointer=checkpointer or MemorySaver(serde=build_checkpoint_serializer())
    )
