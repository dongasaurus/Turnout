"""Build TurnOut's SVG icons. Run render_icons.mjs afterwards to make the PNGs.

    python3 scripts/build_icons.py && node scripts/render_icons.mjs

Colours: VICSES orange and navy blue, CFA red and white.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from mdi_paths import MDI_PATHS

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
STATIC = ROOT / "custom_components" / "turnout" / "static"
BRAND = ROOT / "custom_components" / "turnout" / "brand"

SES_ORANGE = "#F47B20"
SES_BLUE = "#0B2E6F"
CFA_RED = "#D7282F"
WHITE = "#FFFFFF"

# agency: (background, glyph, ring colour or None)
BADGE_STYLES = {
    "cfa": (CFA_RED, WHITE, WHITE),
    "ses": (SES_ORANGE, SES_BLUE, SES_BLUE),
    "frv": ("#8E1B2B", WHITE, None),
    "ffmv": ("#2E7D32", WHITE, None),
    "esta": ("#5B4B9A", WHITE, None),
    "other": ("#607D8B", WHITE, None),
}


def _beacon(cx: float = 256, cy: float = 250) -> str:
    """Emergency beacon: SES half on the left, CFA half on the right."""
    rays = []
    for deg in (160, 125, 90, 55, 20):
        t = math.radians(deg)
        x1, y1 = cx + 118 * math.cos(t), cy - 118 * math.sin(t)
        x2, y2 = cx + 166 * math.cos(t), cy - 166 * math.sin(t)
        rays.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"/>')
    rays_svg = "".join(rays)
    shape = (
        f'<path d="M{cx - 76},{cy + 80} V{cy} A76,76 0 0 1 {cx + 76},{cy} V{cy + 80} Z"/>'
        f'<rect x="{cx - 96}" y="{cy + 92}" width="192" height="40" rx="10"/>'
        f'<g fill="none" stroke-width="22" stroke-linecap="round">{rays_svg}</g>'
    )
    return (
        f'<g clip-path="url(#left)" fill="{SES_ORANGE}" stroke="{SES_ORANGE}">{shape}</g>'
        f'<g clip-path="url(#right)" fill="{WHITE}" stroke="{WHITE}">{shape}</g>'
        # Glint on the dome.
        f'<path d="M{cx - 52},{cy + 8} A52,52 0 0 1 {cx - 24},{cy - 42}" fill="none" stroke="{WHITE}" '
        f'stroke-opacity="0.55" stroke-width="12" stroke-linecap="round"/>'
    )


def _chequers(y: int = 448, size: int = 32) -> str:
    """Battenburg-style chequer band like emergency vehicle livery."""
    cells = []
    for row in range(2):
        for col in range(16):
            left = col < 8
            on = (col + row) % 2 == 0
            if left:
                colour = SES_ORANGE if on else SES_BLUE
            else:
                colour = WHITE if on else CFA_RED
            cells.append(
                f'<rect x="{col * size}" y="{y + row * size}" width="{size}" height="{size}" fill="{colour}"/>'
            )
    return "".join(cells)


def app_icon_svg() -> str:
    """The TurnOut app icon."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">'
        "<defs>"
        '<clipPath id="sq"><rect width="512" height="512" rx="112"/></clipPath>'
        '<clipPath id="left"><rect width="256" height="512"/></clipPath>'
        '<clipPath id="right"><rect x="256" width="256" height="512"/></clipPath>'
        "</defs>"
        '<g clip-path="url(#sq)">'
        f'<rect width="256" height="512" fill="{SES_BLUE}"/>'
        f'<rect x="256" width="256" height="512" fill="{CFA_RED}"/>'
        f"{_chequers()}"
        "</g>"
        f"{_beacon()}"
        "</svg>"
    )


def logo_svg(dark: bool = False) -> str:
    """Icon plus wordmark."""
    turn, out = (SES_ORANGE, WHITE) if dark else (SES_BLUE, CFA_RED)
    icon = (
        app_icon_svg()
        .replace('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">', "")
        .replace("</svg>", "")
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1700 512" width="1700" height="512">'
        f"<g>{icon}</g>"
        '<text x="580" y="340" font-family="Inter, \'Inter Display\', DejaVu Sans, sans-serif" '
        'font-weight="800" font-size="250" letter-spacing="-6">'
        f'<tspan fill="{turn}">Turn</tspan><tspan fill="{out}">Out</tspan></text>'
        "</svg>"
    )


def badge_svg(agency: str, glyph: str) -> str:
    """Round notification badge in agency colours."""
    bg, fg, ring = BADGE_STYLES[agency]
    ring_svg = ""
    if ring and agency == "ses":
        ring_svg = f'<circle cx="128" cy="128" r="118" fill="none" stroke="{ring}" stroke-width="14"/>'
    elif ring:
        ring_svg = f'<circle cx="128" cy="128" r="106" fill="none" stroke="{ring}" stroke-width="6"/>'
    scale = 5.5
    offset = 128 - 12 * scale
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">'
        f'<circle cx="128" cy="128" r="125" fill="{bg}"/>'
        f"{ring_svg}"
        f'<path transform="translate({offset},{offset}) scale({scale})" fill="{fg}" d="{MDI_PATHS[glyph]}"/>'
        "</svg>"
    )


def main() -> None:
    """Write every SVG and a render list for render_icons.mjs."""
    jobs: list[dict[str, object]] = []
    ASSETS.mkdir(exist_ok=True)
    STATIC.mkdir(parents=True, exist_ok=True)
    BRAND.mkdir(parents=True, exist_ok=True)

    def write(path: Path, svg: str, renders: list[tuple[Path, int, int]]) -> None:
        path.write_text(svg, encoding="utf-8")
        for png, width, height in renders:
            jobs.append({"svg": str(path), "png": str(png), "width": width, "height": height})

    write(
        ASSETS / "turnout_icon.svg",
        app_icon_svg(),
        [
            (ASSETS / "turnout_icon_1024.png", 1024, 1024),
            (BRAND / "icon.png", 256, 256),
            (BRAND / "icon@2x.png", 512, 512),
            (STATIC / "turnout_icon.png", 256, 256),
        ],
    )
    write(
        ASSETS / "turnout_logo.svg",
        logo_svg(),
        [(BRAND / "logo.png", 850, 256), (BRAND / "logo@2x.png", 1700, 512)],
    )
    write(
        ASSETS / "turnout_logo_dark.svg",
        logo_svg(dark=True),
        [(BRAND / "dark_logo.png", 850, 256), (BRAND / "dark_logo@2x.png", 1700, 512)],
    )
    badges = ASSETS / "badges"
    badges.mkdir(exist_ok=True)
    for agency in BADGE_STYLES:
        for glyph in MDI_PATHS:
            name = f"badge_{agency}_{glyph}"
            write(badges / f"{name}.svg", badge_svg(agency, glyph), [(STATIC / f"{name}.png", 192, 192)])

    (ROOT / "scripts" / "render_jobs.json").write_text(json.dumps(jobs, indent=1), encoding="utf-8")
    print(f"Wrote {len(jobs)} render jobs")


if __name__ == "__main__":
    main()
