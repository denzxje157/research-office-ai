"""Real Phase 3A LangGraph integration tests (mocks ONLY LiteLLM responses; real files & graph)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from openpyxl import load_workbook

from app.core.config import Settings
from app.core.llm_client import LiteLLMClient
from app.departments import create_default_registry
from app.graph.checkpoint_serializer import build_checkpoint_serializer
from app.graph.workflow import WorkflowDependencies, WorkflowGraphState, build_research_office_graph
from app.schemas.common import AgentId, RoomId, RoomStatus, WorkflowStatus
from app.schemas.escalation import HumanResolution
from app.schemas.state import ExperimentConfig
from app.schemas.telemetry import TelemetryEvent
from app.storage.artifact_storage import ArtifactStorage
from app.storage.template_store import TemplateRepository


def _fake_llm_response(payload: dict[str, Any], model: str = "mock/model") -> dict[str, Any]:
    return {
        "model": model,
        "choices": [{"message": {"content": json.dumps(payload, ensure_ascii=False)}}],
        "usage": {"prompt_tokens": 120, "completion_tokens": 80, "total_tokens": 200},
    }


def _default_doc_payload() -> dict[str, Any]:
    return {
        "document_number": "20/KH-NCKH",
        "issue_location": "Đồng Nai",
        "issue_date": "ngày 01 tháng 05 năm 2026",
        "objectives": ["Kết nối cộng đồng nghiên cứu AI ứng dụng tại trường đại học."],
        "contents": ["Phiên toàn thể và trình diễn hệ thống đa tác tử."],
        "schedule": [
            {
                "stt": 1,
                "timeline": "01/05 - 10/05/2026",
                "task": "Chuẩn bị kế hoạch, dự toán và truyền thông",
                "owner": "Ban Tổ chức",
                "deliverable": "Bộ hồ sơ sự kiện",
            }
        ],
        "budget_note": "Tổng dự toán chi tiết không vượt trần ngân sách được duyệt.",
        "implementation_notes": "Các phòng ban phối hợp thực hiện đúng tiến độ.",
    }


def _compliant_finance_payload() -> dict[str, Any]:
    # Total = 6M + 5M + 4.8M + 3.6M + 3M + 2M = 24,400,000 <= 25,000,000 cap
    return {
        "items": [
            {
                "item_name": "Thuê hội trường & âm thanh ánh sáng",
                "unit": "buổi",
                "quantity": 1,
                "unit_price_vnd": 6_000_000,
                "rule_id": "SYN_DM_01",
                "notes": "Hội trường A301",
            },
            {
                "item_name": "Thù lao báo cáo viên chính",
                "unit": "buổi",
                "quantity": 2,
                "unit_price_vnd": 2_500_000,
                "rule_id": "SYN_DM_02",
                "notes": "2 diễn giả",
            },
            {
                "item_name": "In ấn tài liệu & kỷ yếu",
                "unit": "bộ",
                "quantity": 120,
                "unit_price_vnd": 40_000,
                "rule_id": "SYN_DM_03",
                "notes": "120 bộ",
            },
            {
                "item_name": "Giải khát giữa giờ (Tea-break)",
                "unit": "suất",
                "quantity": 120,
                "unit_price_vnd": 30_000,
                "rule_id": "SYN_DM_04",
                "notes": "120 suất",
            },
            {
                "item_name": "Thiết kế backdrop, poster & truyền thông",
                "unit": "gói",
                "quantity": 1,
                "unit_price_vnd": 3_000_000,
                "rule_id": "SYN_DM_05",
                "notes": "Gói truyền thông",
            },
            {
                "item_name": "Văn phòng phẩm & hậu cần",
                "unit": "gói",
                "quantity": 1,
                "unit_price_vnd": 2_000_000,
                "rule_id": "SYN_DM_06",
                "notes": "Thẻ đeo, bảng tên",
            },
        ]
    }


def _violating_finance_payload() -> dict[str, Any]:
    # Violates SYN_DM_04 max unit price (95,000 > 50,000) AND exceeds 25,000,000 total cap
    return {
        "items": [
            {
                "item_name": "Giải khát giữa giờ cao cấp (vượt định mức)",
                "unit": "suất",
                "quantity": 120,
                "unit_price_vnd": 95_000,
                "rule_id": "SYN_DM_04",
                "notes": "Vượt đơn giá định mức 50.000",
            },
            {
                "item_name": "Thuê hội trường mở rộng",
                "unit": "buổi",
                "quantity": 2,
                "unit_price_vnd": 8_000_000,
                "rule_id": "SYN_DM_01",
                "notes": "Đẩy tổng lên 27.4M > 25M",
            },
        ]
    }


def _default_design_payload() -> dict[str, Any]:
    return {
        "subtitle": "Chuyển đổi số quản lý nghiên cứu khoa học & tổ chức sự kiện học thuật",
        "kicker": "THÔNG BÁO SỰ KIỆN",
        "tag_label": "HỘI THẢO KHOA HỌC",
        "highlights": [
            "Báo cáo chuyên đề từ chuyên gia AI",
            "Trình diễn hệ thống ResearchOffice AI",
        ],
        "background_prompt": "Abstract academic navy and gold geometric background, no text",
        "attendee_label": "Trân trọng kính mời!",
    }


def _rubric_pass_payload(with_minor: bool = False) -> dict[str, Any]:
    issues = []
    if with_minor:
        issues.append(
            {
                "severity": "MINOR",
                "target_agent": "document",
                "field": "objectives",
                "rule_code": "STYLE_SUGGESTION",
                "message": "Có thể bổ sung thêm chỉ tiêu định lượng cho mục tiêu hội thảo.",
                "instruction": None,
            }
        )
    return {"passed": True, "summary": "All rubric criteria satisfied.", "issues": issues}


async def _make_repo() -> TemplateRepository:
    repo = TemplateRepository(
        database_url=(
            "postgresql+psycopg://invalid:invalid@127.0.0.1:59999/none"
            if sys.platform == "win32"
            else None
        ),
        allow_fallback=True,
    )
    await repo.initialize()
    await repo.seed_default_templates()
    return repo


class _ScriptedLLM:
    """Deterministic fake LiteLLM completion handler tracking per-agent call counts."""

    def __init__(
        self,
        *,
        selected_agents: list[str],
        finance_sequence: list[dict[str, Any]] | None = None,
        rubric_with_minor: bool = False,
    ) -> None:
        self.selected_agents = selected_agents
        self.finance_sequence = list(finance_sequence or [_compliant_finance_payload()])
        self.rubric_with_minor = rubric_with_minor
        self.calls: dict[str, int] = {
            "orchestrator": 0,
            "document": 0,
            "finance": 0,
            "design": 0,
            "reviewer": 0,
        }

    @property
    def total_calls(self) -> int:
        return sum(self.calls.values())

    async def __call__(self, **kwargs: Any) -> dict[str, Any]:
        sys_msg = kwargs["messages"][0]["content"]
        model = kwargs.get("model", "mock/model")

        if "Orchestrator & Adaptive Router" in sys_msg:
            self.calls["orchestrator"] += 1
            return _fake_llm_response(
                {
                    "task_type": "poster_only"
                    if self.selected_agents == ["design"]
                    else "full_event",
                    "language": "vi",
                    "title": "Hội thảo Khoa học AI trong Giáo dục Đại học 2026",
                    "organization_unit": "Trường Đại học Lạc Hồng",
                    "event_date": "2026-05-15",
                    "event_time": "08:00 - 11:30",
                    "location": "Hội trường A301 - Cơ sở 1, Trường Đại học Lạc Hồng",
                    "attendee_count": 120,
                    "budget_vnd": 25_000_000,
                    "brand_colors": ["#003366", "#F2A900"],
                    "selected_agents": self.selected_agents,
                    "rationale": f"Selected {self.selected_agents} based on user request.",
                },
                model=model,
            )

        if "Document Department" in sys_msg:
            self.calls["document"] += 1
            return _fake_llm_response(_default_doc_payload(), model=model)

        if "Finance Department" in sys_msg:
            idx = min(self.calls["finance"], len(self.finance_sequence) - 1)
            self.calls["finance"] += 1
            return _fake_llm_response(self.finance_sequence[idx], model=model)

        if "Design Department" in sys_msg:
            self.calls["design"] += 1
            return _fake_llm_response(_default_design_payload(), model=model)

        if "Layer 2 Independent Reviewer" in sys_msg:
            self.calls["reviewer"] += 1
            return _fake_llm_response(
                _rubric_pass_payload(with_minor=self.rubric_with_minor),
                model=model,
            )

        raise AssertionError(f"Unexpected system prompt: {sys_msg[:80]}")


def _build_graph_and_client(
    tmp_path: Path,
    scripted: _ScriptedLLM,
    repo: TemplateRepository,
):
    settings = Settings()
    llm_client = LiteLLMClient(
        settings,
        acompletion_fn=scripted,
        cost_calculator_fn=lambda _resp: 0.002,
    )
    storage = ArtifactStorage(base_dir=tmp_path / "storage")
    deps = WorkflowDependencies(
        llm_client=llm_client,
        registry=create_default_registry(),
        artifact_storage=storage,
        template_repo=repo,
    )
    graph = build_research_office_graph(
        deps, checkpointer=MemorySaver(serde=build_checkpoint_serializer())
    )
    return graph, storage


@pytest.mark.asyncio
async def test_1_selective_routing_poster_only(tmp_path: Path) -> None:
    """Scenario 1: 'Chỉ làm poster' runs ONLY orchestrator -> design -> reviewer; skips doc/fin."""
    repo = await _make_repo()
    try:
        scripted = _ScriptedLLM(selected_agents=["design"])
        graph, _storage = _build_graph_and_client(tmp_path, scripted, repo)
        config = {"configurable": {"thread_id": "thread_poster_only"}}

        initial = WorkflowGraphState(
            run_id="run_poster_only",
            user_request="Chỉ làm poster cho Hội thảo Khoa học AI 2026 vào ngày 15/05/2026.",
            experiment_config=ExperimentConfig(enable_routing=True),
        )
        await graph.ainvoke(initial, config=config)

        snap = graph.get_state(config)
        state = WorkflowGraphState.model_validate(snap.values)

        assert state.routing_plan is not None
        assert state.routing_plan.selected_agents == [AgentId.DESIGN]
        assert set(state.routing_plan.skipped_agents) == {AgentId.DOCUMENT, AgentId.FINANCE}
        assert scripted.calls["design"] == 1
        assert scripted.calls["document"] == 0
        assert scripted.calls["finance"] == 0
        assert "design" in state.artifacts
        assert "document" not in state.artifacts
        assert "finance" not in state.artifacts

        # Verify skipped telemetry emitted for document & finance
        skipped_rooms = {
            ev.room_id for ev in state.telemetry_events if ev.status == RoomStatus.SKIPPED
        }
        assert {RoomId.DOCUMENT, RoomId.FINANCE}.issubset(skipped_rooms)

        # Verify real PNG & PDF exist on disk
        for art in state.artifacts["design"]:
            assert Path(art.file_path).is_file()
            assert Path(art.file_path).stat().st_size > 1_000
    finally:
        await repo.close()


@pytest.mark.asyncio
async def test_2_parallel_full_event_and_static_routing_mode(tmp_path: Path) -> None:
    """Scenario 2: Parallel execution of doc+finance+design produces real files & events.jsonl."""
    repo = await _make_repo()
    try:
        # Even if LLM says ['design'], enable_routing=False (Config D) must run all 3 departments
        scripted = _ScriptedLLM(selected_agents=["design"], rubric_with_minor=True)
        graph, storage = _build_graph_and_client(tmp_path, scripted, repo)
        config = {"configurable": {"thread_id": "thread_full_parallel"}}

        initial = WorkflowGraphState(
            run_id="run_full_parallel",
            user_request="Lập trọn bộ kế hoạch, dự toán 25 triệu và poster cho Hội thảo AI 2026.",
            experiment_config=ExperimentConfig(enable_routing=False),
        )
        await graph.ainvoke(initial, config=config)

        snap = graph.get_state(config)
        state = WorkflowGraphState.model_validate(snap.values)

        assert state.routing_plan is not None
        assert set(state.routing_plan.selected_agents) == {
            AgentId.DOCUMENT,
            AgentId.FINANCE,
            AgentId.DESIGN,
        }
        assert state.routing_plan.skipped_agents == []
        assert len(state.routing_plan.execution_stages) == 1
        assert state.routing_plan.execution_stages[0].parallel is True

        # Verify real .docx, .xlsx (with =SUM), .png, .pdf files on disk
        doc_file = Path(state.artifacts["document"][0].file_path)
        fin_file = Path(state.artifacts["finance"][0].file_path)
        des_types = {a.artifact_type for a in state.artifacts["design"]}
        assert doc_file.is_file() and doc_file.suffix == ".docx"
        assert fin_file.is_file() and fin_file.suffix == ".xlsx"
        assert {"png", "pdf"}.issubset(des_types)

        wb = load_workbook(str(fin_file), data_only=False)
        ws = wb["DuToan"]
        assert ws["F16"].value == "=SUM(F10:F15)"

        # MINOR issue from Tier 2 must NOT trigger retry; detailed_budget <= cap PASSES
        assert state.review_reports[-1].status == "PASS"
        assert len(state.review_reports[-1].minor_issues) == 1
        assert state.retry_counts == {}
        assert state.workflow_status == WorkflowStatus.AWAITING_FINAL_APPROVAL

        # Verify events.jsonl written and parseable
        jsonl_path = storage.base_dir / "runs" / "run_full_parallel" / "events.jsonl"
        assert jsonl_path.is_file()
        lines = [ln for ln in jsonl_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        parsed_events = [TelemetryEvent.model_validate_json(ln) for ln in lines]
        assert len(parsed_events) >= 8
    finally:
        await repo.close()


@pytest.mark.asyncio
async def test_3_tier1_catches_finance_error_and_targeted_patch_succeeds(tmp_path: Path) -> None:
    """Scenario 3: Round 1 finance error -> Tier 1 catches -> retries ONLY finance -> PASS."""
    repo = await _make_repo()
    try:
        scripted = _ScriptedLLM(
            selected_agents=["document", "finance", "design"],
            finance_sequence=[_violating_finance_payload(), _compliant_finance_payload()],
        )
        graph, _storage = _build_graph_and_client(tmp_path, scripted, repo)
        config = {"configurable": {"thread_id": "thread_targeted_patch"}}

        initial = WorkflowGraphState(
            run_id="run_targeted_patch",
            user_request="Tổ chức Hội thảo AI 2026 trọn gói với ngân sách 25 triệu.",
            experiment_config=ExperimentConfig(enable_routing=True, max_retries=2),
        )
        await graph.ainvoke(initial, config=config)

        snap = graph.get_state(config)
        state = WorkflowGraphState.model_validate(snap.values)

        # Round 1 failed deterministically at Tier 1; Round 2 passed
        assert len(state.review_reports) == 2
        assert state.review_reports[0].status == "FAIL"
        r1_sigs = {i.error_signature for i in state.review_reports[0].critical_issues}
        assert "finance:row_10.unit_price:EXCEEDS_UNIT_NORM" in r1_sigs
        assert "finance:total_budget:EXCEEDS_EVENT_BRIEF_BUDGET" in r1_sigs
        assert state.review_reports[1].status == "PASS"

        # Targeted patching: ONLY finance was retried; document & design ran ONCE
        assert scripted.calls["document"] == 1
        assert scripted.calls["design"] == 1
        assert scripted.calls["finance"] == 2
        assert state.retry_counts.get("finance") == 1
        assert "document" not in state.retry_counts
        assert "design" not in state.retry_counts
        assert len(state.artifacts["finance"]) == 2
        assert state.workflow_status == WorkflowStatus.AWAITING_FINAL_APPROVAL
    finally:
        await repo.close()


@pytest.mark.asyncio
async def test_4_convergence_guard_halts_oscillating_loop_and_resumes_without_llm(
    tmp_path: Path,
) -> None:
    """Scenario 4: Repeating error trips ConvergenceGuard -> HITL escalation -> clean resume."""
    repo = await _make_repo()
    try:
        # Finance repeats identical norm-violating output -> oscillation / non-converging
        scripted = _ScriptedLLM(
            selected_agents=["finance"],
            finance_sequence=[_violating_finance_payload(), _violating_finance_payload()],
        )
        graph, _storage = _build_graph_and_client(tmp_path, scripted, repo)
        config = {"configurable": {"thread_id": "thread_escalation"}}

        initial = WorkflowGraphState(
            run_id="run_escalation",
            user_request="Lập dự toán kinh phí hội thảo với ngân sách 25 triệu.",
            experiment_config=ExperimentConfig(enable_routing=True, max_retries=2),
        )
        await graph.ainvoke(initial, config=config)

        # Must pause at human_escalation_gate with NEEDS_HUMAN_DECISION & RoomStatus.ESCALATED
        snap = graph.get_state(config)
        assert "human_escalation_gate" in snap.next
        state = WorkflowGraphState.model_validate(snap.values)
        assert state.workflow_status == WorkflowStatus.NEEDS_HUMAN_DECISION
        assert state.pending_escalation is not None
        assert state.pending_escalation.reason in {"oscillation_detected", "non_converging_errors"}
        assert any(ev.status == RoomStatus.ESCALATED for ev in state.telemetry_events)

        calls_before_resume = scripted.total_calls

        # Resume with HumanResolution choosing accept_current -> must NOT re-call any LLM!
        resolution = HumanResolution(
            escalation_id=state.pending_escalation.escalation_id,
            run_id="run_escalation",
            selected_option_id="opt_accept_current",
            decided_by="giang_vien_01",
            approve_as_is=True,
            notes="Chấp nhận bản dự toán hiện tại để trình duyệt ngoại lệ.",
        )
        await graph.ainvoke(Command(resume=resolution), config=config)

        assert scripted.total_calls == calls_before_resume
        snap_after = graph.get_state(config)
        assert "human_approval_gate" in snap_after.next
        state_after = WorkflowGraphState.model_validate(snap_after.values)
        assert state_after.workflow_status == WorkflowStatus.AWAITING_FINAL_APPROVAL
        assert state_after.human_resolution is not None
        assert state_after.human_resolution.decided_by == "giang_vien_01"
    finally:
        await repo.close()


@pytest.mark.asyncio
async def test_5_human_approval_gate_enforces_unapproved_until_resumed(tmp_path: Path) -> None:
    """Scenario 5: Artifacts stay approved=False at gate; resume approves & marks archive done."""
    repo = await _make_repo()
    try:
        scripted = _ScriptedLLM(selected_agents=["document", "finance"])
        graph, _storage = _build_graph_and_client(tmp_path, scripted, repo)
        config = {"configurable": {"thread_id": "thread_approval"}}

        initial = WorkflowGraphState(
            run_id="run_approval",
            user_request="Soạn kế hoạch và dự toán cho Hội thảo Khoa học AI 2026.",
            experiment_config=ExperimentConfig(enable_routing=True),
        )
        await graph.ainvoke(initial, config=config)

        # Paused at human_approval_gate: ALL artifacts MUST still be approved=False
        snap_paused = graph.get_state(config)
        assert "human_approval_gate" in snap_paused.next
        paused_state = WorkflowGraphState.model_validate(snap_paused.values)
        assert paused_state.workflow_status == WorkflowStatus.AWAITING_FINAL_APPROVAL
        for items in paused_state.artifacts.values():
            for art in items:
                assert art.approved is False

        calls_before_approval = scripted.total_calls

        # Resume final approval gate -> 0 extra LLM calls, approved=True, RESULT_ARCHIVE completed
        await graph.ainvoke(
            Command(resume={"approved": True, "decided_by": "truong_ban_nckh"}),
            config=config,
        )

        assert scripted.total_calls == calls_before_approval
        snap_done = graph.get_state(config)
        assert snap_done.next == ()
        done_state = WorkflowGraphState.model_validate(snap_done.values)
        assert done_state.workflow_status == WorkflowStatus.COMPLETED
        assert done_state.final_approval_granted is True
        for items in done_state.artifacts.values():
            assert all(art.approved is True for art in items)

        archive_events = [
            ev
            for ev in done_state.telemetry_events
            if ev.room_id == RoomId.RESULT_ARCHIVE and ev.status == RoomStatus.COMPLETED
        ]
        assert len(archive_events) == 1
    finally:
        await repo.close()
