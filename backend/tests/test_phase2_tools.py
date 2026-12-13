"""Real integration tests for Phase 2 deterministic tools, storage, and templates."""

from __future__ import annotations

import asyncio
import json
import socket
import sys
from pathlib import Path

import pytest
from docx import Document
from openpyxl import load_workbook

from app.schemas.common import AgentId, Language, TaskType
from app.schemas.event_brief import EventBrief, SourceCitation
from app.storage.artifact_storage import ArtifactStorage
from app.storage.template_store import TemplateRecord, TemplateRepository
from app.tools.design_renderer import PosterRenderOptions, render_poster_assets
from app.tools.document_builder import (
    DocumentNarrative,
    LibreOfficeNotFoundError,
    ScheduleRow,
    build_plan_docx,
    convert_docx_to_pdf,
)
from app.tools.finance_builder import (
    BudgetLineItem,
    build_budget_xlsx,
    load_spending_norms,
)

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "app" / "templates"


def _sample_brief_vi() -> EventBrief:
    return EventBrief(
        request_id="req_phase2_vi_01",
        task_type=TaskType.FULL_EVENT,
        language=Language.VI,
        title="Hội thảo Khoa học Trí tuệ Nhân tạo trong Giáo dục Đại học 2026",
        organization_unit="Trường Đại học Lạc Hồng",
        event_date="2026-05-15",
        event_time="08:00 - 11:30",
        location="Hội trường A301 - Cơ sở 1, Trường Đại học Lạc Hồng",
        attendee_count=120,
        budget_vnd=25_000_000,
        brand_colors=["#003366", "#F2A900"],
        citations=[
            SourceCitation(
                source_id="SRC_USER_01",
                title="Yêu cầu tổ chức hội thảo khoa học",
                reference="user_prompt:req_phase2_vi_01",
            )
        ],
    )


def _sample_brief_en() -> EventBrief:
    return EventBrief(
        request_id="req_phase2_en_01",
        task_type=TaskType.FULL_EVENT,
        language=Language.EN,
        title="International Symposium on Applied AI in Higher Education 2026",
        organization_unit="Lac Hong University",
        event_date="2026-06-10",
        event_time="09:00 - 16:00",
        location="Auditorium A301, Campus 1, Lac Hong University",
        attendee_count=100,
        budget_vnd=30_000_000,
        brand_colors=["#003366", "#F2A900"],
    )


def test_synthetic_templates_have_origin_metadata() -> None:
    """All built-in dev templates must exist and carry SYNTHETIC_DEV provenance metadata."""
    norms = load_spending_norms()
    assert norms.template_origin == "SYNTHETIC_DEV"
    assert len(norms.rules) >= 5
    for rule in norms.rules:
        assert "SYNTHETIC_DEV" in rule.citation_ref

    for docx_name in ("KeHoach_VN.docx", "Plan_EN.docx"):
        doc = Document(str(TEMPLATES_DIR / docx_name))
        assert doc.core_properties.category == "SYNTHETIC_DEV"
        assert "SYNTHETIC_DEV" in doc.core_properties.comments

    for xlsx_name in ("DuToan_VN.xlsx", "Budget_EN.xlsx"):
        wb = load_workbook(str(TEMPLATES_DIR / xlsx_name))
        assert "_META" in wb.sheetnames
        meta_ws = wb["_META"]
        meta_dict = {
            meta_ws.cell(row=r, column=1).value: meta_ws.cell(row=r, column=2).value
            for r in range(2, meta_ws.max_row + 1)
        }
        assert meta_dict["template_origin"] == "SYNTHETIC_DEV"

    poster_html = (TEMPLATES_DIR / "Poster_VN.html").read_text(encoding="utf-8")
    assert 'content="SYNTHETIC_DEV"' in poster_html
    assert "background_image_url" in poster_html


