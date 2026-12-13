"""Unit tests validating all Phase 1 Pydantic v2 Single Source of Truth schemas."""

import json

import pytest
from pydantic import ValidationError

from app.schemas import (
    AgentId,
    DepartmentArtifact,
    EscalationOption,
    EscalationRequest,
    EventBrief,
    ExecutionStage,
    ExperimentConfig,
    ExperimentMode,
    HumanResolution,
    Language,
    ResearchOfficeState,
    ReviewIssue,
    ReviewReport,
    RoomId,
    RoomStatus,
    RoutingPlan,
    SourceCitation,
    TaskType,
    TelemetryEvent,
    WorkflowStatus,
    merge_artifacts,
    merge_error_history,
    merge_retry_counts,
    merge_telemetry_events,
)


def _sample_brief() -> EventBrief:
    return EventBrief(
        request_id="req-2026-001",
        task_type=TaskType.FULL_EVENT,
        language=Language.VI,
        title="Hội thảo Khoa học Sinh viên 2026",
        organization_unit="Trường Đại học Lạc Hồng",
        event_date="2026-05-20",
        event_time="08:00 - 11:30",
        location="Hội trường A301",
        attendee_count=200,
        budget_vnd=50_000_000.0,
        project_code="NCKH-2026-09",
        principal_investigator="TS. Nguyễn Văn A",
        attachments=["docs/ke_hoach_mau.docx"],
        citations=[
            SourceCitation(
                source_id="src-1",
                title="Yêu cầu người dùng",
                reference="user_prompt",
                excerpt="Tổ chức hội thảo 200 người, kinh phí 50 triệu",
            ),
            SourceCitation(
                source_id="src-2",
                title="Quy chế chi tiêu nội bộ",
                reference="QC-CTNB-2025.pdf",
            ),
        ],
        field_sources={
            "attendee_count": ["src-1"],
            "budget_vnd": ["src-1", "src-2"],
        },
    )


def test_agent_id_and_room_id_separation() -> None:
    agent_values = {a.value for a in AgentId}
    room_values = {r.value for r in RoomId}

    assert agent_values == {
        "orchestrator",
        "document",
        "finance",
        "research",
        "competition",
        "design",
        "media",
        "video",
        "spatial",
        "reviewer",
    }
    assert agent_values.issubset(room_values)
    assert room_values - agent_values == {
        "template_repo",
        "event_brief_store",
        "result_archive",
    }
    assert RoomId.from_agent(AgentId.FINANCE) == RoomId.FINANCE
    assert {RoomStatus.IDLE, RoomStatus.FAILED, RoomStatus.ESCALATED}.issubset(set(RoomStatus))


def test_event_brief_deterministic_hash_and_tamper_detection() -> None:
    brief_a = _sample_brief()
    brief_b = _sample_brief()

    assert len(brief_a.brief_hash) == 64
    assert brief_a.brief_hash == brief_b.brief_hash
    assert brief_a.version == 1

    # Explicit matching hash is accepted
    brief_reloaded = EventBrief(**brief_a.model_dump())
    assert brief_reloaded.brief_hash == brief_a.brief_hash

    # Tampered hash must be rejected
    tampered = brief_a.model_dump()
    tampered["brief_hash"] = "0" * 64
    with pytest.raises(ValidationError, match="does not match deterministic SHA-256"):
        EventBrief(**tampered)

    # next_version() bumps version cleanly without mutating original brief
    brief_v2 = brief_a.next_version(budget_vnd=60_000_000.0)
    assert brief_a.version == 1
    assert brief_a.budget_vnd == 50_000_000.0
    assert brief_v2.version == 2
    assert brief_v2.budget_vnd == 60_000_000.0
    assert brief_v2.brief_hash != brief_a.brief_hash
    assert brief_v2.brief_hash == brief_v2.compute_brief_hash()

    with pytest.raises(ValueError, match="Cannot manually override"):
        brief_a.next_version(version=99)


