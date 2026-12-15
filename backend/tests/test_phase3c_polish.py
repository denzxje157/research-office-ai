"""Phase 3C tests: Windows loop helper, msgpack serializer, artifact versioning,
3 editorial poster templates with QR + local fonts, strict copy schema, and new Tier 1 rules."""

from __future__ import annotations

import asyncio
import socket
from pathlib import Path
from typing import Any

import pytest
from docx import Document
from pydantic import ValidationError

from app.core.config import Settings
from app.core.event_loop import run_async_main
from app.core.llm_client import LiteLLMClient
from app.departments.design_agent import PosterCopyPayload
from app.graph.checkpoint_serializer import ALLOWED_MSGPACK_MODULES, build_checkpoint_serializer
from app.schemas.artifact import DepartmentArtifact
from app.schemas.common import AgentId, Language, ModelRole, TaskType
from app.schemas.event_brief import EventBrief
from app.schemas.state import merge_artifacts
from app.storage.template_store import TemplateRepository
from app.tools.design_renderer import (
    PosterRenderOptions,
    PosterTemplateStyle,
    ensure_light_bg_contrast,
    render_poster_assets,
)
from app.tools.document_builder import (
    DocumentNarrative,
    ScheduleRow,
    build_plan_docx,
    normalize_issue_date,
    normalize_issue_location,
    normalize_vn_document_number,
)
from app.tools.qr_utils import build_local_font_face_css, generate_qr_svg
from app.validators.deterministic import DeterministicValidator
from tests.test_phase3_api import _make_test_manager
from tests.test_phase3_workflow import _ScriptedLLM, _violating_finance_payload


def _brief_vi() -> EventBrief:
    return EventBrief(
        request_id="req_p3c_01",
        task_type=TaskType.FULL_EVENT,
        language=Language.VI,
        title="Hội thảo Khoa học Trí tuệ Nhân tạo trong Giáo dục Đại học 2026",
        organization_unit="Trường Đại học Lạc Hồng",
        event_date="2026-05-15",
        event_time="08:00 - 11:30",
        location="Hội trường A301 - Cơ sở 1, Trường Đại học Lạc Hồng",
        attendee_count=120,
        budget_vnd=25_000_000,
        brand_colors=["#003366", "#C98A00"],
    )


def test_poster_copy_payload_rejects_underscore_badge_and_bare_attendee_cta() -> None:
    """PosterCopyPayload enforces natural badge (no '_') and real CTA (not '120 đại biểu')."""
    with pytest.raises(ValidationError, match="underscores"):
        PosterCopyPayload(badge_label="AI_2026")

    with pytest.raises(ValidationError, match="call-to-action"):
        PosterCopyPayload(cta_text="120 đại biểu")

    with pytest.raises(ValidationError):
        PosterCopyPayload(highlights=["x" * 100])

    valid = PosterCopyPayload(
        template_style="academic_light",
        badge_label="HỘI THẢO KHOA HỌC 2026",
        kicker="DIỄN ĐÀN NGHIÊN CỨU",
        subtitle="Kết nối học thuật và ứng dụng trí tuệ nhân tạo trong giáo dục đại học",
        highlights=[
            "Báo cáo chuyên đề từ các nhà nghiên cứu AI đầu ngành",
            "Thảo luận mô hình quản trị đại học số thông minh",
            "Trình diễn thực nghiệm hệ thống đa tác tử ResearchOffice AI",
        ],
        cta_text="Quét mã QR để đăng ký tham dự",
    )
    assert valid.badge_label == "HỘI THẢO KHOA HỌC 2026"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "style",
    ["academic_light", "split_editorial", "bold_conference"],
)
async def test_all_three_poster_master_templates_render_with_qr_and_local_fonts(
    tmp_path: Path,
    style: PosterTemplateStyle,
) -> None:
    """All 3 Master Templates embed offline .woff2 fonts + segno QR SVG and render PNG + PDF."""
    brief = _brief_vi()
    font_css = build_local_font_face_css()
    assert "data:font/woff2;base64," in font_css
    assert "Be Vietnam Pro" in font_css

    qr_svg = generate_qr_svg("https://lhu.edu.vn/events/ai-2026")
    assert "<svg" in qr_svg and "</svg>" in qr_svg

    opts = PosterRenderOptions(
        template_style=style,
        badge_label="HỘI THẢO KHOA HỌC 2026",
        kicker="DIỄN ĐÀN HỌC THUẬT",
        subtitle="Ứng dụng Trí tuệ Nhân tạo trong đổi mới giảng dạy và quản trị đại học",
        highlights=[
            "Phiên toàn thể cùng chuyên gia AI & chuyển đổi số giáo dục",
            "Công bố kết quả nghiên cứu ứng dụng mô hình ngôn ngữ lớn",
            "Cấp giấy chứng nhận tham dự cho giảng viên và sinh viên",
        ],
        cta_text="Quét mã QR để đăng ký tham dự",
    )
    res = await render_poster_assets(
        brief, tmp_path, filename_prefix=f"poster_{style}", options=opts
    )
    png_file = Path(res.png_path)
    pdf_file = Path(res.pdf_path or "")
    html_text = Path(res.html_path).read_text(encoding="utf-8")

    assert png_file.is_file() and png_file.stat().st_size > 20_000
    assert png_file.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert pdf_file.is_file() and pdf_file.stat().st_size > 20_000
    assert pdf_file.read_bytes()[:5] == b"%PDF-"
    assert "data:font/woff2;base64," in html_text
    assert "<svg" in html_text

    # Layer 1 validator must PASS cleanly on all 3 styles
    issues = DeterministicValidator().validate_poster(
        brief=brief,
        html_path=res.html_path,
        png_path=res.png_path,
    )
    assert issues == []