def test_document_builder_vi_and_en_real_docx(tmp_path: Path) -> None:
    """docxtpl renders real VI/EN .docx files with EventBrief facts and SHA-256 checksums."""
    storage = ArtifactStorage(base_dir=tmp_path / "storage")
    narrative = DocumentNarrative(
        document_number="12/KH-NCKH",
        issue_location="Đồng Nai",
        issue_date="ngày 01 tháng 05 năm 2026",
        objectives=[
            "Kết nối giảng viên, nhà nghiên cứu và sinh viên trong lĩnh vực AI.",
            "Công bố các kết quả nghiên cứu ứng dụng nổi bật năm 2026.",
        ],
        contents=[
            "Phiên toàn thể: Ứng dụng LLM trong quản trị đại học.",
            "Phiên chuyên đề: Thực hành kiểm chứng đa tác tử.",
        ],
        schedule=[
            ScheduleRow(
                stt=1,
                timeline="01/05 - 07/05/2026",
                task="Ban hành kế hoạch & gửi thư mời diễn giả",
                owner="Phòng NCKH",
                deliverable="Kế hoạch, Thư mời",
            ),
            ScheduleRow(
                stt=2,
                timeline="15/05/2026",
                task="Tổ chức hội thảo chính thức",
                owner="Ban Tổ chức",
                deliverable="Biên bản & Kỷ yếu",
            ),
        ],
    )

    for brief, filename, tpl_id in [
        (_sample_brief_vi(), "KeHoach_VN.docx", "tpl_kehoach_vn_v1"),
        (_sample_brief_en(), "Plan_EN.docx", "tpl_plan_en_v1"),
    ]:
        out_path = storage.prepare_path("run_p2_doc", AgentId.DOCUMENT, filename)
        built = build_plan_docx(brief, narrative, out_path)
        assert built.is_file()
        assert built.stat().st_size > 10_000

        # Reverse-parse with python-docx
        doc = Document(str(built))
        all_text = "\n".join(
            [p.text for p in doc.paragraphs]
            + [c.text for t in doc.tables for r in t.rows for c in r.cells]
        )
        expected_date = "15/05/2026" if brief.language == Language.VI else brief.event_date
        assert brief.title in all_text
        assert expected_date in all_text
        assert brief.location in all_text
        assert "SYNTHETIC_DEV" not in all_text
        assert "brief_hash" not in all_text
        assert "SYNTHETIC_DEV" in doc.core_properties.comments
        assert "{{" not in all_text
        assert "{%" not in all_text

        artifact = storage.register_artifact(
            run_id="run_p2_doc",
            producer_agent=AgentId.DOCUMENT,
            artifact_type="docx",
            file_path=built,
            brief_hash=brief.brief_hash,
            template_id=tpl_id,
        )
        assert artifact.approved is False
        assert artifact.checksum_sha256 is not None
        assert len(artifact.checksum_sha256) == 64
        assert f"runs\\run_p2_doc\\document\\{filename}" in artifact.file_path or (
            f"runs/run_p2_doc/document/{filename}" in artifact.file_path
        )