def test_event_brief_citations_and_brand_color_validation() -> None:
    data = _sample_brief().model_dump(exclude={"brief_hash"})
    data["field_sources"] = {"budget_vnd": ["missing-src"]}
    with pytest.raises(ValidationError, match="unknown source_id"):
        EventBrief(**data)

    bad_color = _sample_brief().model_dump(exclude={"brief_hash"})
    bad_color["brand_colors"] = ["blue"]
    with pytest.raises(ValidationError, match="Invalid hex color"):
        EventBrief(**bad_color)

    dup_citations = _sample_brief().model_dump(exclude={"brief_hash"})
    dup_citations["citations"].append(
        {"source_id": "src-1", "title": "Duplicate", "reference": "dup"}
    )
    with pytest.raises(ValidationError, match="Duplicate citation source_id"):
        EventBrief(**dup_citations)


def test_routing_plan_validation() -> None:
    plan = RoutingPlan(
        request_id="req-2026-001",
        selected_agents=[AgentId.DOCUMENT, AgentId.FINANCE, AgentId.DESIGN],
        skipped_agents=[AgentId.VIDEO, AgentId.SPATIAL, AgentId.COMPETITION],
        execution_stages=[
            ExecutionStage(stage_index=0, agents=[AgentId.DOCUMENT, AgentId.FINANCE]),
            ExecutionStage(stage_index=1, agents=[AgentId.DESIGN], parallel=False),
        ],
        rationale="Poster & budget plan requested; video and spatial layout skipped.",
    )
    assert len(plan.execution_stages) == 2

    # Overlap between selected and skipped must fail
    with pytest.raises(ValidationError, match="both selected and skipped"):
        RoutingPlan(
            request_id="req-2026-001",
            selected_agents=[AgentId.DESIGN],
            skipped_agents=[AgentId.DESIGN],
            execution_stages=[ExecutionStage(stage_index=0, agents=[AgentId.DESIGN])],
            rationale="Invalid overlap",
        )

    # Missing selected agent in execution_stages must fail
    with pytest.raises(ValidationError, match="must appear in execution_stages"):
        RoutingPlan(
            request_id="req-2026-001",
            selected_agents=[AgentId.DOCUMENT, AgentId.FINANCE],
            skipped_agents=[],
            execution_stages=[ExecutionStage(stage_index=0, agents=[AgentId.DOCUMENT])],
            rationale="Missing finance stage",
        )


def test_department_artifact_defaults_unapproved() -> None:
    brief = _sample_brief()
    artifact = DepartmentArtifact(
        artifact_id="art-001",
        run_id="run-001",
        producer_agent=AgentId.FINANCE,
        artifact_type="xlsx",
        filename="DuToan.xlsx",
        file_path="outputs/run-001/DuToan.xlsx",
        mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        brief_hash=brief.brief_hash,
    )
    assert artifact.approved is False
    assert artifact.version == 1


