"""Generate the Southeast-Asia region vector identity and country locator maps.

Outlines come from Natural Earth's public-domain 1:50m countries layer
(11 focus markets only, clipped to the region).  Run from the repo root:

    python sea_radar/make_assets.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "sea"
GEOJSON = ROOT / "data" / "ne_50m_sea.geojson"

TARGETS = {
    "ID": ("印度尼西亚", "Indonesia"),
    "TH": ("泰国", "Thailand"),
    "VN": ("越南", "Vietnam"),
    "PH": ("菲律宾", "Philippines"),
    "MY": ("马来西亚", "Malaysia"),
    "SG": ("新加坡", "Singapore"),
    "MM": ("缅甸", "Myanmar"),
    "KH": ("柬埔寨", "Cambodia"),
    "LA": ("老挝", "Laos"),
    "BN": ("文莱", "Brunei"),
    "TL": ("东帝汶", "Timor-Leste"),
}

LON0, LON1, LAT0, LAT1 = 92.18, 140.98, -10.91, 28.52
CX_LON, CX_LAT = (LON0 + LON1) / 2, (LAT0 + LAT1) / 2
SPAN = max(LON1 - LON0, LAT1 - LAT0)

OCEAN = "#1a5b86"
LAND = "#22688f"
LAND_STROKE = "#6bb4d2"
FOCUS = "#e0b26a"
FOCUS_STROKE = "#ffdc9f"


def _iter_rings(geometry):
    raw = []
    if geometry["type"] == "Polygon":
        raw = geometry["coordinates"]
    elif geometry["type"] == "MultiPolygon":
        for polygon in geometry["coordinates"]:
            raw.extend(polygon)
    for ring in raw:
        yield ring


def _simplify(points, tolerance):
    if len(points) < 4:
        return points
    a, b = points[0], points[-1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    denom = dx * dx + dy * dy
    index, dmax = 0, 0.0
    for i in range(1, len(points) - 1):
        px, py = points[i]
        if denom == 0:
            d = (px - a[0]) ** 2 + (py - a[1]) ** 2
        else:
            t = max(0.0, min(1.0, ((px - a[0]) * dx + (py - a[1]) * dy) / denom))
            d = (px - a[0] - t * dx) ** 2 + (py - a[1] - t * dy) ** 2
        if d > dmax:
            index, dmax = i, d
    if dmax > tolerance * tolerance:
        left = _simplify(points[: index + 1], tolerance)
        right = _simplify(points[index:], tolerance)
        return left[:-1] + right
    return [a, b]


def _svg_path(feature, project, tolerance=0.08, min_points=4):
    parts = []
    for ring in _iter_rings(feature["geometry"]):
        if len(ring) < min_points:
            continue
        pts = [(float(p[0]), float(p[1])) for p in ring]
        pts = _simplify(pts, tolerance)
        if len(pts) < 3:
            continue
        xy = [project(lon, lat) for lon, lat in pts]
        parts.append("M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in xy) + "Z")
    return "".join(parts)


def _ticks(cx=256, r1=245):
    out = []
    for i in range(48):
        a = 2 * math.pi * i / 48
        r2 = 251 if i % 4 else 254
        out.append(
            f'<line x1="{cx + r1 * math.cos(a):.1f}" y1="{cx + r1 * math.sin(a):.1f}" '
            f'x2="{cx + r2 * math.cos(a):.1f}" y2="{cx + r2 * math.sin(a):.1f}" '
            'stroke="#f0cf8e" stroke-opacity=".34" stroke-width="1.3"/>'
        )
    return "".join(out)


def _project_badge(lon, lat):
    s = 6.15
    return 256 + (lon - CX_LON) * s, 256 - (lat - CX_LAT) * s


def badge(data):
    target, other = [], []
    for f in data["features"]:
        iso = (f["properties"].get("iso") or "").upper()
        d = _svg_path(f, _project_badge, tolerance=0.09)
        if not d:
            continue
        if iso in TARGETS:
            target.append(
                f'<path d="{d}" fill="url(#sand)" stroke="{FOCUS_STROKE}" '
                'stroke-width="1.1" stroke-linejoin="round"/>'
            )
        else:
            other.append(
                f'<path d="{d}" fill="url(#land)" stroke="#154a72" '
                'stroke-width=".7" stroke-opacity=".55" stroke-linejoin="round"/>'
            )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512" role="img" aria-labelledby="title desc">
<title id="title">东南亚 11 国区域标识</title>
<desc id="desc">东南亚轮廓，11 个优先市场以暖沙色标出</desc>
<defs>
  <radialGradient id="bg" cx="36%" cy="24%" r="88%">
    <stop offset="0" stop-color="#256f99"/><stop offset=".58" stop-color="#0c3550"/><stop offset="1" stop-color="#061d2d"/>
  </radialGradient>
  <linearGradient id="land" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#4fa3b8"/><stop offset=".55" stop-color="#2c7c93"/><stop offset="1" stop-color="#175f77"/>
  </linearGradient>
  <linearGradient id="sand" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#f7e3b6"/><stop offset=".5" stop-color="#e8c27a"/><stop offset="1" stop-color="#c99a54"/>
  </linearGradient>
  <radialGradient id="halo" cx="50%" cy="50%" r="50%">
    <stop offset="0" stop-color="#e8c27a" stop-opacity=".18"/><stop offset="1" stop-color="#e8c27a" stop-opacity="0"/>
  </radialGradient>
</defs>
<circle cx="256" cy="256" r="252" fill="url(#bg)"/>
<circle cx="256" cy="256" r="252" fill="none" stroke="#e8c27a" stroke-opacity=".4" stroke-width="2"/>
{_ticks()}
<circle cx="256" cy="256" r="188" fill="none" stroke="#f0cf8e" stroke-opacity=".16" stroke-width="1.4" stroke-dasharray="2 8"/>
<circle cx="256" cy="256" r="142" fill="none" stroke="#f0cf8e" stroke-opacity=".13" stroke-width="1.4" stroke-dasharray="2 8"/>
<ellipse cx="256" cy="243" rx="176" ry="150" fill="url(#halo)"/>
<g aria-label="Southeast Asia">
{"".join(other)}
{"".join(target)}
</g>
<g font-family="Inter, 'Segoe UI', 'Microsoft YaHei', sans-serif" text-anchor="middle">
  <text x="256" y="78" fill="#e8c27a" font-size="11.5" font-weight="700" letter-spacing="4.2">PTERIS · SOUTHEAST ASIA</text>
  <text x="256" y="424" fill="#faf3e2" font-size="26" font-weight="700" letter-spacing="4.6">SOUTHEAST ASIA</text>
  <text x="256" y="450" fill="#e8c27a" font-size="12" font-weight="600" letter-spacing="2.4">11 MARKETS · BHS RADAR</text>
  <path d="M206 462h100" stroke="#e8ba5c" stroke-opacity=".5" stroke-width="1"/>
  <text x="256" y="481" fill="#b7d4de" font-size="10.5" font-weight="600" letter-spacing="1.6">DEEP SEA · PEACOCK · SAND</text>
</g>
</svg>
'''


def hero():
    contours = []
    for i in range(7):
        y = 148 + i * 24
        contours.append(
            f'<path d="M360 {y} C480 {y-94} 668 {y-110} 910 {y+6}" '
            'fill="none" stroke="#e8c27a" stroke-opacity=".10" stroke-width="1.2"/>'
        )
    sparkles = "".join(
        f'<circle cx="{x}" cy="{y}" r="1.6" fill="#f2d79c" fill-opacity=".36"/>'
        for x, y in [(520, 227), (574, 190), (633, 246), (688, 149), (742, 204),
                     (795, 120), (826, 270), (870, 179), (906, 235), (594, 314),
                     (720, 317), (844, 318), (912, 103)]
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="380" viewBox="0 0 960 380">
<defs>
  <linearGradient id="ribbon" x1="0" y1="0" x2="960" y2="0" gradientUnits="userSpaceOnUse">
    <stop stop-color="#e8c27a" stop-opacity="0"/><stop offset=".38" stop-color="#e8c27a" stop-opacity=".30"/>
    <stop offset=".78" stop-color="#f7e3b6" stop-opacity=".12"/><stop offset="1" stop-color="#f7e3b6" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="jade" x1="0" y1="0" x2="960" y2="0" gradientUnits="userSpaceOnUse">
    <stop stop-color="#0e7c6b" stop-opacity="0"/><stop offset=".45" stop-color="#2aa08a" stop-opacity=".42"/>
    <stop offset="1" stop-color="#2aa08a" stop-opacity="0"/>
  </linearGradient>
  <radialGradient id="sun" cx="50%" cy="50%" r="50%">
    <stop stop-color="#e8c27a" stop-opacity=".2"/><stop offset=".7" stop-color="#e8c27a" stop-opacity=".05"/><stop offset="1" stop-color="#e8c27a" stop-opacity="0"/>
  </radialGradient>
</defs>
<circle cx="711" cy="183" r="156" fill="url(#sun)"/>
<circle cx="711" cy="183" r="119" fill="none" stroke="#e8c27a" stroke-opacity=".15" stroke-width="1.3"/>
<circle cx="711" cy="183" r="146" fill="none" stroke="#e8c27a" stroke-opacity=".09" stroke-width="1.3" stroke-dasharray="2 9"/>
{"".join(contours)}
<path d="M318 330 C505 167 644 399 1200 145" fill="none" stroke="url(#ribbon)" stroke-width="52" stroke-linecap="round"/>
<path d="M346 344 C503 194 650 410 1180 180" fill="none" stroke="url(#jade)" stroke-width="9" stroke-linecap="round"/>
<path d="M312 300 C470 143 714 343 1020 185" fill="none" stroke="#f0cf8e" stroke-opacity=".16" stroke-width="1.5"/>
{sparkles}
</svg>
'''


def continent_map(data):
    scale = (1000 - 36) / SPAN

    def project(lon, lat):
        return 500 + (lon - CX_LON) * scale, 500 - (lat - CX_LAT) * scale

    plain, focus = [], []
    for f in data["features"]:
        iso = (f["properties"].get("iso") or "").upper()
        d = _svg_path(f, project, tolerance=0.05)
        if not d:
            continue
        if iso in TARGETS:
            focus.append(
                f'<path d="{d}" fill="{FOCUS}" fill-opacity=".92" stroke="{FOCUS_STROKE}" '
                'stroke-width="1.6" stroke-linejoin="round"/>'
            )
        else:
            plain.append(
                f'<path d="{d}" fill="{LAND}" stroke="{LAND_STROKE}" stroke-opacity=".7" '
                'stroke-width="1.3" stroke-linejoin="round"/>'
            )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" '
        'role="img" aria-label="东南亚 11 国示意地图">'
        '<g>' + "".join(plain) + "".join(focus) + "</g></svg>"
    )


def continent_map_wide(data):
    scale = (749 - 34) / SPAN
    cx, cy = 560.0, 374.5

    def project(lon, lat):
        return cx + (lon - CX_LON) * scale, cy - (lat - CX_LAT) * scale

    plain, focus = [], []
    for f in data["features"]:
        iso = (f["properties"].get("iso") or "").upper()
        d = _svg_path(f, project, tolerance=0.06)
        if not d:
            continue
        if iso in TARGETS:
            focus.append(
                f'<path d="{d}" fill="{FOCUS}" fill-opacity=".92" stroke="{FOCUS_STROKE}" '
                'stroke-width="1.45" stroke-linejoin="round"/>'
            )
        else:
            plain.append(
                f'<path d="{d}" fill="{LAND}" stroke="{LAND_STROKE}" stroke-opacity=".7" '
                'stroke-width="1.2" stroke-linejoin="round"/>'
            )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 950 749" '
        'role="img" aria-label="东南亚 11 国示意地图">'
        '<g>' + "".join(plain) + "".join(focus) + "</g></svg>"
    )


def locator(data, iso):
    name_zh, name_en = TARGETS[iso]
    scale = 10.15
    cx, cy = 390.0, 250.0

    def project(lon, lat):
        return cx + (lon - CX_LON) * scale, cy - (lat - CX_LAT) * scale

    other, target = [], []
    for f in data["features"]:
        fid = (f["properties"].get("iso") or "").upper()
        d = _svg_path(f, project, tolerance=0.06)
        if not d:
            continue
        if fid == iso:
            target.append(
                f'<path d="{d}" fill="url(#sand)" stroke="#8a6631" stroke-width="1.6" '
                f'stroke-linejoin="round" filter="url(#shadow)"><title>{name_zh}</title></path>'
            )
        elif fid in TARGETS:
            other.append(
                f'<path d="{d}" fill="#7fb6c4" stroke="#f7fbfd" stroke-width="1.05" '
                'stroke-linejoin="round"/>'
            )
        else:
            other.append(
                f'<path d="{d}" fill="#c3d8de" stroke="#f7fbfd" stroke-width="1.05" '
                'stroke-linejoin="round"/>'
            )
    grid = []
    for x in range(60, 780, 72):
        grid.append(f'<line x1="{x}" y1="56" x2="{x}" y2="439" stroke="#7cc0d8" stroke-opacity=".12"/>')
    for y in range(75, 440, 64):
        grid.append(f'<line x1="36" y1="{y}" x2="780" y2="{y}" stroke="#7cc0d8" stroke-opacity=".12"/>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" class="cp-map-svg" viewBox="0 0 780 470" role="img" aria-labelledby="m-title-{iso}">
<title id="m-title-{iso}">{name_zh}在东南亚的位置</title>
<defs>
  <linearGradient id="paper" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#f4f9fb"/><stop offset="1" stop-color="#eaf2f6"/></linearGradient>
  <linearGradient id="sand" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#f7e3b6"/><stop offset="1" stop-color="#d3a35c"/></linearGradient>
  <filter id="shadow" x="-15%" y="-15%" width="130%" height="130%"><feDropShadow dx="0" dy="3" stdDeviation="3" flood-color="#6b4c1e" flood-opacity=".32"/></filter>
</defs>
<rect x="1" y="1" width="778" height="468" rx="18" fill="url(#paper)" stroke="#d3e2e8"/>
{"".join(grid)}
<g opacity=".95">
{"".join(other)}
{"".join(target)}
</g>
<g font-family="Inter, 'Segoe UI', 'Microsoft YaHei', sans-serif">
  <text x="36" y="40" fill="#0a5570" font-size="11.5" font-weight="800" letter-spacing="2.2">SOUTHEAST ASIA · MARKET LOCATOR</text>
  <circle cx="617" cy="31" r="4.5" fill="#d3a35c"/>
  <text x="630" y="35" fill="#456b7a" font-size="11.5" font-weight="600">本期目标市场</text>
  <text x="36" y="70" fill="#5b7885" font-size="11.5">{" · ".join([name_zh, name_en])}</text>
  <path d="M36 447h708" stroke="#c6d9e0" stroke-width="1"/>
  <text x="36" y="462" fill="#7b939d" font-size="10.5">Natural Earth 1:50m · 仅作市场定位，不构成边界立场</text>
</g>
</svg>
'''


def main():
    (OUT / "assets").mkdir(parents=True, exist_ok=True)
    (OUT / "thumbs" / "maps").mkdir(parents=True, exist_ok=True)
    data = json.loads(GEOJSON.read_text(encoding="utf-8"))
    (OUT / "assets" / "region-sea.svg").write_text(badge(data), encoding="utf-8")
    (OUT / "assets" / "hero-sea.svg").write_text(hero(), encoding="utf-8")
    (OUT / "assets" / "region-map-sea.svg").write_text(continent_map(data), encoding="utf-8")
    (OUT / "assets" / "region-map-sea-wide.svg").write_text(continent_map_wide(data), encoding="utf-8")
    for iso in TARGETS:
        (OUT / "thumbs" / "maps" / f"{iso.lower()}.svg").write_text(locator(data, iso), encoding="utf-8")
    print("Wrote theme assets and", len(TARGETS), "locator maps ->", OUT)


if __name__ == "__main__":
    main()
