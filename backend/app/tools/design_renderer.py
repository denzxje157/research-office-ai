"""Deterministic Poster renderer using Jinja2 + local .woff2 fonts + segno QR + Playwright."""

from __future__ import annotations

import asyncio
import base64
import json
import sys
from pathlib import Path
from typing import Any, Literal

from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.async_api import async_playwright
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.event_brief import EventBrief
from app.tools.date_utils import format_event_date
from app.tools.qr_utils import build_local_font_face_css, generate_qr_svg

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"

PosterTemplateStyle = Literal["academic_light", "split_editorial", "bold_conference"]

POSTER_STYLE_TEMPLATES: dict[PosterTemplateStyle, Path] = {
    "academic_light": TEMPLATES_DIR / "poster_academic_light.html",
    "split_editorial": TEMPLATES_DIR / "poster_split_editorial.html",
    "bold_conference": TEMPLATES_DIR / "poster_bold_conference.html",
}

DEFAULT_POSTER_TEMPLATE = POSTER_STYLE_TEMPLATES["academic_light"]


class PosterRenderOptions(BaseModel):
    """Visual/copy options for Poster rendering (cannot override canonical EventBrief fields)."""

    model_config = ConfigDict(extra="forbid")

    template_style: PosterTemplateStyle = "academic_light"
    subtitle: str = ""
    kicker: str = "THÔNG BÁO SỰ KIỆN"
    badge_label: str = "HỘI THẢO KHOA HỌC"
    tag_label: str | None = None
    highlights: list[str] = Field(default_factory=list)
    background_image_url: str | None = None
    footer_note: str = ""
    cta_text: str = "Quét mã QR để đăng ký tham dự"
    attendee_label: str | None = None
    registration_url: str | None = None
    width: int = Field(default=1080, ge=512, le=4096)
    height: int = Field(default=1350, ge=512, le=4096)


class PosterRenderResult(BaseModel):
    """Paths and embedded metadata produced by render_poster_assets()."""

    model_config = ConfigDict(extra="forbid")

    html_path: str
    png_path: str
    pdf_path: str | None = None
    width: int
    height: int
    brief_hash: str
    template_style: PosterTemplateStyle = "academic_light"
    metadata: dict[str, Any] = Field(default_factory=dict)