def test_review_issue_and_report_invariants() -> None:
    # CRITICAL issue auto-computes normalized signature and requires non-empty instruction
    critical = ReviewIssue(
        severity="CRITICAL",
        source_layer="PYTHON_DETERMINISTIC",
        target_agent=AgentId.FINANCE,
        field="total_budget_vnd",
        rule_code="BUDGET_OVER_CAP",
        expected="<= 50000000",
        actual="60000000",
        message="Tổng dự toán vượt kinh phí cho phép.",
        instruction="Giảm hạng mục in ấn hoặc đề xuất điều chỉnh kinh phí.",
    )
    assert critical.error_signature == "finance:total_budget_vnd:BUDGET_OVER_CAP"

    # CRITICAL without instruction must fail
    with pytest.raises(ValidationError, match="non-empty patch instruction"):
        ReviewIssue(
            severity="CRITICAL",
            source_layer="PYTHON_DETERMINISTIC",
            target_agent=AgentId.FINANCE,
            field="total_budget_vnd",
            rule_code="BUDGET_OVER_CAP",
            message="Vượt định mức.",
            instruction="   ",
        )

    # Wrong error_signature format must fail
    with pytest.raises(ValidationError, match="error_signature must match"):
        ReviewIssue(
            severity="MINOR",
            source_layer="LLM_RUBRIC",
            target_agent=AgentId.DOCUMENT,
            field="intro",
            rule_code="STYLE_TONE",
            error_signature="wrong:sig",
            message="Có thể viết trang trọng hơn.",
        )

    # MINOR-only report must PASS (never FAIL)
    minor = ReviewIssue(
        severity="MINOR",
        source_layer="LLM_RUBRIC",
        target_agent=AgentId.DOCUMENT,
        field="intro",
        rule_code="STYLE_TONE",
        message="Gợi ý trau chuốt câu mở đầu.",
    )
    passed_report = ReviewReport(
        report_id="rev-001",
        run_id="run-001",
        status="PASS",
        issues=[minor],
    )
    assert len(passed_report.critical_issues) == 0
    assert len(passed_report.minor_issues) == 1

    with pytest.raises(ValidationError, match="cannot be 'FAIL' without at least one CRITICAL"):
        ReviewReport(
            report_id="rev-002",
            run_id="run-001",
            status="FAIL",
            issues=[minor],
        )

    with pytest.raises(ValidationError, match="must be 'FAIL' when CRITICAL issues exist"):
        ReviewReport(
            report_id="rev-003",
            run_id="run-001",
            status="PASS",
            issues=[critical],
        )

    failed_report = ReviewReport(
        report_id="rev-004",
        run_id="run-001",
        status="FAIL",
        issues=[critical, minor],
    )
    assert failed_report.critical_signatures_by_agent() == {
        "finance": ["finance:total_budget_vnd:BUDGET_OVER_CAP"]
    }


def test_escalation_and_human_resolution() -> None:
    issue = ReviewIssue(
        severity="CRITICAL",
        source_layer="PYTHON_DETERMINISTIC",
        target_agent=AgentId.FINANCE,
        field="total_budget_vnd",
        rule_code="MIN_NORM_EXCEEDS_BUDGET",
        expected="<= 50000000",
        actual="60000000",
        message="Định mức tối thiểu cho 200 người vượt ngân sách.",
        instruction="Cần người dùng quyết định tăng kinh phí hoặc giảm số người.",
    )
    req = EscalationRequest(
        escalation_id="esc-001",
        run_id="run-001",
        reason="unresolvable_conflict",
        triggered_by_agent=AgentId.FINANCE,
        blocking_issues=[issue],
        summary="Xung đột định mức tối thiểu (60 triệu) và ngân sách gốc (50 triệu).",
        options=[
            EscalationOption(
                option_id="opt-1",
                label="Tăng kinh phí lên 60 triệu",
                description="Cập nhật budget_vnd trong EventBrief thành 60,000,000.",
                action_type="override_brief",
            ),
            EscalationOption(
                option_id="opt-2",
                label="Giảm quy mô còn 160 người",
                description="Cập nhật attendee_count trong EventBrief thành 160.",
                action_type="override_brief",
            ),
        ],
    )
    resolution = HumanResolution(
        escalation_id=req.escalation_id,
        run_id="run-001",
        selected_option_id="opt-1",
        decided_by="lecturer@lhu.edu.vn",
        brief_overrides={"budget_vnd": 60_000_000.0},
    )
    assert resolution.selected_option_id == "opt-1"


