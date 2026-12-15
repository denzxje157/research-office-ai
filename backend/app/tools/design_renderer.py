"""Deterministic Poster renderer using Jinja2 + Playwright headless Chromium (HTML -> PNG/PDF)."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.async_api import async_playwright
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.event_brief import EventBrief
from app.tools.date_utils import format_event_date

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
DEFAULT_POSTER_TEMPLATE = TEMPLATES_DIR / "Poster_VN.html"


class PosterRenderOptions(BaseModel):
    """Visual/copy options for Poster rendering (cannot override canonical EventBrief fields)."""

    model_config = ConfigDict(extra="forbid")

    subtitle: str = ""
    kicker: str = "THÔNG BÁO SỰ KIỆN"
    tag_label: str = "HỘI THẢO KHOA HỌC"
    highlights: list[str] = Field(default_factory=list)
    background_image_url: str | None = None
    footer_note: str = ""
    attendee_label: str = "Trân trọng kính mời!"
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
    metadata: dict[str, Any] = Field(default_factory=dict)


def render_poster_html(
    brief: EventBrief,
    options: PosterRenderOptions | None = None,
    *,
    template_path: Path | str | None = None,
) -> tuple[str, dict[str, Any]]:
    """Render Poster HTML using Jinja2 with all event facts sourced directly from EventBrief."""
    opts = options or PosterRenderOptions()
    tpl_path = Path(template_path) if template_path is not None else DEFAULT_POSTER_TEMPLATE
    if not tpl_path.is_file():
        raise FileNotFoundError(f"Poster HTML template not found: {tpl_path}")

    brand_primary = brief.brand_colors[0] if len(brief.brand_colors) >= 1 else "#003366"
    brand_accent = brief.brand_colors[1] if len(brief.brand_colors) >= 2 else "#F2A900"

    event_date_display = format_event_date(brief.event_date, brief.language)
    event_time = brief.event_time or "Chưa xác định"
    location = brief.location or "Chưa xác định"
    resolved_footer = opts.footer_note.strip() or f"{brief.organization_unit} — Ban Tổ chức Sự kiện"

    metadata: dict[str, Any] = {
        "template_origin": "SYNTHETIC_DEV",
        "request_id": brief.request_id,
        "brief_hash": brief.brief_hash,
        "language": brief.language.value,
        "event_name": brief.title,
        "organization_unit": brief.organization_unit,
        "event_date": event_date_display,
        "event_date_iso": brief.event_date,
        "event_time": event_time,
        "location": location,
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
        tag_label=opts.tag_label,
        highlights=opts.highlights,
        event_date=event_date_display,
        event_time=event_time,
        location=location,
        footer_note=resolved_footer,
        attendee_label=opts.attendee_label,
        metadata_json=json.dumps(metadata, ensure_ascii=False),
    )
    return html, metadata


async def render_poster_assets(
    brief: EventBrief,
    output_dir: Path | str,
    *,
    filename_prefix: str = "Poster_VN",
    options: PosterRenderOptions | None = None,
    template_path: Path | str | None = None,
    render_pdf: bool = True,
) -> PosterRenderResult:
    """Render Poster HTML to crisp PNG and optional PDF via Playwright headless Chromium."""
    opts = options or PosterRenderOptions()
    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    html, metadata = render_poster_html(brief, opts, template_path=template_path)

    html_path = out_dir / f"{filename_prefix}.html"
    png_path = out_dir / f"{filename_prefix}.png"
    pdf_path = out_dir / f"{filename_prefix}.pdf" if render_pdf else None

    html_path.write_text(html, encoding="utf-8")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            page = await browser.new_page(
                viewport={"width": opts.width, "height": opts.height},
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
                    viewport={"width": opts.width, "height": opts.height},
                    device_scale_factor=1,
                )
                try:
                    pdf_html = (
                        "<!DOCTYPE html><html><head><meta charset='UTF-8'><style>"
                        f"@page{{size:{opts.width}px {opts.height}px;margin:0;}}"
                        "*{margin:0;padding:0;box-sizing:border-box;}"
                        f"html,body{{width:{opts.width}px;height:{opts.height}px;overflow:hidden;}}"
                        "img{display:block;width:100%;height:100%;object-fit:contain;}"
                        "</style></head><body>"
                        f"<img src='data:image/png;base64,{png_b64}' alt='Poster' />"
                        "</body></html>"
                    )
                    await pdf_page.set_content(pdf_html, wait_until="load")
                    await pdf_page.pdf(
                        path=str(pdf_path),
                        width=f"{opts.width}px",
                        height=f"{opts.height}px",
                        print_background=True,
                        margin={"top": "0px", "right": "0px", "bottom": "0px", "left": "0px"},
                    )
                finally:
                    await pdf_page.close()
        finally:
            await browser.close()

    return PosterRenderResult(
        html_path=str(html_path),
        png_path=str(png_path),
        pdf_path=str(pdf_path) if pdf_path is not None else None,
        width=opts.width,
        height=opts.height,
        brief_hash=brief.brief_hash,
        metadata=metadata,
    )
