"""Deterministic date formatting (DD/MM/YYYY for VI) and canonical date normalization."""

from __future__ import annotations

import re
from datetime import date

from app.schemas.common import Language

_ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_DMY_DATE_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
_VN_LONG_DATE_RE = re.compile(
    r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})\b",
    flags=re.IGNORECASE,
)


def _safe_iso(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def normalize_date_to_iso(raw: str | None) -> str | None:
    """Normalize YYYY-MM-DD, DD/MM/YYYY, or 'ngày DD tháng MM năm YYYY' to ISO YYYY-MM-DD."""
    if not raw:
        return None
    text = raw.strip()

    m_iso = _ISO_DATE_RE.fullmatch(text)
    if m_iso:
        return _safe_iso(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))

    m_dmy = _DMY_DATE_RE.fullmatch(text)
    if m_dmy:
        return _safe_iso(int(m_dmy.group(3)), int(m_dmy.group(2)), int(m_dmy.group(1)))

    m_vn = _VN_LONG_DATE_RE.fullmatch(text)
    if m_vn:
        return _safe_iso(int(m_vn.group(3)), int(m_vn.group(2)), int(m_vn.group(1)))

    return None


def extract_canonical_dates(text: str) -> set[str]:
    """Extract all valid dates from free text normalized to canonical ISO YYYY-MM-DD."""
    found: set[str] = set()
    for y, m, d in _ISO_DATE_RE.findall(text):
        iso = _safe_iso(int(y), int(m), int(d))
        if iso:
            found.add(iso)
    for d, m, y in _DMY_DATE_RE.findall(text):
        iso = _safe_iso(int(y), int(m), int(d))
        if iso:
            found.add(iso)
    for d, m, y in _VN_LONG_DATE_RE.findall(text):
        iso = _safe_iso(int(y), int(m), int(d))
        if iso:
            found.add(iso)
    return found


def format_event_date(event_date: str | None, language: Language = Language.VI) -> str:
    """Format EventBrief.event_date for display (DD/MM/YYYY for VI, ISO for EN)."""
    if not event_date:
        return "Chưa xác định" if language == Language.VI else "TBD"

    iso = normalize_date_to_iso(event_date)
    if iso is not None and language == Language.VI:
        y, m, d = iso.split("-")
        return f"{d}/{m}/{y}"
    return event_date


def dates_match(actual: str | None, expected: str | None) -> bool:
    """Compare two date strings using canonical ISO normalization with exact-text fallback."""
    if not expected:
        return True
    if not actual:
        return False

    exp_iso = normalize_date_to_iso(expected)
    act_iso = normalize_date_to_iso(actual)
    if exp_iso is not None and act_iso is not None:
        return exp_iso == act_iso

    return re.sub(r"\s+", " ", actual).strip() == re.sub(r"\s+", " ", expected).strip()


def text_contains_date(full_text: str, expected: str) -> bool:
    """Check whether free text contains expected date in ISO, DD/MM/YYYY, or VN long form."""
    exp_iso = normalize_date_to_iso(expected)
    if exp_iso is not None:
        return exp_iso in extract_canonical_dates(full_text)
    return re.sub(r"\s+", " ", expected).strip() in re.sub(r"\s+", " ", full_text).strip()


def format_vietnamese_long_date(raw: str | None) -> str:
    """Format ISO or DD/MM/YYYY into 'ngày DD tháng MM năm YYYY' for VN administrative headers."""
    if not raw or not raw.strip():
        return "ngày ... tháng ... năm ..."
    iso = normalize_date_to_iso(raw)
    if iso is not None:
        year, month, day = iso.split("-")
        return f"ngày {day} tháng {month} năm {year}"
    return raw.strip()


def replace_iso_dates_in_text(text: str, language: Language = Language.VI) -> str:
    """Replace any embedded ISO YYYY-MM-DD dates in text with DD/MM/YYYY when language is VI."""
    if language != Language.VI or not text:
        return text

    def _repl(match: re.Match[str]) -> str:
        iso = _safe_iso(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        if iso is None:
            return match.group(0)
        y, m, d = iso.split("-")
        return f"{d}/{m}/{y}"

    return _ISO_DATE_RE.sub(_repl, text)


def find_raw_iso_dates(text: str) -> list[str]:
    """Return all raw ISO YYYY-MM-DD date strings found in visible text."""
    results: list[str] = []
    for match in _ISO_DATE_RE.finditer(text):
        iso = _safe_iso(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        if iso is not None:
            results.append(match.group(0))
    return results
