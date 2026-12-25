"""Generate the Africa-region vector identity and country locator maps.

The outlines come from Natural Earth's public-domain 1:50m countries layer.
Run from the repository root:

    python africa_radar/make_assets.py

The script writes into ../africa/assets and ../africa/thumbs/maps.  It is
idempotent and does not touch the Middle East site.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "africa"
GEOJSON = ROOT / "data" / "ne_50m_africa.geojson"

TARGETS = {
    "ZA": ("南非", "South Africa"),
    "KE": ("肯尼亚", "Kenya"),
    "ET": ("埃塞俄比亚", "Ethiopia"),
    "NG": ("尼日利亚", "Nigeria"),
    "GH": ("加纳", "Ghana"),
    "RW": ("卢旺达", "Rwanda"),
    "TZ": ("坦桑尼亚", "Tanzania"),
    "UG": ("乌干达", "Uganda"),
    "SN": ("塞内加尔", "Senegal"),
    "CI": ("科特迪瓦", "Côte d'Ivoire"),
    "MA": ("摩洛哥", "Morocco"),
    "EG": ("埃及", "Egypt"),
}


def _iter_rings(geometry):
    """Yield continental polygon rings, dropping remote sub-Antarctic islands.

    Natural Earth attaches the Prince Edward Islands (-46.96°) to South Africa
    in the country layer. They would make the continent appear smaller and put
    a stray dot under the map, so rings wholly below -36° are omitted. Madagascar
    and all inhabited African islands in the frame remain.
    """
    raw = []
    if geometry["type"] == "Polygon":
        raw = geometry["coordinates"]
    elif geometry["type"] == "MultiPolygon":
        for polygon in geometry["coordinates"]:
            raw.extend(polygon)
    for ring in raw:
        if ring and max(float(p[1]) for p in ring) < -36:
            continue
        yield ring


def _iter_points(feature):
    for ring in _iter_rings(feature["geometry"]):
        yield from ring


def _simplify(points, tolerance):
    """Ramer-Douglas-Peucker simplification in lon/lat degrees."""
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


def _main_features(data):
    # Cape Verde, São Tomé and Comoros pull a continent silhouette far out of
    # shape; leave them as tiny dots in the badge instead of reshaping Africa.
    excluded = {"CV", "ST", "KM"}
    return [f for f in data["features"] if f["properties"].get("iso") not in excluded]


def _bounds(features):
    xs, ys = [], []
    for f in features:
        for lon, lat in _iter_points(f):
            xs.append(lon)
            ys.append(lat)
    return min(xs), max(xs), min(ys), max(ys)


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
        parts.append(
            "M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in xy) + "Z"
        )
    return "".join(parts)


def _project_badge(lon, lat):
    # Africa (mainland + Madagascar) occupies roughly 69° x 72°.
    return 256 + (lon - 17.0) * 3.12, 221 - (lat - 1.0) * 3.12


def _ticks():
    out = []
    for i in range(48):
        a = 2 * math.pi * i / 48
        r1, r2 = 245, 251 if i % 4 else 254
        x1, y1 = 256 + r1 * math.cos(a), 256 + r1 * math.sin(a)
        x2, y2 = 256 + r2 * math.cos(a), 256 + r2 * math.sin(a)
        out.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            'stroke="#EBC878" stroke-opacity=".38" stroke-width="1.3"/>'
        )
    return "".join(out)


def badge(data):
    features = _main_features(data)
    paths_other, paths_target = [], []
    for f in features:
        iso = (f["properties"].get("iso") or "").upper()
        d = _svg_path(f, _project_badge, tolerance=0.11)
        if not d:
            continue
        if iso in TARGETS:
            paths_target.append(
                f'<path d="{d}" fill="url(#gold)" stroke="#F8E5AC" '
                'stroke-width="1.15" stroke-linejoin="round"/>'
            )
        else:
            paths_other.append(
                f'<path d="{d}" fill="url(#land)" stroke="#0B3324" '
                'stroke-width=".7" stroke-opacity=".6" stroke-linejoin="round"/>'
            )
    # Add three tiny ocean dots for Cape Verde / São Tomé / Comoros.
    island_dots = [
        (153, 223, 2.1),
        (205, 276, 1.6),
        (369, 286, 1.9),
    ]
    dots = "".join(
        f'<circle cx="{x}" cy="{y}" r="{r}" fill="#E9C06D" fill-opacity=".8"/>'
        for x, y, r in island_dots
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512" role="img" aria-labelledby="title desc">
<title id="title">非洲 12 国区域标识</title>
<desc id="desc">非洲大陆轮廓，12 个优先市场以金色标出</desc>
<defs>
  <radialGradient id="bg" cx="36%" cy="24%" r="88%">
    <stop offset="0" stop-color="#206B50"/><stop offset=".58" stop-color="#0E4432"/><stop offset="1" stop-color="#07281E"/>
  </radialGradient>
  <linearGradient id="land" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#86D3AE"/><stop offset=".55" stop-color="#54AD87"/><stop offset="1" stop-color="#2C8666"/>
  </linearGradient>
  <linearGradient id="gold" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#F9E2A0"/><stop offset=".5" stop-color="#EAB954"/><stop offset="1" stop-color="#C89032"/>
  </linearGradient>
  <radialGradient id="halo" cx="50%" cy="50%" r="50%">
    <stop offset="0" stop-color="#F4CC6B" stop-opacity=".21"/><stop offset="1" stop-color="#F4CC6B" stop-opacity="0"/>
  </radialGradient>
</defs>
<circle cx="256" cy="256" r="252" fill="url(#bg)"/>
<circle cx="256" cy="256" r="252" fill="none" stroke="#EAC575" stroke-opacity=".42" stroke-width="2"/>
{_ticks()}
<circle cx="256" cy="256" r="188" fill="none" stroke="#F1CB73" stroke-opacity=".18" stroke-width="1.4" stroke-dasharray="2 8"/>
<circle cx="256" cy="256" r="142" fill="none" stroke="#F1CB73" stroke-opacity=".14" stroke-width="1.4" stroke-dasharray="2 8"/>
<circle cx="256" cy="256" r="96" fill="none" stroke="#F1CB73" stroke-opacity=".12" stroke-width="1.4" stroke-dasharray="2 8"/>
<ellipse cx="256" cy="229" rx="172" ry="158" fill="url(#halo)"/>
<g aria-label="Africa">
{"".join(paths_other)}
{"".join(paths_target)}
{dots}
</g>
<g font-family="Inter, 'Segoe UI', 'Microsoft YaHei', sans-serif" text-anchor="middle">
  <text x="256" y="90" fill="#F0C772" font-size="12" font-weight="700" letter-spacing="4.2">PTERIS · AFRICA</text>
  <text x="256" y="407" fill="#FAF1DD" font-size="27" font-weight="700" letter-spacing="7.5">AFRICA</text>
  <text x="256" y="435" fill="#E5C27A" font-size="12" font-weight="600" letter-spacing="2.6">12 MARKETS · BHS RADAR</text>
  <path d="M206 448h100" stroke="#E8BA5C" stroke-opacity=".55" stroke-width="1"/>
  <text x="256" y="467" fill="#BFDCCB" font-size="10.5" font-weight="600" letter-spacing="1.8">EMERALD · GOLD · SAGE</text>
</g>
</svg>
'''


def hero():
    """Editorial, low-contrast backdrop that sits behind the hero copy."""
    contours = []
    for i in range(7):
        y = 148 + i * 24
        contours.append(
            f'<path d="M360 {y} C480 {y-94} 668 {y-110} 910 {y+6}" '
            'fill="none" stroke="#F3CF79" stroke-opacity=".11" stroke-width="1.2"/>'
        )
    sparkles = []
    random_points = [
        (520, 227), (574, 190), (633, 246), (688, 149), (742, 204),
        (795, 120), (826, 270), (870, 179), (906, 235), (594, 314),
        (720, 317), (844, 318), (912, 103),
    ]
    for x, y in random_points:
        sparkles.append(
            f'<circle cx="{x}" cy="{y}" r="1.6" fill="#F4D27D" fill-opacity=".38"/>'
        )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="380" viewBox="0 0 960 380">
<defs>
  <linearGradient id="ribbon" x1="0" y1="0" x2="960" y2="0" gradientUnits="userSpaceOnUse">
    <stop stop-color="#E8B954" stop-opacity="0"/><stop offset=".38" stop-color="#E8B954" stop-opacity=".33"/>
    <stop offset=".78" stop-color="#F4D27D" stop-opacity=".13"/><stop offset="1" stop-color="#F4D27D" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="jade" x1="0" y1="0" x2="960" y2="0" gradientUnits="userSpaceOnUse">
    <stop stop-color="#68C39B" stop-opacity="0"/><stop offset=".45" stop-color="#5AB48E" stop-opacity=".35"/>
    <stop offset="1" stop-color="#5AB48E" stop-opacity="0"/>
  </linearGradient>
  <radialGradient id="sun" cx="50%" cy="50%" r="50%">
    <stop stop-color="#F0C35D" stop-opacity=".24"/><stop offset=".7" stop-color="#F0C35D" stop-opacity=".06"/><stop offset="1" stop-color="#F0C35D" stop-opacity="0"/>
  </radialGradient>
</defs>
<circle cx="711" cy="183" r="156" fill="url(#sun)"/>
<circle cx="711" cy="183" r="119" fill="none" stroke="#EAC36D" stroke-opacity=".17" stroke-width="1.3"/>
<circle cx="711" cy="183" r="146" fill="none" stroke="#EAC36D" stroke-opacity=".10" stroke-width="1.3" stroke-dasharray="2 9"/>
{"".join(contours)}
<path d="M318 330 C505 167 644 399 1200 145" fill="none" stroke="url(#ribbon)" stroke-width="52" stroke-linecap="round"/>
<path d="M346 344 C503 194 650 410 1180 180" fill="none" stroke="url(#jade)" stroke-width="9" stroke-linecap="round"/>
<path d="M312 300 C470 143 714 343 1020 185" fill="none" stroke="#F1CD76" stroke-opacity=".18" stroke-width="1.5"/>
{"".join(sparkles)}
</svg>
'''


def continent_map(data):
    """Large solid-colour Africa map for the new wide hero, in site colours."""
    features = _main_features(data)
    lon_min, lon_max, lat_min, lat_max = _bounds(features)
    side = 1000
    pad = 18
    scale = (side - pad * 2) / max(lon_max - lon_min, lat_max - lat_min)

    def project(lon, lat):
        return (
            side / 2 + (lon - (lon_min + lon_max) / 2) * scale,
            side / 2 - (lat - (lat_min + lat_max) / 2) * scale,
        )

    plain, focus = [], []
    for f in features:
        fid = (f["properties"].get("iso") or "").upper()
        d = _svg_path(f, project, tolerance=0.06)
        if not d:
            continue
        if fid in TARGETS:
            focus.append(
                f'<path d="{d}" fill="#d5a446" fill-opacity=".92" stroke="#ffe5a8" '
                'stroke-width="1.6" stroke-linejoin="round"/>'
            )
        else:
            plain.append(
                f'<path d="{d}" fill="#0b4b39" stroke="#6fc6a4" stroke-opacity=".78" '
                'stroke-width="1.35" stroke-linejoin="round"/>'
            )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" '
        'role="img" aria-label="非洲 12 国示意地图">'
        '<g>' + "".join(plain) + "".join(focus) + "</g></svg>"
    )


def continent_map_wide(data):
    """Wide (950×749) title-page map for the four non-home pages.

    Matches the Middle East sub-page banner: same aspect ratio as
    region-map-me-wide.svg, positioned at the right edge by the shared CSS.
    The continent is centred a little right so the headline stays clear.
    """
    features = _main_features(data)
    lon_min, lon_max, lat_min, lat_max = _bounds(features)
    scale = (749 - 34) / max(lon_max - lon_min, lat_max - lat_min)
    cx, cy = 592.0, 374.5

    def project(lon, lat):
        return (
            cx + (lon - (lon_min + lon_max) / 2) * scale,
            cy - (lat - (lat_min + lat_max) / 2) * scale,
        )

    plain, focus = [], []
    for f in features:
        fid = (f["properties"].get("iso") or "").upper()
        d = _svg_path(f, project, tolerance=0.07)
        if not d:
            continue
        if fid in TARGETS:
            focus.append(
                f'<path d="{d}" fill="#d5a446" fill-opacity=".92" stroke="#ffe5a8" '
                'stroke-width="1.45" stroke-linejoin="round"/>'
            )
        else:
            plain.append(
                f'<path d="{d}" fill="#0b4b39" stroke="#6fc6a4" stroke-opacity=".78" '
                'stroke-width="1.25" stroke-linejoin="round"/>'
            )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 950 749" '
        'role="img" aria-label="非洲 12 国示意地图">'
        '<g>' + "".join(plain) + "".join(focus) + "</g></svg>"
    )


def locator(data, iso):
    """A locator card for one of the twelve focus markets."""
    name_zh, name_en = TARGETS[iso]
    # Use a generous map area with room for editorial labels.
    def project(lon, lat):
        return 380 + (lon - 17.5) * 4.65, 252 - (lat - 0.5) * 4.65

    other, target = [], []
    for f in data["features"]:
        fid = (f["properties"].get("iso") or "").upper()
        d = _svg_path(f, project, tolerance=0.08)
        if not d:
            continue
        if fid == iso:
            target.append(
                f'<path d="{d}" fill="url(#gold)" stroke="#80571A" stroke-width="1.6" '
                'stroke-linejoin="round" filter="url(#shadow)"><title>'
                f'{name_zh}</title></path>'
            )
        elif fid in TARGETS:
            other.append(
                f'<path d="{d}" fill="#8CC6AA" stroke="#F8FBF6" stroke-width="1.05" '
                'stroke-linejoin="round"/>'
            )
        else:
            other.append(
                f'<path d="{d}" fill="#CDE0D3" stroke="#F8FBF6" stroke-width="1.05" '
                'stroke-linejoin="round"/>'
            )
    grid = []
    for x in range(70, 780, 70):
        grid.append(f'<line x1="{x}" y1="56" x2="{x}" y2="439" stroke="#6FA68D" stroke-opacity=".12"/>')
    for y in range(75, 440, 64):
        grid.append(f'<line x1="48" y1="{y}" x2="780" y2="{y}" stroke="#6FA68D" stroke-opacity=".12"/>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" class="cp-map-svg" viewBox="0 0 780 470" role="img" aria-labelledby="m-title-{iso}">
<title id="m-title-{iso}">{name_zh}在非洲的位置</title>
<defs>
  <linearGradient id="paper" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#F6FAF4"/><stop offset="1" stop-color="#EDF5EC"/></linearGradient>
  <linearGradient id="gold" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#F4D482"/><stop offset="1" stop-color="#D59B3D"/></linearGradient>
  <filter id="shadow" x="-15%" y="-15%" width="130%" height="130%"><feDropShadow dx="0" dy="3" stdDeviation="3" flood-color="#694416" flood-opacity=".34"/></filter>
</defs>
<rect x="1" y="1" width="778" height="468" rx="18" fill="url(#paper)" stroke="#D7E5D8"/>
{"".join(grid)}
<g opacity=".95">
{"".join(other)}
{"".join(target)}
</g>
<g font-family="Inter, 'Segoe UI', 'Microsoft YaHei', sans-serif">
  <text x="36" y="40" fill="#0D7354" font-size="11.5" font-weight="800" letter-spacing="2.3">AFRICA · MARKET LOCATOR</text>
  <circle cx="627" cy="31" r="4.5" fill="#D7A043"/>
  <text x="640" y="35" fill="#486C5D" font-size="11.5" font-weight="600">本期目标市场</text>
  <text x="36" y="70" fill="#5D7A6E" font-size="11.5">{" · ".join([name_zh, name_en])}</text>
  <path d="M36 447h708" stroke="#C4D8C8" stroke-width="1"/>
  <text x="36" y="462" fill="#7B9588" font-size="10.5">Natural Earth 1:50m · 仅作市场定位，不构成边界立场</text>
</g>
</svg>
'''


def main():
    (OUT / "assets").mkdir(parents=True, exist_ok=True)
    (OUT / "thumbs" / "maps").mkdir(parents=True, exist_ok=True)
    data = json.loads(GEOJSON.read_text(encoding="utf-8"))
    (OUT / "assets" / "region-africa.svg").write_text(badge(data), encoding="utf-8")
    (OUT / "assets" / "hero-africa.svg").write_text(hero(), encoding="utf-8")
    (OUT / "assets" / "region-map-africa.svg").write_text(continent_map(data), encoding="utf-8")
    (OUT / "assets" / "region-map-africa-wide.svg").write_text(continent_map_wide(data), encoding="utf-8")
    for iso, (_, _) in TARGETS.items():
        (OUT / "thumbs" / "maps" / f"{iso.lower()}.svg").write_text(
            locator(data, iso), encoding="utf-8"
        )
    print("Wrote theme assets and", len(TARGETS), "locator maps ->", OUT)


if __name__ == "__main__":
    main()
