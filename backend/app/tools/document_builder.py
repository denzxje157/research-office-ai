"""Deterministic Word (.docx) builder using docxtpl + python-docx and LibreOffice PDF export."""

from __future__ import annotations

import re
import shutil
import subprocess
from datetime import date, timedelta
from pathlib import Path

from docx import Document
from docxtpl import DocxTemplate
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Language
from app.schemas.event_brief import EventBrief
from app.tools.date_utils import (
    format_event_date,
    format_vietnamese_long_date,
    normalize_date_to_iso,
    replace_iso_dates_in_text,
)

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
_VN_DOC_NUM_RE = re.compile(r"^[0-9A-Za-z.\-]+/KH-[A-Za-z0-9\-]+$")


class LibreOfficeNotFoundError(RuntimeError):
    """Raised when LibreOffice (soffice) is not installed on the host machine."""


class ScheduleRow(BaseModel):
    """Single row in the implementation schedule table."""

    model_config = ConfigDict(extra="forbid")

    stt: int = Field(..., ge=1)
    timeline: str = Field(..., min_length=1)
    task: str = Field(..., min_length=1)
    owner: str = Field(..., min_length=1)
    deliverable: str = Field(..., min_length=1)


class DocumentNarrative(BaseModel):
    """Narrative/creative sections of an administrative plan (never overrides EventBrief facts)."""

    model_config = ConfigDict(extra="forbid")

    document_number: str = Field(default="01/KH-BTC", min_length=1)
    issue_location: str = Field(default="Đồng Nai", min_length=1)
    issue_date: str = Field(default="ngày 01 tháng 01 năm 2026", min_length=1)
    objectives: list[str] = Field(default_factory=list)
    contents: list[str] = Field(default_factory=list)
    schedule: list[ScheduleRow] = Field(default_factory=list)
    budget_note: str = Field(
        default="Kinh phí được lập theo bảng dự toán chi tiết đính kèm và đối chiếu định mức."
    )
    implementation_notes: str = Field(
        default="Các đơn vị liên quan căn cứ kế hoạch chủ động phối hợp triển khai đúng tiến độ."
    )


def format_vnd(amount: float | None, language: Language = Language.VI) -> str:
    """Format VND currency deterministically without floating-point artifacts."""
    if amount is None:
        return "Chưa xác định" if language == Language.VI else "TBD"
    rounded = round(amount)
    if language == Language.VI:
        return f"{rounded:,}".replace(",", ".") + " VNĐ"
    return f"{rounded:,} VND"


def normalize_vn_document_number(raw: str, language: Language = Language.VI) -> str:
    """Enforce Vietnamese administrative document numbering (e.g. '.../KH-BTC'), forbidding '_'."""
    cleaned = raw.strip()
    if language != Language.VI:
        return cleaned.replace("_", "-") if cleaned else "01/PLAN"
    if cleaned and "_" not in cleaned and _VN_DOC_NUM_RE.match(cleaned):
        return cleaned
    digits = re.findall(r"\d+", cleaned)
    seq = digits[-1].lstrip("0") or "01" if digits else "..."
    if len(seq) == 1 and seq.isdigit():
        seq = f"0{seq}"
    return f"{seq}/KH-BTC"


def normalize_issue_location(raw: str, organization_unit: str, language: Language) -> str:
    """Ensure issue_location is a geographic locality (e.g. 'Đồng Nai'), not the org name."""
    cleaned = raw.strip()
    if language != Language.VI:
        return cleaned or "Dong Nai"
    lowered = cleaned.lower()
    org_lower = organization_unit.lower()
    if (
        not cleaned
        or lowered == org_lower
        or "trường" in lowered
        or "đại học" in lowered
        or "university" in lowered
    ):
        return "Đồng Nai"
    return cleaned


def normalize_issue_date(
    raw_issue_date: str | None,
    event_date: str | None,
    language: Language,
    *,
    lead_days: int = 10,
) -> str:
    """Ensure plan issue date precedes event_date (defaults to 10 days prior if on/after event)."""
    issue_iso = normalize_date_to_iso(raw_issue_date)
    event_iso = normalize_date_to_iso(event_date)

    if event_iso is not None:
        event_dt = date.fromisoformat(event_iso)
        if issue_iso is None or date.fromisoformat(issue_iso) >= event_dt:
            adjusted = (event_dt - timedelta(days=lead_days)).isoformat()
            return (
                format_vietnamese_long_date(adjusted)
                if language == Language.VI
                else adjusted
            )

    if language == Language.VI:
        return format_vietnamese_long_date(raw_issue_date)
    return (raw_issue_date or "").strip() or "TBD"


def default_plan_template_path(language: Language) -> Path:
    """Resolve built-in synthetic Word plan template path for the given language."""
    if language == Language.EN:
        return TEMPLATES_DIR / "Plan_EN.docx"
    return TEMPLATES_DIR / "KeHoach_VN.docx"