def _relative_luminance(hex_color: str) -> float:
    """Compute WCAG relative luminance (0.0=black .. 1.0=white) for a #RRGGBB color."""
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        return 0.0
    rgb = [int(cleaned[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def ensure_light_bg_contrast(hex_color: str, *, fallback: str = "#B87D00") -> str:
    """Ensure accent color has strong contrast on light ivory paper (#FAF9F6)."""
    if _relative_luminance(hex_color) > 0.36:
        return fallback
    return hex_color


def resolve_poster_template(
    template_style: PosterTemplateStyle = "academic_light",
    template_path: Path | str | None = None,
) -> Path:
    """Resolve HTML template path from explicit override or template_style."""
    if template_path is not None:
        return Path(template_path)
    return POSTER_STYLE_TEMPLATES.get(template_style, DEFAULT_POSTER_TEMPLATE)


def render_poster_html(
    brief: EventBrief,
    options: PosterRenderOptions | None = None,
    *,
    template_path: Path | str | None = None,
) -> tuple[str, dict[str, Any]]:
    """Render Poster HTML with local .woff2 fonts, inline QR SVG, and canonical EventBrief facts."""
    opts = options or PosterRenderOptions()
    tpl_path = resolve_poster_template(opts.template_style, template_path=template_path)
    if not tpl_path.is_file():
        raise FileNotFoundError(f"Poster HTML template not found: {tpl_path}")

    brand_primary = brief.brand_colors[0] if len(brief.brand_colors) >= 1 else "#003366"
    raw_accent = brief.brand_colors[1] if len(brief.brand_colors) >= 2 else "#B87D00"
    brand_accent = (
        ensure_light_bg_contrast(raw_accent)
        if opts.template_style == "academic_light"
        else raw_accent
    )

    event_date_display = format_event_date(brief.event_date, brief.language)
    event_time = brief.event_time or "Chưa xác định"
    location = brief.location or "Chưa xác định"
    resolved_footer = (
        opts.footer_note.strip() or f"{brief.organization_unit} — Ban Tổ chức Sự kiện"
    )
    resolved_badge = (opts.tag_label or opts.badge_label or "HỘI THẢO KHOA HỌC").strip()
    resolved_cta = (opts.attendee_label or opts.cta_text or "Trân trọng kính mời!").strip()
    reg_url = (opts.registration_url or f"https://lhu.edu.vn/events/{brief.request_id}").strip()

    qr_svg = generate_qr_svg(reg_url, dark="#0F2942", light="#FFFFFF")
    font_face_css = build_local_font_face_css()

    metadata: dict[str, Any] = {
        "template_origin": "SYNTHETIC_DEV",
        "template_style": opts.template_style,
        "request_id": brief.request_id,
        "brief_hash": brief.brief_hash,
        "language": brief.language.value,
        "event_name": brief.title,
        "organization_unit": brief.organization_unit,
        "event_date": event_date_display,
        "event_date_iso": brief.event_date,
        "event_time": event_time,
        "location": location,
        "badge_label": resolved_badge,
        "cta_text": resolved_cta,
        "registration_url": reg_url,
        "brand_colors": [brand_primary, brand_accent],
        "width": opts.width,
        "height": opts.height,
        "background_image_url": opts.background_image_url,
    }

    env = Environment(
        loader=FileSystemLoader(str(tpl_path.parent)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template(tpl_path.name)

    html = template.render(
        language=brief.language.value,
        width=opts.width,
        height=opts.height,
        brief_hash=brief.brief_hash,
        brand_primary=brand_primary,
        brand_accent=brand_accent,
        background_image_url=opts.background_image_url,
        organization_unit=brief.organization_unit,
        event_name=brief.title,
        subtitle=opts.subtitle,
        kicker=opts.kicker,
        badge_label=resolved_badge,
        tag_label=resolved_badge,
        highlights=opts.highlights,
        event_date=event_date_display,
        event_time=event_time,
        location=location,
        attendee_count=brief.attendee_count,
        footer_note=resolved_footer,
        cta_text=resolved_cta,
        attendee_label=resolved_cta,
        qr_svg=qr_svg,
        font_face_css=font_face_css,
        metadata_json=json.dumps(metadata, ensure_ascii=False),
    )
    return html, metadata


async def _render_playwright_async(
    *,
    html: str,
    png_path: Path,
    pdf_path: Path | None,
    width: int,
    height: int,
) -> None:
    """Run Chromium screenshot + 1-page PDF wrapper via async_playwright."""
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            page = await browser.new_page(
                viewport={"width": width, "height": height},
                device_scale_factor=2,
            )
            await page.set_content(html, wait_until="load")
            await page.evaluate("() => document.fonts.ready")
            await page.screenshot(path=str(png_path), full_page=False)
            if pdf_path is not None:
                # Wrap the 2x retina PNG into a 1-page PDF (810x1012.5pt for 1080x1350)
                # so every PDF viewer (Edge, Chrome, Acrobat) renders identically.
                png_b64 = base64.b64encode(png_path.read_bytes()).decode("ascii")
                pdf_page = await browser.new_page(
                    viewport={"width": width, "height": height},
                    device_scale_factor=1,
                )
                try:
                    pdf_html = (
                        "<!DOCTYPE html><html><head><meta charset='UTF-8'><style>"
                        f"@page{{size:{width}px {height}px;margin:0;}}"
                        "*{margin:0;padding:0;box-sizing:border-box;}"
                        f"html,body{{width:{width}px;height:{height}px;overflow:hidden;}}"
                        "img{display:block;width:100%;height:100%;object-fit:contain;}"
                        "</style></head><body>"
                        f"<img src='data:image/png;base64,{png_b64}' alt='Poster' />"
                        "</body></html>"
                    )
                    await pdf_page.set_content(pdf_html, wait_until="load")
                    await pdf_page.pdf(
                        path=str(pdf_path),
                        width=f"{width}px",
                        height=f"{height}px",
                        print_background=True,
                        margin={"top": "0px", "right": "0px", "bottom": "0px", "left": "0px"},
                    )
                finally:
                    await pdf_page.close()
        finally:
            await browser.close()


def _render_playwright_in_proactor_thread(
    *,
    html: str,
    png_path: Path,
    pdf_path: Path | None,
    width: int,
    height: int,
) -> None:
    """Run async_playwright on an explicit ProactorEventLoop on Windows (safe with SelectorLoop)."""
    loop = asyncio.ProactorEventLoop() if sys.platform == "win32" else asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(
            _render_playwright_async(
                html=html,
                png_path=png_path,
                pdf_path=pdf_path,
                width=width,
                height=height,
            )
        )
    finally:
        loop.close()


async def render_poster_assets(
    brief: EventBrief,
    output_dir: Path | str,
    *,
    filename_prefix: str = "Poster_VN",
    options: PosterRenderOptions | None = None,
    template_path: Path | str | None = None,
    render_pdf: bool = True,
) -> PosterRenderResult:
    """Render Poster HTML to crisp 2x PNG and 1-page PDF (810x1012.5pt) via Playwright."""
    opts = options or PosterRenderOptions()
    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    html, metadata = render_poster_html(brief, opts, template_path=template_path)

    html_path = out_dir / f"{filename_prefix}.html"
    png_path = out_dir / f"{filename_prefix}.png"
    pdf_path = out_dir / f"{filename_prefix}.pdf" if render_pdf else None

    html_path.write_text(html, encoding="utf-8")

    await asyncio.to_thread(
        _render_playwright_in_proactor_thread,
        html=html,
        png_path=png_path,
        pdf_path=pdf_path,
        width=opts.width,
        height=opts.height,
    )

    return PosterRenderResult(
        html_path=str(html_path),
        png_path=str(png_path),
        pdf_path=str(pdf_path) if pdf_path is not None else None,
        width=opts.width,
        height=opts.height,
        brief_hash=brief.brief_hash,
        template_style=opts.template_style,
        metadata=metadata,
    )
