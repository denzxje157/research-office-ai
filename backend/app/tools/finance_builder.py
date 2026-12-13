"""Deterministic Excel (.xlsx) budget builder using openpyxl with real Excel formulas."""

from __future__ import annotations

import json
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Language
from app.schemas.event_brief import EventBrief
from app.tools.date_utils import format_event_date

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
DEFAULT_NORMS_PATH = TEMPLATES_DIR / "dinh_muc_chi.json"

DATA_START_ROW = 10


class SpendingNormRule(BaseModel):
    """Single spending norm rule loaded from dinh_muc_chi.json."""

    model_config = ConfigDict(extra="forbid")

    rule_id: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    unit: str = Field(..., min_length=1)
    max_unit_price_vnd: float = Field(..., gt=0)
    max_ratio_percent: float = Field(..., gt=0, le=100)
    citation_ref: str = Field(..., min_length=1)
    keywords: list[str] = Field(default_factory=list)


class SpendingNormsCatalog(BaseModel):
    """Collection of spending norm rules with provenance metadata."""

    model_config = ConfigDict(extra="forbid")

    template_origin: str = Field(..., min_length=1)
    schema_version: str = Field(..., min_length=1)
    currency: str = Field(default="VND", min_length=1)
    disclaimer: str = ""
    rules: list[SpendingNormRule] = Field(default_factory=list)

    def by_id(self) -> dict[str, SpendingNormRule]:
        """Return rule mapping keyed by rule_id."""
        return {rule.rule_id: rule for rule in self.rules}


class BudgetLineItem(BaseModel):
    """Input budget line item before deterministic Excel calculation."""

    model_config = ConfigDict(extra="forbid")

    item_name: str = Field(..., min_length=1)
    unit: str = Field(..., min_length=1)
    quantity: float = Field(..., gt=0)
    unit_price_vnd: float = Field(..., ge=0)
    rule_id: str | None = None
    source_id: str | None = None
    notes: str = ""


class BudgetLineAudit(BaseModel):
    """Deterministic arithmetic & norm-compliance audit for one Excel row."""

    model_config = ConfigDict(extra="forbid")

    row_index: int = Field(..., ge=1)
    item_name: str
    quantity: float
    unit_price_vnd: float
    computed_subtotal_vnd: float
    rule_id: str | None = None
    source_id: str | None = None
    max_unit_price_vnd: float | None = None
    max_ratio_percent: float | None = None
    actual_ratio_percent: float | None = None
    exceeds_unit_norm: bool = False
    exceeds_ratio_norm: bool = False
    missing_citation: bool = False
    status_label: str


class BudgetBuildReport(BaseModel):
    """Detailed deterministic arithmetic report returned after building DuToan.xlsx."""

    model_config = ConfigDict(extra="forbid")

    file_path: str
    total_estimated_vnd: float
    approved_budget_vnd: float | None
    budget_delta_vnd: float | None
    exceeds_total_budget: bool
    line_audits: list[BudgetLineAudit]
    norm_violation_count: int
    total_row_index: int
    sum_formula: str


def load_spending_norms(path: Path | str | None = None) -> SpendingNormsCatalog:
    """Load spending norm rules from JSON file."""
    norms_file = Path(path) if path is not None else DEFAULT_NORMS_PATH
    raw = json.loads(norms_file.read_text(encoding="utf-8"))
    return SpendingNormsCatalog.model_validate(raw)


def default_budget_template_path(language: Language) -> Path:
    """Resolve built-in synthetic Excel budget template path for the given language."""
    if language == Language.EN:
        return TEMPLATES_DIR / "Budget_EN.xlsx"
    return TEMPLATES_DIR / "DuToan_VN.xlsx"