def test_telemetry_event_sse_and_jsonl() -> None:
    event = TelemetryEvent(
        event_id="evt-001",
        run_id="run-001",
        event_type="data_flow",
        room_id=RoomId.EVENT_BRIEF_STORE,
        target_room_id=RoomId.FINANCE,
        status=RoomStatus.RUNNING,
        message="Đang chuyển EventBrief sang Phòng Tài chính",
        model_name="deepseek/deepseek-chat",
        resolved_model="deepseek-chat",
        input_tokens=1200,
        output_tokens=300,
        latency_ms=420.5,
        estimated_cost_usd=0.0012,
    )
    assert event.total_tokens == 1500
    sse_payload = event.to_sse_payload()
    assert sse_payload["room_id"] == "event_brief_store"
    assert sse_payload["target_room_id"] == "finance"

    parsed_jsonl = json.loads(event.to_jsonl())
    assert parsed_jsonl["run_id"] == "run-001"
    assert parsed_jsonl["status"] == "running"


def test_research_office_state_and_experiment_config() -> None:
    config = ExperimentConfig(
        mode=ExperimentMode.D_MULTI_STATIC,
        enable_routing=False,
        enable_reviewer=True,
        enable_python_validator=True,
        enable_loop_guard=True,
        enable_memory=False,
        seed=123,
        temperature=0.0,
        max_retries=2,
        max_cost_usd=0.75,
    )
    state = ResearchOfficeState(
        run_id="run-exp-01",
        workflow_status=WorkflowStatus.RUNNING,
        experiment_config=config,
        event_brief=_sample_brief(),
        retry_counts={"finance": 1},
        error_history={"finance": [["finance:total_budget_vnd:BUDGET_OVER_CAP"]]},
    )
    assert state.retry_counts["finance"] == 1
    assert len(state.error_history["finance"]) == 1

    # Sensitivity analysis allows 0 <= max_retries <= 5 (default 2)
    assert ExperimentConfig().max_retries == 2
    assert ExperimentConfig(max_retries=5).max_retries == 5
    with pytest.raises(ValidationError):
        ExperimentConfig(max_retries=6)


def test_langgraph_parallel_state_reducers() -> None:
    brief = _sample_brief()
    art_doc = DepartmentArtifact(
        artifact_id="art-doc-1",
        run_id="run-1",
        producer_agent=AgentId.DOCUMENT,
        artifact_type="docx",
        filename="KeHoach.docx",
        file_path="outputs/KeHoach.docx",
        mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        brief_hash=brief.brief_hash,
    )
    art_fin = DepartmentArtifact(
        artifact_id="art-fin-1",
        run_id="run-1",
        producer_agent=AgentId.FINANCE,
        artifact_type="xlsx",
        filename="DuToan.xlsx",
        file_path="outputs/DuToan.xlsx",
        mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        brief_hash=brief.brief_hash,
    )
    merged_arts = merge_artifacts({"document": [art_doc]}, {"finance": [art_fin]})
    assert set(merged_arts.keys()) == {"document", "finance"}
    # Deduplicates same (artifact_id, version)
    deduped = merge_artifacts(merged_arts, {"document": [art_doc]})
    assert len(deduped["document"]) == 1

    ev1 = TelemetryEvent(
        event_id="ev-1",
        run_id="run-1",
        event_type="room_status_changed",
        room_id=RoomId.DOCUMENT,
        status=RoomStatus.RUNNING,
    )
    ev2 = TelemetryEvent(
        event_id="ev-2",
        run_id="run-1",
        event_type="room_status_changed",
        room_id=RoomId.FINANCE,
        status=RoomStatus.RUNNING,
    )
    merged_ev = merge_telemetry_events([ev1], [ev1, ev2])
    assert [e.event_id for e in merged_ev] == ["ev-1", "ev-2"]

    merged_retries = merge_retry_counts({"document": 1}, {"finance": 2, "document": 0})
    assert merged_retries == {"document": 1, "finance": 2}

    merged_hist = merge_error_history(
        {"finance": [["finance:total:OVER_CAP"]]},
        {"finance": [["finance:total:SUM_MISMATCH"]], "design": [["design:date:MISMATCH"]]},
    )
    assert len(merged_hist["finance"]) == 2
    assert len(merged_hist["design"]) == 1
