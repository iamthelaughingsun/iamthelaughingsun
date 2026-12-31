"""Tiny SVG design system for the profile widgets: SNRSUI tokens, text as paths."""
from __future__ import annotations

import math
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = ROOT / "assets" / "fonts"

# SNRSUI tokens (see iamthelaughingsun/SNRSUI app/kit/snrsui.css)
BG = "#0d0c0b"
PANEL = "#161514"
INSET = "#1f1e1d"
BORDER = "#ffffff1a"
GRID = "#80808012"
MUTED = "#aaa9a8"
TEXT = "#fafafa"
ACCENT = "#ff5347"


def _srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c: float) -> float:
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _hex_to_oklch(h: str):
    h = h.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))
    r, g, b = _srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b)
    l_ = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m_ = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s_ = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l, m, s = l_ ** (1 / 3), m_ ** (1 / 3), s_ ** (1 / 3)
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    b2 = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    C = math.hypot(a, b2)
    H = math.degrees(math.atan2(b2, a)) % 360
    return L, C, H


def _oklch_to_hex(L: float, C: float, H: float) -> str:
    a = C * math.cos(math.radians(H))
    b = C * math.sin(math.radians(H))
    l = L + 0.3963377774 * a + 0.2158037573 * b
    m = L - 0.1055613458 * a - 0.0638541728 * b
    s = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l ** 3, m ** 3, s ** 3
    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    bb = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    out = []
    for v in (r, g, bb):
        v = min(max(_linear_to_srgb(min(max(v, 0.0), 1.0)), 0.0), 1.0)
        out.append(round(v * 255))
    return "#%02x%02x%02x" % tuple(out)


def _derive(accent: str, floor_l: float, cap_chroma: float) -> str:
    L, C, H = _hex_to_oklch(accent)
    # CSS: oklch(from var(--accent) max(l, floor) min(c, cap) h)
    return _oklch_to_hex(max(L, floor_l), min(C, cap_chroma), H)


INK = _derive(ACCENT, 0.72, 0.18)
FILL = _derive(ACCENT, 0.68, 0.21)


def mix(hex_color: str, other: str, weight: float) -> str:
    """Linear-ish blend of two hex colors, weight=0 keeps hex_color."""
    a = [int(hex_color.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)]
    b = [int(other.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)]
    return "#%02x%02x%02x" % tuple(round(x * (1 - weight) + y * weight) for x, y in zip(a, b))


class Face:
    def __init__(self, path: Path):
        self.font = TTFont(path)
        self.glyphs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        self.hmtx = self.font["hmtx"]
        self.upem = self.font["head"].unitsPerEm

    def advance(self, ch: str, size: float) -> float:
        name = self.cmap.get(ord(ch))
        if name is None:
            return size * 0.5
        return self.hmtx[name][0] * size / self.upem

    def width(self, s: str, size: float, spacing: float = 0.0) -> float:
        w = sum(self.advance(c, size) for c in s)
        return w + spacing * max(len(s) - 1, 0)

    def outline(self, s: str, size: float, spacing: float = 0.0) -> tuple[str, float]:
        scale = size / self.upem
        x = 0.0
        chunks = []
        for ch in s:
            name = self.cmap.get(ord(ch))
            if name is not None:
                pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
                self.glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x, 0)))
                d = pen.getCommands()
                if d:
                    chunks.append(d)
            x += self.advance(ch, size) + spacing
        return " ".join(chunks), x - (spacing if s else 0.0)


_FACES: dict[tuple[str, int], Face] = {}


def face(family: str, weight: int) -> Face:
    key = (family, weight)
    if key not in _FACES:
        _FACES[key] = Face(FONT_DIR / f"{family}-{weight}.ttf")
    return _FACES[key]


TITLE = "Raleway"
BODY = "Inter"


def text(
    s: str,
    x: float,
    y: float,
    size: float,
    *,
    fam: str = BODY,
    weight: int = 400,
    fill: str = TEXT,
    anchor: str = "start",
    spacing: float = 0.0,
    skew: float = 0.0,
    opacity: float | None = None,
) -> tuple[str, float]:
    """Render text as an outlined <path>; returns (element, width)."""
    f = face(fam, weight)
    d, w = f.outline(s, size, spacing)
    if anchor == "middle":
        x -= w / 2
    elif anchor == "end":
        x -= w
    if not d:
        return "", w
    transform = f"translate({x:.2f} {y:.2f})"
    if skew:
        transform += f" skewX({-abs(skew)})"
    attrs = f'fill="{fill}"'
    if opacity is not None:
        attrs += f' fill-opacity="{opacity}"'
    return f'<path transform="{transform}" d="{d}" {attrs}/>', w


def measure(s: str, size: float, *, fam: str = BODY, weight: int = 400, spacing: float = 0.0) -> float:
    return face(fam, weight).width(s, size, spacing)


def card(w: float, h: float, *, fill: str = PANEL, radius: int = 16, stroke: str = BORDER) -> str:
    return (
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="{radius}" '
        f'fill="{fill}" stroke="{stroke}"/>'
    )


def svg(w: float, h: float, body: list[str], title: str = "") -> str:
    head = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
        f'viewBox="0 0 {w:.0f} {h:.0f}" role="img" aria-label="{title}">'
    )
    # full-bleed backdrop so rounded corners never show the page background
    bleed = f'<rect width="{w:.0f}" height="{h:.0f}" fill="{BG}"/>'
    return "\n".join([head, bleed, *body, "</svg>", ""])


def grid_pattern(w: float, h: float, step: int = 24) -> str:
    """Subtle SNRSUI grid clipped to the card, fading out downwards."""
    gid = f"g{int(w)}x{int(h)}"
    return (
        f'<defs><pattern id="{gid}" width="{step}" height="{step}" patternUnits="userSpaceOnUse">'
        f'<path d="M {step} 0 L 0 0 0 {step}" fill="none" stroke="{GRID}" stroke-width="1"/>'
        f'</pattern>'
        f'<linearGradient id="{gid}f" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="#fff" stop-opacity="0.9"/>'
        f'<stop offset="1" stop-color="#fff" stop-opacity="0.15"/></linearGradient></defs>'
        f'<mask id="{gid}m"><rect width="{w}" height="{h}" rx="16" fill="url(#{gid}f)"/></mask>'
        f'<rect width="{w}" height="{h}" rx="16" fill="url(#{gid})" mask="url(#{gid}m)"/>'
    )


def card_title(w: float, title: str, accent: str, *, sub: str | None = None, y: float = 42) -> list[str]:
    """Card header: accent dot, title (Raleway 800, accent italic tail), optional right sub-label."""
    out = [f'<circle cx="30" cy="{y - 6}" r="5" fill="{INK}"/>']
    t, tw = text(title, 46, y, 19, fam=TITLE, weight=800, fill=TEXT)
    out.append(t)
    if accent:
        a, _ = text(accent, 46 + tw, y, 19, fam=TITLE, weight=800, fill=INK, skew=9)
        out.append(a)
    if sub:
        s, _ = text(sub, w - 30, y - 1, 11, weight=500, fill=MUTED, anchor="end", spacing=0.8)
        out.append(s)
    return out