def build_budget_xlsx(
    brief: EventBrief,
    items: list[BudgetLineItem],
    output_path: Path | str,
    *,
    template_path: Path | str | None = None,
    norms_path: Path | str | None = None,
) -> BudgetBuildReport:
    """Build Excel budget workbook with real formulas (=D{row}*E{row}, =SUM(...)) & norm audit."""
    if not items:
        raise ValueError("Budget must contain at least one BudgetLineItem.")

    tpl_path = Path(template_path) if template_path is not None else default_budget_template_path(
        brief.language
    )
    if not tpl_path.is_file():
        raise FileNotFoundError(f"Excel template not found: {tpl_path}")

    norms = load_spending_norms(norms_path)
    rules_by_id = norms.by_id()

    out_path = Path(output_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    wb = load_workbook(str(tpl_path))
    is_vi = brief.language == Language.VI
    ws = wb["DuToan"] if "DuToan" in wb.sheetnames else wb.active

    # Populate EventBrief header block (Single Source of Truth)
    ws["C2"] = brief.organization_unit
    ws["C3"] = brief.title
    ws["C4"] = format_event_date(brief.event_date, brief.language)
    ws["C5"] = brief.event_time or ("Chưa xác định" if is_vi else "TBD")
    ws["C6"] = brief.location or ("Chưa xác định" if is_vi else "TBD")
    ws["C7"] = brief.budget_vnd if brief.budget_vnd is not None else 0.0
    ws["C7"].number_format = "#,##0"

    thin_side = Side(style="thin", color="BFBFBF")
    border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    normal_font = Font(name="Calibri", size=11, color="111827")
    violation_font = Font(name="Calibri", size=11, bold=True, color="991B1B")
    violation_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    ok_font = Font(name="Calibri", size=11, color="166534")
    total_font = Font(name="Calibri", size=12, bold=True, color="003366")
    total_fill = PatternFill(start_color="E0ECF8", end_color="E0ECF8", fill_type="solid")

    total_estimated = sum(round(item.quantity * item.unit_price_vnd, 2) for item in items)
    budget_base = (
        brief.budget_vnd
        if (brief.budget_vnd is not None and brief.budget_vnd > 0)
        else total_estimated
    )

    line_audits: list[BudgetLineAudit] = []
    norm_violation_count = 0

    for idx, item in enumerate(items):
        row = DATA_START_ROW + idx
        subtotal = round(item.quantity * item.unit_price_vnd, 2)
        rule = rules_by_id.get(item.rule_id) if item.rule_id else None
        citation_ref_id = item.rule_id or item.source_id or ""
        missing_citation = not bool(citation_ref_id.strip())

        exceeds_unit = rule is not None and item.unit_price_vnd > rule.max_unit_price_vnd
        actual_ratio = round((subtotal / budget_base) * 100.0, 2) if budget_base > 0 else 0.0
        exceeds_ratio = rule is not None and actual_ratio > rule.max_ratio_percent

        has_violation = exceeds_unit or exceeds_ratio
        if has_violation:
            norm_violation_count += 1

        if exceeds_unit and exceeds_ratio:
            status_label = "Vượt đơn giá & tỷ lệ" if is_vi else "Exceeds Unit & Ratio Norm"
        elif exceeds_unit:
            status_label = "Vượt định mức đơn giá" if is_vi else "Exceeds Unit Norm"
        elif exceeds_ratio:
            status_label = "Vượt tỷ lệ định mức" if is_vi else "Exceeds Ratio Norm"
        elif missing_citation:
            status_label = "Thiếu căn cứ" if is_vi else "Missing Citation"
        else:
            status_label = "Hợp lệ" if is_vi else "Compliant"

        clean_citation = ""
        if rule is not None:
            clean_citation = rule.citation_ref.removeprefix("SYNTHETIC_DEV:").strip()
        note_parts = [p for p in [item.notes.strip(), clean_citation] if p]
        combined_note = " | ".join(note_parts)

        ws.cell(row=row, column=1, value=idx + 1).alignment = Alignment(horizontal="center")
        ws.cell(row=row, column=2, value=item.item_name)
        ws.cell(row=row, column=3, value=item.unit).alignment = Alignment(horizontal="center")
        c_qty = ws.cell(row=row, column=4, value=item.quantity)
        c_qty.number_format = "#,##0.##"
        c_price = ws.cell(row=row, column=5, value=item.unit_price_vnd)
        c_price.number_format = "#,##0"

        # Mandatory real Excel formula: =D{row}*E{row}
        c_sub = ws.cell(row=row, column=6, value=f"=D{row}*E{row}")
        c_sub.number_format = "#,##0"

        ws.cell(row=row, column=7, value=citation_ref_id).alignment = Alignment(horizontal="center")
        c_max = ws.cell(
            row=row,
            column=8,
            value=rule.max_unit_price_vnd if rule is not None else "N/A",
        )
        if rule is not None:
            c_max.number_format = "#,##0"
        ws.cell(row=row, column=9, value=status_label).alignment = Alignment(horizontal="center")
        ws.cell(row=row, column=10, value=combined_note)

        for col in range(1, 11):
            cell = ws.cell(row=row, column=col)
            cell.border = border
            if has_violation:
                cell.fill = violation_fill
                cell.font = violation_font
            else:
                cell.font = ok_font if col == 9 and not missing_citation else normal_font

        line_audits.append(
            BudgetLineAudit(
                row_index=row,
                item_name=item.item_name,
                quantity=item.quantity,
                unit_price_vnd=item.unit_price_vnd,
                computed_subtotal_vnd=subtotal,
                rule_id=item.rule_id,
                source_id=item.source_id,
                max_unit_price_vnd=rule.max_unit_price_vnd if rule else None,
                max_ratio_percent=rule.max_ratio_percent if rule else None,
                actual_ratio_percent=actual_ratio,
                exceeds_unit_norm=exceeds_unit,
                exceeds_ratio_norm=exceeds_ratio,
                missing_citation=missing_citation,
                status_label=status_label,
            )
        )

    end_row = DATA_START_ROW + len(items) - 1
    total_row = end_row + 1
    sum_formula = f"=SUM(F{DATA_START_ROW}:F{end_row})"

    ws.cell(row=total_row, column=2, value="TỔNG CỘNG" if is_vi else "TOTAL")
    c_total = ws.cell(row=total_row, column=6, value=sum_formula)
    c_total.number_format = "#,##0"

    exceeds_total = brief.budget_vnd is not None and total_estimated > brief.budget_vnd
    budget_delta = (
        round(total_estimated - brief.budget_vnd, 2) if brief.budget_vnd is not None else None
    )

    if exceeds_total:
        ws.cell(
            row=total_row,
            column=9,
            value="Vượt tổng ngân sách" if is_vi else "Exceeds Total Budget",
        )
    else:
        ws.cell(
            row=total_row,
            column=9,
            value="Trong ngân sách" if is_vi else "Within Budget",
        )

    for col in range(1, 11):
        cell = ws.cell(row=total_row, column=col)
        cell.border = border
        cell.fill = violation_fill if exceeds_total else total_fill
        cell.font = violation_font if exceeds_total else total_font

    # Ensure landscape print fit-to-1-page-wide layout
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    # Update hidden _META sheet for deterministic reverse-parsing
    meta_ws = wb["_META"] if "_META" in wb.sheetnames else wb.create_sheet("_META")
    meta_ws.sheet_state = "hidden"
    meta_map = {
        "template_origin": "SYNTHETIC_DEV",
        "language": brief.language.value,
        "brief_hash": brief.brief_hash,
        "request_id": brief.request_id,
        "table_header_row": 9,
        "data_start_row": DATA_START_ROW,
        "data_end_row": end_row,
        "total_row_index": total_row,
        "computed_total_vnd": total_estimated,
    }
    meta_ws.delete_rows(1, meta_ws.max_row)
    meta_ws["A1"] = "key"
    meta_ws["B1"] = "value"
    for row_i, (k, v) in enumerate(meta_map.items(), start=2):
        meta_ws[f"A{row_i}"] = k
        meta_ws[f"B{row_i}"] = v

    wb.save(str(out_path))

    return BudgetBuildReport(
        file_path=str(out_path),
        total_estimated_vnd=total_estimated,
        approved_budget_vnd=brief.budget_vnd,
        budget_delta_vnd=budget_delta,
        exceeds_total_budget=exceeds_total,
        line_audits=line_audits,
        norm_violation_count=norm_violation_count,
        total_row_index=total_row,
        sum_formula=sum_formula,
    )
