"""Layer 1 Deterministic Python Validator (0 LLM tokens).

Reverse-parses generated .docx, .xlsx, and Poster HTML/PNG artifacts and audits them
against the canonical EventBrief (Single Source of Truth) and dinh_muc_chi.json.
"""

from __future__ import annotations

import json
import re
import uuid
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from docx import Document
from openpyxl import load_workbook

from app.schemas.artifact import DepartmentArtifact
from app.schemas.common import AgentId, Language
from app.schemas.event_brief import EventBrief
from app.schemas.review import ReviewIssue, ReviewReport
from app.tools.date_utils import dates_match, find_raw_iso_dates, text_contains_date
from app.tools.document_builder import format_vnd
from app.tools.finance_builder import (
    DATA_START_ROW,
    SpendingNormsCatalog,
    load_spending_norms,
)

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_UNRESOLVED_TEMPLATE_RE = re.compile(r"\{\{.*?\}\}|\{%.*?%\}")
_DOC_NUMBER_LINE_RE = re.compile(r"Số\s*:\s*([^\n]+)", flags=re.IGNORECASE)


class _PosterHTMLParser(HTMLParser):
    """Lightweight stdlib HTML parser extracting data-field values and #poster-metadata JSON."""

    def __init__(self) -> None:
        super().__init__()
        self.fields: dict[str, str] = {}
        self.metadata_raw: str = ""
        self._active_field: str | None = None
        self._in_metadata_script: bool = False
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "script" and attr_map.get("id") == "poster-metadata":
            self._in_metadata_script = True
            self._buf = []
        elif "data-field" in attr_map and attr_map["data-field"]:
            self._active_field = attr_map["data-field"]
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._in_metadata_script or self._active_field is not None:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._in_metadata_script:
            self.metadata_raw = "".join(self._buf).strip()
            self._in_metadata_script = False
            self._buf = []
        elif self._active_field is not None:
            self.fields[self._active_field] = "".join(self._buf).strip()
            self._active_field = None
            self._buf = []


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _extract_docx_text(docx_path: Path) -> str:
    doc = Document(str(docx_path))
    chunks: list[str] = []
    for para in doc.paragraphs:
        if para.text:
            chunks.append(para.text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text:
                    chunks.append(cell.text)
    return "\n".join(chunks)


def _critical_issue(
    *,
    target_agent: AgentId,
    field: str,
    rule_code: str,
    expected: str | None,
    actual: str | None,
    message: str,
    instruction: str,
) -> ReviewIssue:
    return ReviewIssue(
        severity="CRITICAL",
        source_layer="PYTHON_DETERMINISTIC",
        target_agent=target_agent,
        field=field,
        rule_code=rule_code,
        expected=expected,
        actual=actual,
        message=message,
        instruction=instruction,
    )


class DeterministicValidator:
    """Layer 1 zero-token Python validator for Word, Excel, and Poster outputs."""

    def __init__(self, norms_path: Path | str | None = None) -> None:
        self.norms: SpendingNormsCatalog = load_spending_norms(norms_path)
        self._rules_by_id = self.norms.by_id()

    def validate_docx(self, docx_path: Path | str, brief: EventBrief) -> list[ReviewIssue]:
        """Reverse-parse a .docx file and verify all canonical EventBrief fields match."""
        path = Path(docx_path)
        issues: list[ReviewIssue] = []

        if not path.is_file():
            return [
                _critical_issue(
                    target_agent=AgentId.DOCUMENT,
                    field="file",
                    rule_code="FILE_NOT_FOUND",
                    expected=str(path),
                    actual="missing",
                    message=f"DOCX artifact not found at '{path}'.",
                    instruction=(
                        "Regenerate the .docx plan artifact using "
                        "document_builder.build_plan_docx()."
                    ),
                )
            ]

        full_text = _extract_docx_text(path)
        normalized_full = _normalize_text(full_text)

        # Check for unresolved Jinja2 placeholders
        unresolved = _UNRESOLVED_TEMPLATE_RE.findall(full_text)
        if unresolved:
            issues.append(
                _critical_issue(
                    target_agent=AgentId.DOCUMENT,
                    field="template_placeholders",
                    rule_code="UNRESOLVED_PLACEHOLDER",
                    expected="0 unresolved Jinja2 tags",
                    actual=", ".join(sorted(set(unresolved))),
                    message=f"DOCX contains unresolved template placeholders: {unresolved}.",
                    instruction=(
                        "Ensure all template variables are supplied when rendering with docxtpl."
                    ),
                )
            )

        # Rule 3C.1: Forbid underscore technical codes in Vietnamese document_number (Số: ...)
        for match in _DOC_NUMBER_LINE_RE.finditer(full_text):
            doc_num_val = match.group(1).strip()
            if "_" in doc_num_val:
                issues.append(
                    _critical_issue(
                        target_agent=AgentId.DOCUMENT,
                        field="document_number",
                        rule_code="TECHNICAL_CODE_FORBIDDEN",
                        expected="Vietnamese administrative format without '_' (e.g. 01/KH-BTC)",
                        actual=doc_num_val,
                        message=(
                            f"DOCX document_number '{doc_num_val}' contains forbidden "
                            "underscore technical code."
                        ),
                        instruction=(
                            "Format document_number as standard Vietnamese administrative "
                            "numbering (e.g. '01/KH-BTC') without underscores."
                        ),
                    )
                )

        # Rule 3C.2: Forbid raw ISO YYYY-MM-DD dates on visible Vietnamese DOCX text / schedule
        if brief.language == Language.VI:
            raw_isos = sorted(set(find_raw_iso_dates(full_text)))
            if raw_isos:
                issues.append(
                    _critical_issue(
                        target_agent=AgentId.DOCUMENT,
                        field="date_format",
                        rule_code="RAW_ISO_DATE_IN_VI_DOC",
                        expected="Vietnamese DD/MM/YYYY or 'ngày DD tháng MM năm YYYY'",
                        actual=", ".join(raw_isos),
                        message=(
                            f"Vietnamese DOCX '{path.name}' contains raw ISO date(s): {raw_isos}."
                        ),
                        instruction=(
                            "Format all visible dates in Vietnamese documents and schedule "
                            "tables as DD/MM/YYYY."
                        ),
                    )
                )

        required_checks: list[tuple[str, str | None, str]] = [
            ("event_name", brief.title, "BRIEF_MISMATCH"),
            ("event_date", brief.event_date, "BRIEF_MISMATCH"),
            ("event_time", brief.event_time, "BRIEF_MISMATCH"),
            ("location", brief.location, "BRIEF_MISMATCH"),
        ]
        if brief.budget_vnd is not None:
            required_checks.append(
                ("total_budget", format_vnd(brief.budget_vnd, brief.language), "BRIEF_MISMATCH")
            )

        for field_name, expected_val, rule_code in required_checks:
            if not expected_val:
                continue
            matched = (
                text_contains_date(full_text, expected_val)
                if field_name == "event_date"
                else _normalize_text(expected_val) in normalized_full
            )
            if not matched:
                issues.append(
                    _critical_issue(
                        target_agent=AgentId.DOCUMENT,
                        field=field_name,
                        rule_code=rule_code,
                        expected=expected_val,
                        actual="not found in DOCX content",
                        message=(
                            f"DOCX '{path.name}' does not contain canonical "
                            f"EventBrief.{field_name} value '{expected_val}'."
                        ),
                        instruction=(
                            f"Bind '{field_name}' directly from EventBrief ('{expected_val}') "
                            "and re-render the DOCX file."
                        ),
                    )
                )

        return issues

    def validate_xlsx(self, xlsx_path: Path | str, brief: EventBrief) -> list[ReviewIssue]:
        """Reverse-parse Excel workbook and verify formulas, math, norms, and citations."""
        path = Path(xlsx_path)
        issues: list[ReviewIssue] = []

        if not path.is_file():
            return [
                _critical_issue(
                    target_agent=AgentId.FINANCE,
                    field="file",
                    rule_code="FILE_NOT_FOUND",
                    expected=str(path),
                    actual="missing",
                    message=f"XLSX artifact not found at '{path}'.",
                    instruction=(
                        "Regenerate the budget workbook using "
                        "finance_builder.build_budget_xlsx()."
                    ),
                )
            ]

        wb = load_workbook(str(path), data_only=False)
        ws = wb["DuToan"] if "DuToan" in wb.sheetnames else wb.active

        # 1. Verify EventBrief header facts (C2..C7)
        header_checks: list[tuple[str, str, str | None]] = [
            ("organization_unit", "C2", brief.organization_unit),
            ("event_name", "C3", brief.title),
            ("event_date", "C4", brief.event_date),
            ("event_time", "C5", brief.event_time),
            ("location", "C6", brief.location),
        ]
        for field_name, cell_ref, expected_val in header_checks:
            if not expected_val:
                continue
            actual_val = str(ws[cell_ref].value or "").strip()
            matched = (
                dates_match(actual_val, expected_val)
                if field_name == "event_date"
                else _normalize_text(actual_val) == _normalize_text(expected_val)
            )
            if not matched:
                issues.append(
                    _critical_issue(
                        target_agent=AgentId.FINANCE,
                        field=field_name,
                        rule_code="BRIEF_MISMATCH",
                        expected=expected_val,
                        actual=actual_val,
                        message=(
                            f"Excel cell {cell_ref} ({field_name}) is '{actual_val}', "
                            f"expected '{expected_val}' from EventBrief."
                        ),
                        instruction=(
                            f"Update cell {cell_ref} to match EventBrief.{field_name} "
                            f"('{expected_val}')."
                        ),
                    )
                )

        if brief.budget_vnd is not None:
            raw_c7 = ws["C7"].value
            try:
                c7_num = float(raw_c7)
            except (TypeError, ValueError):
                c7_num = -1.0
            if abs(c7_num - brief.budget_vnd) > 1e-2:
                issues.append(
                    _critical_issue(
                        target_agent=AgentId.FINANCE,
                        field="budget_vnd",
                        rule_code="BRIEF_MISMATCH",
                        expected=f"{brief.budget_vnd:,.0f}",
                        actual=str(raw_c7),
                        message=(
                            f"Excel approved budget cell C7 ({raw_c7}) does not match "
                            f"EventBrief.budget_vnd ({brief.budget_vnd:,.0f})."
                        ),
                        instruction=f"Set cell C7 to EventBrief.budget_vnd ({brief.budget_vnd}).",
                    )
                )

        # 2. Locate budget line items and total row
        valid_citation_ids = set(self._rules_by_id.keys()) | {
            c.source_id for c in brief.citations
        }

        total_row: int | None = None
        item_rows: list[int] = []
        for row_idx in range(DATA_START_ROW, ws.max_row + 1):
            label_b = str(ws.cell(row=row_idx, column=2).value or "").strip()
            if not label_b:
                continue
            if label_b.upper() in {"TỔNG CỘNG", "TOTAL"}:
                total_row = row_idx
                break
            item_rows.append(row_idx)

        if not item_rows:
            issues.append(
                _critical_issue(
                    target_agent=AgentId.FINANCE,
                    field="line_items",
                    rule_code="EMPTY_BUDGET",
                    expected=">= 1 budget line item",
                    actual="0",
                    message="Excel budget sheet contains no line items.",
                    instruction="Add itemized budget rows starting at row 10.",
                )
            )
            return issues

        # First pass: compute subtotals and total independently in Python
        computed_rows: list[tuple[int, str, float, float, float, str]] = []
        computed_total = 0.0
        for row_idx in item_rows:
            item_name = str(ws.cell(row=row_idx, column=2).value or "").strip()
            raw_qty = ws.cell(row=row_idx, column=4).value
            raw_price = ws.cell(row=row_idx, column=5).value
            raw_formula = ws.cell(row=row_idx, column=6).value
            raw_ref = str(ws.cell(row=row_idx, column=7).value or "").strip()

            expected_formula = f"=D{row_idx}*E{row_idx}"
            actual_formula = str(raw_formula or "").replace(" ", "").upper()
            if actual_formula != expected_formula.upper():
                issues.append(
                    _critical_issue(
                        target_agent=AgentId.FINANCE,
                        field=f"row_{row_idx}.subtotal_formula",
                        rule_code="MISSING_ROW_FORMULA",
                        expected=expected_formula,
                        actual=str(raw_formula),
                        message=(
                            f"Row {row_idx} ('{item_name}') cell F{row_idx} must contain formula "
                            f"'{expected_formula}', got '{raw_formula}'."
                        ),
                        instruction=(
                            f"Replace hardcoded/invalid value in F{row_idx} with Excel formula "
                            f"'{expected_formula}'."
                        ),
                    )
                )

            try:
                qty = float(raw_qty)
                unit_price = float(raw_price)
            except (TypeError, ValueError):
                issues.append(
                    _critical_issue(
                        target_agent=AgentId.FINANCE,
                        field=f"row_{row_idx}.numeric_values",
                        rule_code="INVALID_NUMBER",
                        expected="numeric quantity and unit_price",
                        actual=f"qty={raw_qty}, unit_price={raw_price}",
                        message=f"Row {row_idx} ('{item_name}') has non-numeric quantity or price.",
                        instruction=f"Set numeric values in D{row_idx} and E{row_idx}.",
                    )
                )
                continue

            subtotal = round(qty * unit_price, 2)
            computed_total += subtotal
            computed_rows.append((row_idx, item_name, qty, unit_price, subtotal, raw_ref))

        computed_total = round(computed_total, 2)
        budget_base = (
            brief.budget_vnd
            if (brief.budget_vnd is not None and brief.budget_vnd > 0)
            else computed_total
        )

        # Second pass: check citations, unit price norms, and ratio norms
        for row_idx, item_name, _qty, unit_price, subtotal, raw_ref in computed_rows:
            if not raw_ref or raw_ref not in valid_citation_ids:
                issues.append(
                    _critical_issue(
                        target_agent=AgentId.FINANCE,
                        field=f"row_{row_idx}.source_id",
                        rule_code="INVALID_OR_MISSING_CITATION",
                        expected="Valid rule_id from dinh_muc_chi.json or EventBrief.citations",
                        actual=raw_ref or "empty",
                        message=(
                            f"Row {row_idx} ('{item_name}') lacks a valid rule_id/source_id "
                            f"(got '{raw_ref or 'empty'}')."
                        ),
                        instruction=(
                            f"Assign a valid rule_id from dinh_muc_chi.json or source_id from "
                            f"EventBrief.citations to cell G{row_idx}."
                        ),
                    )
                )
                continue

            rule = self._rules_by_id.get(raw_ref)
            if rule is None:
                continue

            if unit_price > rule.max_unit_price_vnd:
                issues.append(
                    _critical_issue(
                        target_agent=AgentId.FINANCE,
                        field=f"row_{row_idx}.unit_price",
                        rule_code="EXCEEDS_UNIT_NORM",
                        expected=f"<= {rule.max_unit_price_vnd:,.0f} VND ({rule.rule_id})",
                        actual=f"{unit_price:,.0f} VND",
                        message=(
                            f"Row {row_idx} ('{item_name}') unit price {unit_price:,.0f} VND "
                            f"exceeds norm {rule.rule_id} max {rule.max_unit_price_vnd:,.0f} VND."
                        ),
                        instruction=(
                            f"Reduce unit price in E{row_idx} to <= {rule.max_unit_price_vnd:,.0f} "
                            f"VND to comply with {rule.rule_id}."
                        ),
                    )
                )

            if budget_base > 0:
                actual_ratio = round((subtotal / budget_base) * 100.0, 2)
                if actual_ratio > rule.max_ratio_percent:
                    max_allowed_vnd = round((rule.max_ratio_percent / 100.0) * budget_base)
                    excess_vnd = max(0.0, round(subtotal - max_allowed_vnd))
                    issues.append(
                        _critical_issue(
                            target_agent=AgentId.FINANCE,
                            field=f"row_{row_idx}.ratio",
                            rule_code="EXCEEDS_RATIO_NORM",
                            expected=(
                                f"<= {rule.max_ratio_percent:.1f}% "
                                f"(<= {max_allowed_vnd:,.0f} VND, {rule.rule_id})"
                            ),
                            actual=f"{actual_ratio:.2f}% ({subtotal:,.0f} VND)",
                            message=(
                                f"Row {row_idx} ('{item_name}') accounts for {actual_ratio:.2f}% "
                                f"of budget ({subtotal:,.0f} VND), exceeding {rule.rule_id} cap "
                                f"({rule.max_ratio_percent:.1f}% = {max_allowed_vnd:,.0f} VND)."
                            ),
                            instruction=(
                                f"Reduce row {row_idx} ('{item_name}') subtotal by at least "
                                f"{excess_vnd:,.0f} VND so it is <= {max_allowed_vnd:,.0f} VND "
                                f"({rule.max_ratio_percent:.1f}% of budget); do NOT add new items."
                            ),
                        )
                    )

        # 3. Verify Total Row & =SUM(...) formula
        end_row = item_rows[-1]
        expected_sum = f"=SUM(F{DATA_START_ROW}:F{end_row})"
        if total_row is None:
            issues.append(
                _critical_issue(
                    target_agent=AgentId.FINANCE,
                    field="total_row",
                    rule_code="MISSING_TOTAL_ROW",
                    expected=expected_sum,
                    actual="missing",
                    message="Excel budget sheet is missing the TOTAL / TỔNG CỘNG row.",
                    instruction=f"Add a total row with formula '{expected_sum}' in column F.",
                )
            )
        else:
            actual_sum_raw = ws.cell(row=total_row, column=6).value
            actual_sum_norm = str(actual_sum_raw or "").replace(" ", "").upper()
            if actual_sum_norm != expected_sum.upper():
                issues.append(
                    _critical_issue(
                        target_agent=AgentId.FINANCE,
                        field="total_formula",
                        rule_code="MISSING_SUM_FORMULA",
                        expected=expected_sum,
                        actual=str(actual_sum_raw),
                        message=(
                            f"Total cell F{total_row} must use formula '{expected_sum}', "
                            f"got '{actual_sum_raw}'."
                        ),
                        instruction=f"Set cell F{total_row} to formula '{expected_sum}'.",
                    )
                )

        # 4. Verify independently calculated total <= EventBrief.budget_vnd
        if brief.budget_vnd is not None and computed_total > brief.budget_vnd:
            over_vnd = round(computed_total - brief.budget_vnd)
            issues.append(
                _critical_issue(
                    target_agent=AgentId.FINANCE,
                    field="total_budget",
                    rule_code="EXCEEDS_EVENT_BRIEF_BUDGET",
                    expected=f"<= {brief.budget_vnd:,.0f} VND",
                    actual=f"{computed_total:,.0f} VND",
                    message=(
                        f"Computed total budget ({computed_total:,.0f} VND) exceeds "
                        f"EventBrief.budget_vnd ({brief.budget_vnd:,.0f} VND) by "
                        f"{over_vnd:,.0f} VND."
                    ),
                    instruction=(
                        f"Reduce total budget by at least {over_vnd:,.0f} VND so total is "
                        f"<= {brief.budget_vnd:,.0f} VND (current: {computed_total:,.0f} VND); "
                        "lower existing unit prices or quantities and do NOT add new line items."
                    ),
                )
            )

        return issues

    def validate_poster(
        self,
        *,
        brief: EventBrief,
        html_path: Path | str | None = None,
        png_path: Path | str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> list[ReviewIssue]:
        """Reverse-parse Poster HTML/metadata and verify PNG integrity + EventBrief facts."""
        issues: list[ReviewIssue] = []

        if png_path is not None:
            p_png = Path(png_path)
            if not p_png.is_file() or p_png.stat().st_size == 0:
                issues.append(
                    _critical_issue(
                        target_agent=AgentId.DESIGN,
                        field="poster_png",
                        rule_code="INVALID_PNG_FILE",
                        expected="Non-empty valid PNG file",
                        actual="missing or 0 bytes",
                        message=f"Poster PNG '{p_png}' is missing or empty.",
                        instruction=(
                            "Re-render the poster via Playwright "
                            "design_renderer.render_poster_assets()."
                        ),
                    )
                )
            else:
                header = p_png.read_bytes()[:8]
                if header != _PNG_SIGNATURE:
                    issues.append(
                        _critical_issue(
                            target_agent=AgentId.DESIGN,
                            field="poster_png",
                            rule_code="INVALID_PNG_HEADER",
                            expected="PNG magic bytes \\x89PNG\\r\\n\\x1a\\n",
                            actual=repr(header),
                            message=f"Poster PNG '{p_png}' does not have a valid PNG signature.",
                            instruction="Re-render the poster PNG using Playwright screenshot().",
                        )
                    )

        parsed_fields: dict[str, str] = {}
        parsed_meta: dict[str, Any] = dict(metadata or {})

        if html_path is not None:
            p_html = Path(html_path)
            if not p_html.is_file():
                issues.append(
                    _critical_issue(
                        target_agent=AgentId.DESIGN,
                        field="poster_html",
                        rule_code="FILE_NOT_FOUND",
                        expected=str(p_html),
                        actual="missing",
                        message=f"Poster HTML source not found at '{p_html}'.",
                        instruction=(
                            "Re-render poster HTML via design_renderer.render_poster_assets()."
                        ),
                    )
                )
                return issues

            html_text = p_html.read_text(encoding="utf-8")
            parser = _PosterHTMLParser()
            parser.feed(html_text)
            parsed_fields = parser.fields
            if parser.metadata_raw:
                try:
                    parsed_meta = json.loads(parser.metadata_raw)
                except json.JSONDecodeError:
                    issues.append(
                        _critical_issue(
                            target_agent=AgentId.DESIGN,
                            field="poster_metadata",
                            rule_code="INVALID_METADATA_JSON",
                            expected="Valid JSON in #poster-metadata",
                            actual=parser.metadata_raw[:80],
                            message="Poster HTML contains malformed JSON in #poster-metadata.",
                            instruction="Re-render Poster HTML using render_poster_html().",
                        )
                    )

        field_checks: list[tuple[str, str | None]] = [
            ("event_name", brief.title),
            ("event_date", brief.event_date),
            ("event_time", brief.event_time),
            ("location", brief.location),
        ]

        for field_name, expected_val in field_checks:
            if not expected_val:
                continue
            actual_val = parsed_fields.get(field_name) or str(parsed_meta.get(field_name, ""))
            matched = (
                dates_match(actual_val, expected_val)
                if field_name == "event_date"
                else _normalize_text(actual_val) == _normalize_text(expected_val)
            )
            if not matched:
                issues.append(
                    _critical_issue(
                        target_agent=AgentId.DESIGN,
                        field=field_name,
                        rule_code="BRIEF_MISMATCH",
                        expected=expected_val,
                        actual=actual_val or "missing",
                        message=(
                            f"Poster field '{field_name}' is '{actual_val or 'missing'}', "
                            f"expected '{expected_val}' from EventBrief."
                        ),
                        instruction=(
                            f"Bind poster '{field_name}' directly from EventBrief "
                            f"('{expected_val}') and re-render PNG/PDF."
                        ),
                    )
                )

        # Rule 3C.1 (Poster): Forbid underscore technical codes in visible badge_label
        badge_val = (
            parsed_fields.get("badge_label") or str(parsed_meta.get("badge_label", ""))
        ).strip()
        if "_" in badge_val:
            issues.append(
                _critical_issue(
                    target_agent=AgentId.DESIGN,
                    field="badge_label",
                    rule_code="TECHNICAL_CODE_FORBIDDEN",
                    expected="Natural short badge text without underscores (e.g. HỘI THẢO 2026)",
                    actual=badge_val,
                    message=(
                        f"Poster badge_label '{badge_val}' contains forbidden underscore code."
                    ),
                    instruction=(
                        "Replace badge_label with natural Vietnamese/English text without '_'."
                    ),
                )
            )

        return issues

    def validate_artifacts(
        self,
        *,
        run_id: str,
        brief: EventBrief,
        artifacts: list[DepartmentArtifact],
        round_index: int = 1,
    ) -> ReviewReport:
        """Validate a batch of DepartmentArtifacts and return a structured ReviewReport."""
        all_issues: list[ReviewIssue] = []
        checked_ids: list[str] = []

        for artifact in artifacts:
            checked_ids.append(artifact.artifact_id)
            # Rule 3C.3: Superseded artifacts must never enter an active review/approval batch
            if not artifact.is_latest:
                all_issues.append(
                    _critical_issue(
                        target_agent=artifact.producer_agent,
                        field="artifact_version",
                        rule_code="SUPERSEDED_ARTIFACT_IN_BATCH",
                        expected="is_latest=True",
                        actual=f"is_latest=False (superseded_by={artifact.superseded_by})",
                        message=(
                            f"Superseded artifact '{artifact.filename}' (v{artifact.version}) "
                            "must not be included in the active approval batch."
                        ),
                        instruction=(
                            "Filter to active artifacts (is_latest=True) before review/approval."
                        ),
                    )
                )
                continue
            kind = artifact.artifact_type.lower()
            if kind == "docx":
                all_issues.extend(self.validate_docx(artifact.file_path, brief))
            elif kind == "xlsx":
                all_issues.extend(self.validate_xlsx(artifact.file_path, brief))
            elif kind == "png":
                html_path = artifact.metadata.get("html_path")
                all_issues.extend(
                    self.validate_poster(
                        brief=brief,
                        html_path=html_path,
                        png_path=artifact.file_path,
                        metadata=artifact.metadata,
                    )
                )
            elif kind == "html":
                all_issues.extend(
                    self.validate_poster(
                        brief=brief,
                        html_path=artifact.file_path,
                        metadata=artifact.metadata,
                    )
                )

        has_critical = any(i.severity == "CRITICAL" for i in all_issues)
        status = "FAIL" if has_critical else "PASS"
        summary = (
            f"Layer 1 Deterministic Audit PASSED ({len(checked_ids)} artifacts, 0 CRITICAL issues)."
            if status == "PASS"
            else (
                f"Layer 1 Deterministic Audit FAILED ({len(all_issues)} CRITICAL issues across "
                f"{len(checked_ids)} artifacts)."
            )
        )
        return ReviewReport(
            report_id=f"rev_l1_{uuid.uuid4().hex[:10]}",
            run_id=run_id,
            round_index=round_index,
            status=status,
            issues=all_issues,
            checked_artifacts=checked_ids,
            summary=summary,
        )
