"""Deterministic file-generation tools (0 LLM tokens): Word, Excel, and Poster rendering."""

from app.tools.date_utils import (
    dates_match,
    extract_canonical_dates,
    format_event_date,
    normalize_date_to_iso,
    text_contains_date,
)
from app.tools.design_renderer import (
    PosterRenderOptions,
    PosterRenderResult,
    render_poster_assets,
    render_poster_html,
)
from app.tools.document_builder import (
    DocumentNarrative,
    LibreOfficeNotFoundError,
    ScheduleRow,
    build_plan_docx,
    convert_docx_to_pdf,
    find_libreoffice_binary,
    format_vnd,
)
from app.tools.finance_builder import (
    BudgetBuildReport,
    BudgetLineAudit,
    BudgetLineItem,
    SpendingNormRule,
    SpendingNormsCatalog,
    build_budget_xlsx,
    load_spending_norms,
)

__all__ = [
    "BudgetBuildReport",
    "BudgetLineAudit",
    "BudgetLineItem",
    "DocumentNarrative",
    "LibreOfficeNotFoundError",
    "PosterRenderOptions",
    "PosterRenderResult",
    "ScheduleRow",
    "SpendingNormRule",
    "SpendingNormsCatalog",
    "build_budget_xlsx",
    "build_plan_docx",
    "convert_docx_to_pdf",
    "dates_match",
    "extract_canonical_dates",
    "find_libreoffice_binary",
    "format_event_date",
    "format_vnd",
    "load_spending_norms",
    "normalize_date_to_iso",
    "render_poster_assets",
    "render_poster_html",
    "text_contains_date",
]
