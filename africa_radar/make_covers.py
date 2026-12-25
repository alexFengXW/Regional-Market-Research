"""Draw the locally-owned editorial cover images used on Africa cards.

These are deliberately not scraped photos. The 800×450 JPEGs combine the
African green/gold palette, an Africa silhouette and large airport/project
codes, so the feed still looks complete when offline or when source images
are blocked by Cloudflare.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
GEOJSON = ROOT / "data" / "ne_50m_africa.geojson"
OUT = REPO / "africa" / "thumbs"

WIDTH, HEIGHT = 800, 450
FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_SEMI = r"C:\Windows\Fonts\segoeuisb.ttf"
FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_DISPLAY = r"C:\Windows\Fonts\bahnschrift.ttf"
FONT_MONO = r"C:\Windows\Fonts\consola.ttf"


@lru_cache(maxsize=64)
def _font(path: str, size: int):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def _lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def _gradient_base():
    """Forest-green → emerald linear gradient with a soft warm glow at right."""
    a, b = (7, 35, 27), (16, 92, 67)
    img = Image.new("RGB", (WIDTH, HEIGHT))
    px = img.load()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            t = max(0.0, min(1.0, 0.78 * x / WIDTH + 0.22 * y / HEIGHT))
            c = _lerp(a, b, t)
            # warm gold bloom in the lower-right quadrant
            dx, dy = (x - 696) / 290, (y - 242) / 245
            glow = max(0.0, 1 - (dx * dx + dy * dy)) ** 2
            c = (min(255, round(c[0] + glow * 52)), min(255, round(c[1] + glow * 31)), min(255, round(c[2] + glow * 9)))
            px[x, y] = c
    return img


def _africa_outline(size=300):
    """A pale Africa silhouette on a transparent RGBA canvas."""
    data = json.loads(GEOJSON.read_text(encoding="utf-8"))
    pts = []
    for f in data["features"]:
        if f["properties"].get("iso") in {"CV", "ST", "KM"}:
            continue
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for poly in polys:
            for lon, lat in poly[0]:
                pts.append((lon, lat))
    xmin = min(x for x, _ in pts)
    xmax = max(x for x, _ in pts)
    ymin = min(y for _, y in pts)
    ymax = max(y for _, y in pts)
    pad = 8
    scale = (size - pad * 2) / max(xmax - xmin, ymax - ymin)
    w = int((xmax - xmin) * scale + pad * 2)
    h = int((xmax - ymin) * scale + pad * 2)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for f in data["features"]:
        if f["properties"].get("iso") in {"CV", "ST", "KM"}:
            continue
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for poly in polys:
            ring = poly[0]
            mapped = [
                (pad + (lon - xmin) * scale, pad + (ymax - lat) * scale)
                for lon, lat in ring
            ]
            if len(mapped) >= 3:
                d.polygon(mapped, fill=(215, 241, 223, 44), outline=(238, 214, 155, 78))
    return layer


def _fit_font(text, path, max_width, start, minimum=44):
    size = start
    while size > minimum:
        f = _font(path, size)
        if f.getlength(text) <= max_width:
            return f
        size -= 2
    return _font(path, minimum)


def make_cover(item_key, cover, base=None, outline=None):
    OUT.mkdir(parents=True, exist_ok=True)
    img = (base or _gradient_base()).copy().convert("RGBA")
    # Silhouette as a low-contrast map watermark on the right.
    mark = outline or _africa_outline(300)
    img.alpha_composite(mark, (WIDTH - mark.width - 12, 88))
    d = ImageDraw.Draw(img)
    gold = (244, 206, 121, 255)
    soft_gold = (231, 188, 105, 190)
    cream = (250, 243, 224, 255)
    pale = (195, 225, 211, 235)

    # Geometric accents: fine borders, corner ticks, a gold rule.
    d.line([(44, 40), (92, 40)], fill=gold, width=3)
    d.line([(44, 41), (44, 400)], fill=(230, 191, 113, 95), width=1)
    for x in (720, 742, 764):
        d.line([(x, 44), (x + 8, 36)], fill=(232, 192, 116, 130), width=2)
    d.ellipse((594, 161, 812, 379), outline=(246, 213, 139, 65), width=2)
    d.ellipse((632, 199, 774, 341), outline=(246, 213, 139, 42), width=1)

    d.text((58, 58), "AFRICA MARKET RADAR  /  FIRST EDITION", font=_font(FONT_BOLD, 15), fill=gold)
    code = cover.get("code", "AFRICA")
    d.text((56, 93), code, font=_font(FONT_BOLD, 27), fill=soft_gold)

    line1 = cover.get("line1", "BHS · SCREENING")
    f1 = _fit_font(line1, FONT_DISPLAY, 700, 88, 54)
    d.text((52, 142), line1, font=f1, fill=cream)
    # ensure the display face looks deliberate if Bahnschrift is unavailable
    if f1.path.endswith("bahnschrift.ttf"):
        pass

    line2 = cover.get("line2", "")
    if line2:
        f2 = _fit_font(line2, FONT_BOLD, 640, 29, 20)
        d.text((58, 270), line2, font=f2, fill=(245, 223, 172, 255))

    # bottom strip + closing rule
    d.line([(58, 345), (498, 345)], fill=(239, 195, 111, 170), width=2)
    d.polygon([(500, 339), (512, 345), (500, 351)], fill=(239, 195, 111, 210))
    d.text((58, 365), "BHS  +  PASSENGER SCREENING  ·  12 AFRICAN MARKETS", font=_font(FONT_REG, 13), fill=pale)
    # a quiet bottom-right marker
    d.text((654, 401), "AFRICA / 2026", font=_font(FONT_MONO, 14), fill=(212, 233, 222, 170))
    rgb = img.convert("RGB")
    path = OUT / f"cover-{item_key}.jpg"
    rgb.save(path, "JPEG", quality=88, optimize=True, progressive=True)
    return path


def build_covers(items):
    """Generate all covers declared by curated items; return {item_key: relpath}."""
    base, outline = _gradient_base(), _africa_outline(300)
    made = {}
    for item in items:
        cover = item.get("cover")
        if not cover:
            continue
        make_cover(item["item_key"], cover, base=base, outline=outline)
        made[item["item_key"]] = f"thumbs/cover-{item['item_key']}.jpg"
    return made


if __name__ == "__main__":
    items = []
    for name in ("leads", "tenders", "history", "news"):
        items += json.loads((ROOT / "data" / f"{name}.json").read_text(encoding="utf-8"))
    covers = build_covers(items)
    print(f"Wrote {len(covers)} covers to {OUT}")