def build_plan_docx(
    brief: EventBrief,
    narrative: DocumentNarrative,
    output_path: Path | str,
    *,
    template_path: Path | str | None = None,
) -> Path:
    """Render a .docx plan using docxtpl with canonical facts bound strictly from EventBrief."""
    tpl_path = Path(template_path) if template_path is not None else default_plan_template_path(
        brief.language
    )
    if not tpl_path.is_file():
        raise FileNotFoundError(f"Word template not found: {tpl_path}")

    out_path = Path(output_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    tbd_label = "Chưa xác định" if brief.language == Language.VI else "TBD"
    clean_doc_num = normalize_vn_document_number(narrative.document_number, brief.language)
    clean_issue_loc = normalize_issue_location(
        narrative.issue_location, brief.organization_unit, brief.language
    )
    clean_issue_date = normalize_issue_date(
        narrative.issue_date, brief.event_date, brief.language
    )
    clean_schedule = [
        {
            **row.model_dump(),
            "timeline": replace_iso_dates_in_text(row.timeline, brief.language),
        }
        for row in narrative.schedule
    ]

    # Canonical EventBrief facts are always injected directly and cannot be overridden by narrative.
    context = {
        "event_name": brief.title,
        "organization_unit": brief.organization_unit,
        "event_date": format_event_date(brief.event_date, brief.language),
        "event_time": brief.event_time or tbd_label,
        "location": brief.location or tbd_label,
        "attendee_count": (
            str(brief.attendee_count) if brief.attendee_count is not None else tbd_label
        ),
        "total_budget": format_vnd(brief.budget_vnd, brief.language),
        "brief_hash": brief.brief_hash,
        "document_number": clean_doc_num,
        "issue_location": clean_issue_loc,
        "issue_date": clean_issue_date,
        "objectives": [
            replace_iso_dates_in_text(x, brief.language)
            for x in (
                narrative.objectives or ["Đảm bảo tổ chức sự kiện đúng mục tiêu học thuật."]
            )
        ],
        "contents": [
            replace_iso_dates_in_text(x, brief.language)
            for x in (
                narrative.contents or ["Triển khai các phiên báo cáo và thảo luận chuyên môn."]
            )
        ],
        "schedule": clean_schedule,
        "budget_note": replace_iso_dates_in_text(narrative.budget_note, brief.language),
        "implementation_notes": replace_iso_dates_in_text(
            narrative.implementation_notes, brief.language
        ),
    }

    tpl = DocxTemplate(str(tpl_path))
    tpl.render(context)
    tpl.save(str(out_path))

    # Post-check with python-docx and stamp deterministic traceability metadata
    rendered = Document(str(out_path))
    rendered.core_properties.title = brief.title
    rendered.core_properties.category = "SYNTHETIC_DEV"
    rendered.core_properties.comments = (
        f"template_origin=SYNTHETIC_DEV; brief_hash={brief.brief_hash}; "
        f"request_id={brief.request_id}"
    )
    rendered.save(str(out_path))
    return out_path


def find_libreoffice_binary() -> str | None:
    """Locate LibreOffice (soffice) binary on PATH or common Windows install locations."""
    for candidate in ("soffice", "libreoffice"):
        found = shutil.which(candidate)
        if found:
            return found

    windows_candidates = [
        Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
        Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"),
    ]
    for path in windows_candidates:
        if path.is_file():
            return str(path)
    return None


def convert_docx_to_pdf(
    docx_path: Path | str,
    output_dir: Path | str | None = None,
    *,
    timeout_seconds: int = 60,
) -> Path:
    """Convert a .docx file to .pdf via headless LibreOffice with clear missing-binary guidance."""
    src_path = Path(docx_path).resolve()
    if not src_path.is_file():
        raise FileNotFoundError(f"Source DOCX not found: {src_path}")

    soffice = find_libreoffice_binary()
    if soffice is None:
        raise LibreOfficeNotFoundError(
            "LibreOffice ('soffice') is not installed or not on PATH. "
            "Install LibreOffice (e.g., `winget install TheDocumentFoundation.LibreOffice` "
            "on Windows or `apt install libreoffice` on Linux) to enable DOCX-to-PDF conversion."
        )

    out_dir = Path(output_dir).resolve() if output_dir is not None else src_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    proc = subprocess.run(
        [
            soffice,
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(out_dir),
            str(src_path),
        ],
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"LibreOffice failed to convert '{src_path}' to PDF (exit {proc.returncode}): "
            f"{proc.stderr.strip() or proc.stdout.strip()}"
        )

    pdf_path = out_dir / f"{src_path.stem}.pdf"
    if not pdf_path.is_file():
        raise RuntimeError(f"LibreOffice exited 0 but expected PDF was not created: {pdf_path}")
    return pdf_path
