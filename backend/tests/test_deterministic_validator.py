"""Real integration tests for Layer 1 DeterministicValidator (0 LLM tokens)."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document
from openpyxl import load_workbook

from app.schemas.common import AgentId, Language, TaskType
from app.schemas.event_brief import EventBrief, SourceCitation
from app.storage.artifact_storage import ArtifactStorage
from app.tools.date_utils import dates_match, normalize_date_to_iso, text_contains_date
from app.tools.design_renderer import PosterRenderOptions, render_poster_assets
from app.tools.document_builder import DocumentNarrative, ScheduleRow, build_plan_docx
from app.tools.finance_builder import BudgetLineItem, build_budget_xlsx
from app.validators.deterministic import DeterministicValidator


def _canonical_brief() -> EventBrief:
    return EventBrief(
        request_id="req_val_01",
        task_type=TaskType.FULL_EVENT,
        language=Language.VI,
        title="Hội thảo Khoa học Ứng dụng AI trong Quản trị Đại học 2026",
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
                title="Đề xuất tổ chức hội thảo",
                reference="user_prompt:req_val_01",
            )
        ],
    )


def _compliant_items() -> list[BudgetLineItem]:
    # Total = 6M + 5M + 4.8M + 3.6M + 3M + 2M = 24,400,000 <= 25,000,000
    # All unit prices & ratios strictly within dinh_muc_chi.json
    return [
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
            item_name="In ấn tài liệu và kỷ yếu hội thảo",
            unit="bộ",
            quantity=120,
            unit_price_vnd=40_000,
            rule_id="SYN_DM_03",
        ),
        BudgetLineItem(
            item_name="Giải khát giữa giờ (Tea-break)",
            unit="suất",
            quantity=120,
            unit_price_vnd=30_000,
            rule_id="SYN_DM_04",
        ),
        BudgetLineItem(
            item_name="Thiết kế backdrop, poster và truyền thông",
            unit="gói",
            quantity=1,
            unit_price_vnd=3_000_000,
            rule_id="SYN_DM_05",
        ),
        BudgetLineItem(
            item_name="Văn phòng phẩm, thẻ đeo & hậu cần",
            unit="gói",
            quantity=1,
            unit_price_vnd=2_000_000,
            rule_id="SYN_DM_06",
        ),
    ]


@pytest.mark.asyncio
async def test_deterministic_validator_passes_clean_real_artifacts(tmp_path: Path) -> None:
    """Valid .docx, .xlsx, and .png/.html artifacts produce 0 CRITICAL issues (PASS)."""
    brief = _canonical_brief()
    storage = ArtifactStorage(base_dir=tmp_path / "storage")
    run_id = "run_clean_01"

    # 1. Build clean DOCX
    docx_path = storage.prepare_path(run_id, AgentId.DOCUMENT, "KeHoach_VN.docx")
    build_plan_docx(
        brief,
        DocumentNarrative(
            objectives=["Thúc đẩy nghiên cứu ứng dụng AI trong quản trị đại học."],
            contents=["Phiên toàn thể và thảo luận bàn tròn."],
            schedule=[
                ScheduleRow(
                    stt=1,
                    timeline="15/05/2026",
                    task="Tổ chức hội thảo",
                    owner="Ban Tổ chức",
                    deliverable="Kỷ yếu hội thảo",
                )
            ],
        ),
        docx_path,
    )
    art_doc = storage.register_artifact(
        run_id=run_id,
        producer_agent=AgentId.DOCUMENT,
        artifact_type="docx",
        file_path=docx_path,
        brief_hash=brief.brief_hash,
        template_id="tpl_kehoach_vn_v1",
    )

    # 2. Build clean XLSX
    xlsx_path = storage.prepare_path(run_id, AgentId.FINANCE, "DuToan_VN.xlsx")
    build_budget_xlsx(brief, _compliant_items(), xlsx_path)
    art_fin = storage.register_artifact(
        run_id=run_id,
        producer_agent=AgentId.FINANCE,
        artifact_type="xlsx",
        file_path=xlsx_path,
        brief_hash=brief.brief_hash,
        template_id="tpl_dutoan_vn_v1",
    )

    # 3. Build clean Poster PNG + HTML
    design_dir = storage.department_dir(run_id, AgentId.DESIGN)
    poster_res = await render_poster_assets(
        brief,
        design_dir,
        filename_prefix="Poster_VN",
        options=PosterRenderOptions(subtitle="Chuyển đổi số giáo dục đại học"),
    )
    art_des = storage.register_artifact(
        run_id=run_id,
        producer_agent=AgentId.DESIGN,
        artifact_type="png",
        file_path=poster_res.png_path,
        brief_hash=brief.brief_hash,
        template_id="tpl_poster_vn_v1",
        metadata={"html_path": poster_res.html_path, **poster_res.metadata},
    )

    validator = DeterministicValidator()
    report = validator.validate_artifacts(
        run_id=run_id,
        brief=brief,
        artifacts=[art_doc, art_fin, art_des],
    )

    assert report.status == "PASS"
    assert len(report.critical_issues) == 0
    assert len(report.checked_artifacts) == 3


def test_deterministic_validator_catches_tampered_docx_date(tmp_path: Path) -> None:
    """Deliberately tampering with event_date in .docx is caught with exact error_signature."""
    brief = _canonical_brief()
    docx_path = tmp_path / "KeHoach_Tampered.docx"
    build_plan_docx(brief, DocumentNarrative(), docx_path)

    # Tamper with event_date in the generated Word document (VN displays DD/MM/YYYY)
    doc = Document(str(docx_path))
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if "15/05/2026" in cell.text:
                    cell.text = cell.text.replace("15/05/2026", "20/06/2026")
    doc.save(str(docx_path))

    validator = DeterministicValidator()
    issues = validator.validate_docx(docx_path, brief)

    signatures = {issue.error_signature for issue in issues}
    assert "document:event_date:BRIEF_MISMATCH" in signatures
    date_issue = next(
        i for i in issues if i.error_signature == "document:event_date:BRIEF_MISMATCH"
    )
    assert date_issue.source_layer == "PYTHON_DETERMINISTIC"
    assert date_issue.severity == "CRITICAL"
    assert date_issue.expected == "2026-05-15"
    assert date_issue.instruction


def test_deterministic_validator_catches_finance_overrun_norm_and_formula_tampering(
    tmp_path: Path,
) -> None:
    """Deliberate budget overrun, unit norm violation, missing citation, and broken formulas."""
    brief = _canonical_brief()
    xlsx_path = tmp_path / "DuToan_Tampered.xlsx"

    bad_items = [
        # Row 10: unit price 95,000 > SYN_DM_04 max 50,000 (unit norm violation + ratio violation)
        BudgetLineItem(
            item_name="Giải khát giữa giờ cao cấp",
            unit="suất",
            quantity=120,
            unit_price_vnd=95_000,
            rule_id="SYN_DM_04",
        ),
        # Row 11: valid unit price but pushes total > 25,000,000
        BudgetLineItem(
            item_name="Thuê hội trường nhiều phiên",
            unit="buổi",
            quantity=2,
            unit_price_vnd=8_000_000,
            rule_id="SYN_DM_01",
        ),
        # Row 12: missing rule_id / source_id
        BudgetLineItem(
            item_name="Chi phí phát sinh không có căn cứ",
            unit="gói",
            quantity=1,
            unit_price_vnd=2_000_000,
            rule_id=None,
            source_id=None,
        ),
    ]
    build_budget_xlsx(brief, bad_items, xlsx_path)

    # Also tamper with formulas: hardcode F10 and F13 instead of =D10*E10 and =SUM(F10:F12)
    wb = load_workbook(str(xlsx_path))
    ws = wb["DuToan"]
    ws["F10"] = 11_400_000
    ws["F13"] = 29_400_000
    wb.save(str(xlsx_path))

    validator = DeterministicValidator()
    issues = validator.validate_xlsx(xlsx_path, brief)
    signatures = {issue.error_signature for issue in issues}

    assert "finance:row_10.subtotal_formula:MISSING_ROW_FORMULA" in signatures
    assert "finance:row_10.unit_price:EXCEEDS_UNIT_NORM" in signatures
    assert "finance:row_12.source_id:INVALID_OR_MISSING_CITATION" in signatures
    assert "finance:total_formula:MISSING_SUM_FORMULA" in signatures
    assert "finance:total_budget:EXCEEDS_EVENT_BRIEF_BUDGET" in signatures
    for issue in issues:
        assert issue.source_layer == "PYTHON_DETERMINISTIC"
        assert issue.severity == "CRITICAL"
        assert issue.instruction


@pytest.mark.asyncio
async def test_deterministic_validator_catches_tampered_poster_and_corrupt_png(
    tmp_path: Path,
) -> None:
    """Tampered poster HTML date and corrupt PNG file are caught deterministically."""
    brief = _canonical_brief()
    res = await render_poster_assets(brief, tmp_path, filename_prefix="Poster_Bad")

    # Tamper HTML date (VN displays DD/MM/YYYY)
    html_file = Path(res.html_path)
    html_file.write_text(
        html_file.read_text(encoding="utf-8")
        .replace("15/05/2026", "01/09/2026")
        .replace("2026-05-15", "2026-09-01"),
        encoding="utf-8",
    )
    # Corrupt PNG bytes
    png_file = Path(res.png_path)
    png_file.write_bytes(b"NOT_A_PNG_FILE")

    validator = DeterministicValidator()
    issues = validator.validate_poster(
        brief=brief,
        html_path=html_file,
        png_path=png_file,
    )
    signatures = {issue.error_signature for issue in issues}
    assert "design:event_date:BRIEF_MISMATCH" in signatures
    assert "design:poster_png:INVALID_PNG_HEADER" in signatures


def test_canonical_date_normalizer_supports_iso_dmy_and_vn_long_form() -> None:
    """Canonical date normalizer matches ISO, DD/MM/YYYY, and 'ngày DD tháng MM năm YYYY'."""
    assert normalize_date_to_iso("2026-05-15") == "2026-05-15"
    assert normalize_date_to_iso("15/05/2026") == "2026-05-15"
    assert normalize_date_to_iso("ngày 15 tháng 05 năm 2026") == "2026-05-15"
    assert normalize_date_to_iso("Ngày 5 tháng 5 năm 2026") == "2026-05-05"

    assert dates_match("15/05/2026", "2026-05-15") is True
    assert dates_match("ngày 15 tháng 5 năm 2026", "2026-05-15") is True
    assert dates_match("20/06/2026", "2026-05-15") is False

    assert text_contains_date("Thời gian: ngày 15 tháng 05 năm 2026 tại A301", "2026-05-15")
    assert text_contains_date("Ngày tổ chức: 15/05/2026", "2026-05-15")
    assert not text_contains_date("Ngày tổ chức: 20/06/2026", "2026-05-15")