def test_document_builder_vn_admin_normalization_and_tier1_new_rules(tmp_path: Path) -> None:
    """document_builder normalizes '_' doc numbers, org-as-location, and ISO schedule dates;
    DeterministicValidator catches tampered '_' codes, ISO dates, and superseded artifacts."""
    brief = _brief_vi()
    assert normalize_vn_document_number("DOC_AI_2026_HD_001") == "01/KH-BTC"
    assert normalize_vn_document_number("15/KH-NCKH") == "15/KH-NCKH"
    assert (
        normalize_issue_location("Trường Đại học Lạc Hồng", brief.organization_unit, Language.VI)
        == "Đồng Nai"
    )

    out_docx = tmp_path / "KeHoach_Normalized.docx"
    build_plan_docx(
        brief,
        DocumentNarrative(
            document_number="DOC_AI_2026_HD_001",
            issue_location="Trường Đại học Lạc Hồng",
            issue_date="2026-05-01",
            objectives=["Thúc đẩy nghiên cứu ứng dụng AI trong quản trị đại học."],
            contents=["Phiên toàn thể và thảo luận chuyên đề."],
            schedule=[
                ScheduleRow(
                    stt=1,
                    timeline="2026-05-01 - 2026-05-10",
                    task="Chuẩn bị tài liệu và gửi thư mời diễn giả",
                    owner="Phòng NCKH",
                    deliverable="Kỷ yếu, Thư mời",
                )
            ],
        ),
        out_docx,
    )

    doc = Document(str(out_docx))
    text = "\n".join(
        [p.text for p in doc.paragraphs]
        + [c.text for t in doc.tables for r in t.rows for c in r.cells]
    )
    assert "01/KH-BTC" in text
    assert "Đồng Nai, ngày 01 tháng 05 năm 2026" in text
    assert "01/05/2026 - 10/05/2026" in text
    assert "2026-05-" not in text
    assert "ĐỒNG BỘ TỪ EVENTBRIEF" not in text

    validator = DeterministicValidator()
    assert validator.validate_docx(out_docx, brief) == []

    # Tamper: inject underscore code and raw ISO date into DOCX -> Tier 1 catches BOTH
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                if "01/KH-BTC" in cell.text:
                    cell.text = cell.text.replace("01/KH-BTC", "DOC_AI_2026_001")
                if "01/05/2026 - 10/05/2026" in cell.text:
                    cell.text = cell.text.replace("01/05/2026 - 10/05/2026", "2026-05-01")
    doc.save(str(out_docx))

    tampered_issues = validator.validate_docx(out_docx, brief)
    sigs = {i.error_signature for i in tampered_issues}
    assert "document:document_number:TECHNICAL_CODE_FORBIDDEN" in sigs
    assert "document:date_format:RAW_ISO_DATE_IN_VI_DOC" in sigs

    # Tamper poster badge_label with '_' -> Tier 1 catches it
    bad_poster_issues = validator.validate_poster(
        brief=brief,
        metadata={
            "event_name": brief.title,
            "event_date": "15/05/2026",
            "event_time": brief.event_time,
            "location": brief.location,
            "badge_label": "AI_2026",
        },
    )
    assert any(
        i.error_signature == "design:badge_label:TECHNICAL_CODE_FORBIDDEN"
        for i in bad_poster_issues
    )


def test_artifact_superseding_and_tier1_superseded_guard(tmp_path: Path) -> None:
    """merge_artifacts marks older retry versions is_latest=False and Tier 1 blocks superseded."""
    brief = _brief_vi()
    f1 = tmp_path / "DuToan_VN.xlsx"
    f2 = tmp_path / "DuToan_VN_v2.xlsx"
    f1.write_bytes(b"v1")
    f2.write_bytes(b"v2")

    art_v1 = DepartmentArtifact(
        artifact_id="art_fin_v1",
        run_id="run_sup",
        producer_agent=AgentId.FINANCE,
        artifact_type="xlsx",
        filename="DuToan_VN.xlsx",
        file_path=str(f1),
        mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        version=1,
        brief_hash=brief.brief_hash,
    )
    art_v2 = DepartmentArtifact(
        artifact_id="art_fin_v2",
        run_id="run_sup",
        producer_agent=AgentId.FINANCE,
        artifact_type="xlsx",
        filename="DuToan_VN_v2.xlsx",
        file_path=str(f2),
        mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        version=2,
        brief_hash=brief.brief_hash,
    )

    merged = merge_artifacts({"finance": [art_v1]}, {"finance": [art_v2]})
    fin_list = merged["finance"]
    assert len(fin_list) == 2
    assert fin_list[0].is_latest is False
    assert fin_list[0].superseded_by == "art_fin_v2"
    assert fin_list[1].is_latest is True
    assert fin_list[1].superseded_by is None

    # Validator catches superseded artifact if accidentally passed into an approval batch
    report = DeterministicValidator().validate_artifacts(
        run_id="run_sup",
        brief=brief,
        artifacts=[fin_list[0]],
    )
    assert report.status == "FAIL"
    assert any(
        i.error_signature == "finance:artifact_version:SUPERSEDED_ARTIFACT_IN_BATCH"
        for i in report.critical_issues
    )