def test_convert_docx_to_pdf_missing_binary_raises_actionable_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Missing LibreOffice binary raises LibreOfficeNotFoundError with installation guidance."""
    dummy_docx = tmp_path / "sample.docx"
    dummy_docx.write_bytes(b"placeholder")
    monkeypatch.setattr("app.tools.document_builder.find_libreoffice_binary", lambda: None)

    with pytest.raises(LibreOfficeNotFoundError, match="LibreOffice"):
        convert_docx_to_pdf(dummy_docx)


def test_finance_builder_real_xlsx_formulas_and_norm_highlighting(tmp_path: Path) -> None:
    """openpyxl writes real Excel formulas (=D{row}*E{row}, =SUM(...)) and flags norm violations."""
    brief = _sample_brief_vi()
    out_xlsx = tmp_path / "DuToan_VN.xlsx"

    items = [
        BudgetLineItem(
            item_name="Thuê hội trường & âm thanh ánh sáng",
            unit="buổi",
            quantity=1,
            unit_price_vnd=6_000_000,
            rule_id="SYN_DM_01",
        ),
        BudgetLineItem(
            item_name="Thù lao báo cáo viên chính",
            unit="buổi",
            quantity=2,
            unit_price_vnd=2_500_000,
            rule_id="SYN_DM_02",
        ),
        BudgetLineItem(
            item_name="Giải khát giữa giờ (cố tình vượt đơn giá định mức 50.000)",
            unit="suất",
            quantity=50,
            unit_price_vnd=75_000,
            rule_id="SYN_DM_04",
        ),
    ]

    report = build_budget_xlsx(brief, items, out_xlsx)
    assert out_xlsx.is_file()
    assert report.total_estimated_vnd == 14_750_000.0
    assert report.exceeds_total_budget is False
    assert report.norm_violation_count == 1
    assert report.sum_formula == "=SUM(F10:F12)"

    # Re-open workbook and verify real formulas, print layout, hidden _META, and clean notes
    wb = load_workbook(str(out_xlsx), data_only=False)
    ws = wb["DuToan"]
    assert ws["C4"].value == "15/05/2026"
    assert "SYNTHETIC_DEV" not in str(ws["A1"].value)
    assert "SYNTHETIC_DEV" not in str(ws["J10"].value)
    assert wb["_META"].sheet_state == "hidden"
    assert ws.page_setup.orientation == ws.ORIENTATION_LANDSCAPE
    assert ws.sheet_properties.pageSetUpPr.fitToPage is True
    assert ws.page_setup.fitToWidth == 1
    assert ws.page_setup.fitToHeight == 0
    merged_ranges = {str(rng) for rng in ws.merged_cells.ranges}
    assert {"A2:B2", "C2:J2", "A7:B7", "C7:J7"}.issubset(merged_ranges)
    assert ws["F10"].value == "=D10*E10"
    assert ws["F11"].value == "=D11*E11"
    assert ws["F12"].value == "=D12*E12"
    assert ws["F13"].value == "=SUM(F10:F12)"
    assert ws["I12"].fill.start_color.rgb.endswith("FEE2E2")


@pytest.mark.asyncio
async def test_design_renderer_real_playwright_png_and_pdf(tmp_path: Path) -> None:
    """Playwright renders Poster_VN.html to valid PNG (1080x1350) and PDF with crisp Vietnamese."""
    brief = _sample_brief_vi()
    opts = PosterRenderOptions(
        subtitle="Kết nối học thuật — Ứng dụng AI tạo sinh & kiểm chứng đa tác tử",
        highlights=[
            "Báo cáo chuyên đề từ chuyên gia AI và giảng viên đầu ngành",
            "Trình diễn thực tế hệ thống ResearchOffice AI đa phòng ban",
            "Cấp giấy chứng nhận tham dự cho đại biểu và sinh viên",
        ],
        width=1080,
        height=1350,
    )

    result = await render_poster_assets(brief, tmp_path, filename_prefix="Poster_VN", options=opts)
    png_file = Path(result.png_path)
    pdf_file = Path(result.pdf_path or "")
    html_file = Path(result.html_path)

    assert png_file.is_file()
    assert png_file.stat().st_size > 10_000
    assert png_file.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"

    assert pdf_file.is_file()
    assert pdf_file.stat().st_size > 5_000
    assert pdf_file.read_bytes()[:5] == b"%PDF-"

    html_content = html_file.read_text(encoding="utf-8")
    assert brief.title in html_content
    assert "15/05/2026" in html_content
    assert brief.location in html_content
    assert "Biểu mẫu phát triển SYNTHETIC_DEV" not in html_content
    assert 'content="SYNTHETIC_DEV"' in html_content
    assert json.dumps(brief.title, ensure_ascii=False) in html_content


@pytest.mark.asyncio
async def test_template_repository_seed_and_search() -> None:
    """TemplateRepository seeds and retrieves templates via metadata + keyword + vector search."""
    # On Windows, psycopg async requires SelectorEventLoop; allow_fallback ensures safe unit test
    repo = TemplateRepository(
        database_url=(
            "postgresql+psycopg://invalid:invalid@127.0.0.1:59999/none"
            if sys.platform == "win32"
            else None
        ),
        allow_fallback=True,
    )
    await repo.initialize()
    try:
        seeded = await repo.seed_default_templates()
        assert len(seeded) == 5

        vi_doc = await repo.search(
            department_id=AgentId.DOCUMENT,
            language=Language.VI,
            query="kế hoạch hội thảo khoa học",
            top_k=1,
        )
        assert len(vi_doc) == 1
        assert vi_doc[0].template_id == "tpl_kehoach_vn_v1"

        en_fin = await repo.search(
            department_id=AgentId.FINANCE,
            language=Language.EN,
            query="research budget estimate excel",
            top_k=1,
        )
        assert len(en_fin) == 1
        assert en_fin[0].template_id == "tpl_budget_en_v1"

        design_res = await repo.search(
            department_id=AgentId.DESIGN,
            query="poster sự kiện",
            top_k=1,
        )
        assert len(design_res) == 1
        assert design_res[0].template_id == "tpl_poster_vn_v1"
    finally:
        await repo.close()


def _is_postgres_port_open(host: str = "127.0.0.1", port: int = 5432) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


def test_template_repository_real_postgres_pgvector() -> None:
    """Real PostgreSQL + pgvector test (no fallback): create table, upsert 2 records, query."""
    if not _is_postgres_port_open():
        pytest.skip(
            "PostgreSQL + pgvector container not running on localhost:5432. "
            "Start Docker Desktop and run `docker compose up -d` to execute this live DB test."
        )

    async def _run_live_pgvector() -> None:
        repo = TemplateRepository(allow_fallback=False)
        connected = await repo.initialize()
        assert connected is True
        assert repo.using_fallback is False
        try:
            rec_doc = TemplateRecord(
                template_id="test_pgvec_doc_v1",
                version="1.0.0",
                language=Language.VI,
                department_id=AgentId.DOCUMENT,
                file_path="app/templates/KeHoach_VN.docx",
                schema_fields=["event_name", "event_date"],
                title="Kế hoạch hội thảo khoa học",
                keywords=["kế hoạch", "hội thảo", "nckh"],
            )
            rec_fin = TemplateRecord(
                template_id="test_pgvec_fin_v1",
                version="1.0.0",
                language=Language.VI,
                department_id=AgentId.FINANCE,
                file_path="app/templates/DuToan_VN.xlsx",
                schema_fields=["budget_vnd", "line_items"],
                title="Dự toán kinh phí tài chính",
                keywords=["dự toán", "kinh phí", "định mức"],
            )
            await repo.upsert(rec_doc)
            await repo.upsert(rec_fin)

            hits = await repo.search(query="dự toán kinh phí định mức", top_k=2)
            assert len(hits) >= 1
            assert hits[0].template_id == "test_pgvec_fin_v1"
        finally:
            await repo.close()

    if sys.platform == "win32":
        loop = asyncio.SelectorEventLoop()
        try:
            loop.run_until_complete(_run_live_pgvector())
        finally:
            loop.close()
    else:
        asyncio.run(_run_live_pgvector())
