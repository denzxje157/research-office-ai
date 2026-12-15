"""Offline QR SVG generator (segno) and local Vietnamese .woff2 @font-face CSS builder."""

from __future__ import annotations

import base64
import io
import re
from functools import lru_cache
from pathlib import Path

import segno

FONTS_DIR = Path(__file__).resolve().parent.parent / "templates" / "assets" / "fonts"
_XML_DECL_RE = re.compile(r"<\?xml[^>]*\?>\s*", flags=re.IGNORECASE)

_FONT_SPECS: list[tuple[str, int, str, str]] = [
    ("Be Vietnam Pro", 400, "BeVietnamPro-Regular-latin.woff2", "latin"),
    ("Be Vietnam Pro", 400, "BeVietnamPro-Regular.woff2", "vietnamese"),
    ("Be Vietnam Pro", 600, "BeVietnamPro-SemiBold-latin.woff2", "latin"),
    ("Be Vietnam Pro", 600, "BeVietnamPro-SemiBold.woff2", "vietnamese"),
    ("Be Vietnam Pro", 700, "BeVietnamPro-Bold-latin.woff2", "latin"),
    ("Be Vietnam Pro", 700, "BeVietnamPro-Bold.woff2", "vietnamese"),
    ("Playfair Display", 700, "PlayfairDisplay-Bold-latin.woff2", "latin"),
    ("Playfair Display", 700, "PlayfairDisplay-Bold.woff2", "vietnamese"),
    ("Space Grotesk", 700, "SpaceGrotesk-Bold-latin.woff2", "latin"),
    ("Space Grotesk", 700, "SpaceGrotesk-Bold.woff2", "vietnamese"),
]

_UNICODE_RANGES: dict[str, str] = {
    "latin": (
        "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, "
        "U+02DC, U+2000-206F, U+2074, U+20AC, U+2122, U+2191, U+2193, "
        "U+2212, U+2215, U+FEFF, U+FFFD"
    ),
    "vietnamese": (
        "U+0102-0103, U+0110-0111, U+0128-0129, U+0168-0169, U+01A0-01A1, "
        "U+01AF-01B0, U+0300-0301, U+0303-0304, U+0308-0309, U+0323, U+0329, U+1EA0-1EF9, U+20AB"
    ),
}


def generate_qr_svg(
    data: str,
    *,
    dark: str = "#0F2942",
    light: str = "#FFFFFF",
    border: int = 2,
) -> str:
    """Generate a crisp, 100% offline inline SVG QR code using segno."""
    payload = data.strip() or "https://lhu.edu.vn"
    qr = segno.make(payload, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", xmldecl=False, scale=4, border=border, dark=dark, light=light)
    svg = buf.getvalue().decode("utf-8").strip()
    return _XML_DECL_RE.sub("", svg)


@lru_cache(maxsize=1)
def build_local_font_face_css() -> str:
    """Embed local .woff2 fonts as base64 @font-face rules for 100% offline Playwright renders."""
    rules: list[str] = []
    for family, weight, filename, subset in _FONT_SPECS:
        font_path = FONTS_DIR / filename
        if not font_path.is_file():
            continue
        b64 = base64.b64encode(font_path.read_bytes()).decode("ascii")
        u_range = _UNICODE_RANGES[subset]
        rules.append(
            f"@font-face {{\n"
            f"  font-family: '{family}';\n"
            f"  font-style: normal;\n"
            f"  font-weight: {weight};\n"
            f"  font-display: block;\n"
            f"  src: url('data:font/woff2;base64,{b64}') format('woff2');\n"
            f"  unicode-range: {u_range};\n"
            f"}}"
        )
    return "\n".join(rules)