def test_checkpoint_serializer_and_windows_selector_event_loop() -> None:
    """Checkpoint serializer allowlists all 19+ schemas and run_async_main connects to Postgres."""
    serde = build_checkpoint_serializer()
    assert serde is not None
    assert len(ALLOWED_MSGPACK_MODULES) >= 19

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        pg_open = sock.connect_ex(("127.0.0.1", 5432)) == 0
    if not pg_open:
        pytest.skip("PostgreSQL container not running on localhost:5432.")

    async def _check_pg() -> bool:
        repo = TemplateRepository(allow_fallback=False)
        ok = await repo.initialize()
        await repo.close()
        return ok

    assert run_async_main(_check_pg()) is True


@pytest.mark.asyncio
async def test_reviewer_tier2_caches_unchanged_agents_across_retry_rounds(tmp_path: Path) -> None:
    """Round 2 must NOT re-call Tier 2 LLM for unchanged document/design that passed Round 1."""
    scripted = _ScriptedLLM(
        selected_agents=["document", "finance"],
        finance_sequence=[_violating_finance_payload(), _violating_finance_payload()],
    )
    manager = await _make_test_manager(tmp_path, scripted)
    try:
        summary = await manager.start_run(
            user_request="Soạn kế hoạch và dự toán 25 triệu cho Hội thảo AI 2026."
        )
        detail = await manager.wait_for_run(summary.run_id)
        # Round 1: document passed Tier 1 -> reviewed by Tier 2 (calls["reviewer"] == 1)
        # Round 2: finance still failed Tier 1, document is unchanged -> 0 extra Tier 2 calls!
        assert len(detail.review_reports) == 2
        assert scripted.calls["reviewer"] == 1
        assert scripted.calls["document"] == 1
        assert scripted.calls["finance"] == 2
    finally:
        await manager.shutdown()


@pytest.mark.asyncio
async def test_ollama_semaphore_separates_queue_wait_ms_from_latency_ms() -> None:
    """Concurrent Ollama calls serialize via Semaphore and track queue_wait_ms separately."""
    async def _slow_ollama(**kwargs: Any) -> dict[str, Any]:
        await asyncio.sleep(0.06)
        return {
            "model": kwargs["model"],
            "choices": [{"message": {"content": "OK"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        }

    settings = Settings(
        fast_model="ollama_chat/qwen3:4b",
        ollama_max_concurrency=1,
    )
    client = LiteLLMClient(settings, acompletion_fn=_slow_ollama)
    tracker = client.create_budget_tracker("run_sem_test", max_cost_usd=1.0)

    r1, r2 = await asyncio.gather(
        client.acomplete(
            role=ModelRole.FAST,
            messages=[{"role": "user", "content": "1"}],
            budget_tracker=tracker,
        ),
        client.acomplete(
            role=ModelRole.FAST,
            messages=[{"role": "user", "content": "2"}],
            budget_tracker=tracker,
        ),
    )
    assert max(r1.queue_wait_ms, r2.queue_wait_ms) >= 40.0
    assert r1.latency_ms >= 40.0 and r2.latency_ms >= 40.0


def test_contrast_guard_subtitle_no_echo_and_issue_date_lead_time() -> None:
    """Light bg darkens bright yellow, subtitle cannot echo title, issue_date precedes event."""
    assert ensure_light_bg_contrast("#FFCC00") == "#B87D00"
    assert ensure_light_bg_contrast("#003366") == "#003366"

    with pytest.raises(ValidationError, match="must not repeat event_name"):
        PosterCopyPayload.model_validate(
            {
                "subtitle": "Hội thảo Khoa học AI 2026",
                "badge_label": "HỘI THẢO 2026",
            },
            context={"event_name": "Hội thảo Khoa học AI 2026"},
        )

    assert (
        normalize_issue_date("2026-05-15", "2026-05-15", Language.VI)
        == "ngày 05 tháng 05 năm 2026"
    )
    assert (
        normalize_issue_date("2026-05-01", "2026-05-15", Language.VI)
        == "ngày 01 tháng 05 năm 2026"
    )
