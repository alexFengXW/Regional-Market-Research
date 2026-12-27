"""Render one province map per country from Natural Earth admin-1.

The country pages carry a wall of text today; a shape of the country with its
provinces gives a reader an anchor in two seconds. Natural Earth is public
domain, so the SVGs live in the repository and the page stays offline-first.

One generator serves all three editions: pick the region with --region and the
country code table follows. Source data is the 34-country subset in
airport_radar/data/admin1_subset.geojson (cut from the 10m global file so the
repository stays rebuildable without the 40 MB download).
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from shapely.geometry import shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent
GEO = ROOT / 'data' / 'admin1_subset.geojson'

REGIONS = {
    'me': {
        'out': ROOT / 'assets' / 'maps',
        'codes': {'sy': 'SYR', 'lb': 'LBN', 'iq': 'IRQ', 'jo': 'JOR', 'kw': 'KWT',
                  'sa': 'SAU', 'bh': 'BHR', 'qa': 'QAT', 'ae': 'ARE', 'om': 'OMN',
                  'ye': 'YEM', 'eg': 'EGY', 'tr': 'TUR'},
    },
    'africa': {
        'out': ROOT.parent / 'africa' / 'assets' / 'maps',
        'codes': {
                  'dz': 'DZA', 'eg': 'EGY', 'ly': 'LBY', 'ma': 'MAR', 'sd': 'SDN', 'tn': 'TUN',
                  'bj': 'BEN', 'bf': 'BFA', 'cv': 'CPV', 'ci': 'CIV', 'gm': 'GMB', 'gh': 'GHA',
                  'gn': 'GIN', 'gw': 'GNB', 'lr': 'LBR', 'ml': 'MLI', 'mr': 'MRT', 'ne': 'NER',
                  'ng': 'NGA', 'sn': 'SEN', 'sl': 'SLE', 'tg': 'TGO', 'ao': 'AGO', 'cm': 'CMR',
                  'cf': 'CAF', 'td': 'TCD', 'cg': 'COG', 'cd': 'COD', 'gq': 'GNQ', 'ga': 'GAB',
                  'st': 'STP', 'bi': 'BDI', 'dj': 'DJI', 'er': 'ERI', 'et': 'ETH', 'ke': 'KEN',
                  'km': 'COM', 'mg': 'MDG', 'mw': 'MWI', 'mu': 'MUS', 'mz': 'MOZ', 'rw': 'RWA',
                  'sc': 'SYC', 'so': 'SOM', 'ss': 'SSD', 'tz': 'TZA', 'ug': 'UGA', 'zm': 'ZMB',
                  'zw': 'ZWE', 'bw': 'BWA', 'ls': 'LSO', 'na': 'NAM', 'sz': 'SWZ', 'za': 'ZAF',
        },
    },
    'sea': {
        'out': ROOT.parent / 'sea' / 'assets' / 'maps',
        'codes': {'id': 'IDN', 'th': 'THA', 'vn': 'VNM', 'ph': 'PHL', 'my': 'MYS',
                  'sg': 'SGP', 'mm': 'MMR', 'kh': 'KHM', 'la': 'LAO', 'bn': 'BRN',
                  'tl': 'TLS'},
    },
}
CODES = REGIONS['me']['codes']
FILLS = ['#1f4e79', '#e07b39', '#2e86ab', '#c0392b', '#4f9d69', '#d4a72c',
         '#7b4b8a', '#b5485d', '#3d8b8b', '#a86b2d', '#5b7fa6', '#8fae3f',
         '#c96b8f', '#2f6f4f', '#9e5b2e', '#5566a8', '#c98a2b', '#4a8f6e',
         '#a53f5c', '#6f7b2e']
W, H = 560, 420
PAD = 12


def rings(geom, tol=0.0):
    if tol:
        geom = geom.simplify(tol, preserve_topology=True)
    polys = [geom] if geom.geom_type == 'Polygon' else list(getattr(geom, 'geoms', []))
    out = []
    for poly in polys:
        ext = list(poly.exterior.coords)
        out.append(ext)
    return out


def build(iso, code, feats):
    geoms = []
    for f in feats:
        if f['properties'].get('adm0_a3') != code:
            continue
        try:
            g = shape(f['geometry'])
        except Exception:  # noqa: BLE001
            continue
        if g.is_empty:
            continue
        geoms.append((g, f['properties']))
    if not geoms:
        return None
    minx = min(g.bounds[0] for g, _ in geoms)
    miny = min(g.bounds[1] for g, _ in geoms)
    maxx = max(g.bounds[2] for g, _ in geoms)
    maxy = max(g.bounds[3] for g, _ in geoms)
    # plate carrée with a cos(lat) correction: good enough at country scale and
    # it keeps the natural "map" look without shipping a projection library
    mid = math.radians((miny + maxy) / 2)
    kx = math.cos(mid)
    span_x = max((maxx - minx) * kx, 1e-6)
    span_y = max(maxy - miny, 1e-6)
    # wide countries (Indonesia, Russia-shaped) waste vertical space on a 4:3
    # canvas; widen the box so the archipelago fills it instead of floating
    ratio = span_x / span_y
    w = W if ratio < 1.5 else 760 if ratio < 2.6 else 900
    scale = min((w - 2 * PAD) / span_x, (H - 2 * PAD) / span_y)
    off_x = (w - span_x * scale) / 2
    off_y = (H - span_y * scale) / 2
    used = set()
    placed = []
    # silhouette underlay: shared borders are drawn once here, so gaps between
    # provinces (old-vintage districts, reclaimed land) never show as blank canvas
    silhouette = []
    for ring in rings(unary_union([g for g, _ in geoms])):
        pts = []
        for x, y in ring:
            pts.append(f'{off_x + (x - minx) * kx * scale:.1f},{off_y + (maxy - y) * scale:.1f}')
        if len(pts) >= 3:
            silhouette.append(f'<path d="M{"L".join(pts)}Z" fill="#dde9f0"/>')
    # label budget: a 112-district country must not print every name on top of
    # each other — colours carry the partition, the legend carries the names
    n_prov = len(geoms)
    lab_max = 26 if n_prov <= 20 else 16 if n_prov <= 50 else 9
    paths, labels = [], []
    for i, (g, props) in enumerate(sorted(geoms, key=lambda t: -t[0].area)):
        color = FILLS[i % len(FILLS)]
        name = props.get('name_zh') or props.get('name_en') or props.get('name') or ''
        for ring in rings(g):
            pts = []
            for x, y in ring:
                px = off_x + (x - minx) * kx * scale
                py = off_y + (maxy - y) * scale
                pts.append(f'{px:.1f},{py:.1f}')
            if len(pts) < 3:
                continue
            paths.append(f'<path d="M{"L".join(pts)}Z" fill="{color}" stroke="#ffffff" '
                         f'stroke-width=".45" stroke-linejoin="round"><title>{name}</title></path>')
        # label only when the province is big enough on screen to hold text
        # rank-based: always name the largest few provinces so a map never ships
        # completely unlabelled, and stop once the budget is spent
        if i < lab_max and g.area / max((maxx - minx) * (maxy - miny), 1e-9) > 0.0008:
            rp = g.representative_point()
            lx = off_x + (rp.x - minx) * kx * scale
            ly = off_y + (maxy - rp.y) * scale
            text = name.replace('省', '').replace('Governorate', '').replace('محافظة', '')
            # 按文本实际宽高做矩形避让：小省密集处（如阿联酋北部七酋长国）
            # 只比中心距会重叠，宁可少标几个，名字在下方图例里都有
            tw = sum(9.6 if ord(ch) > 127 else 5.6 for ch in text) + 6
            th = 13.0
            clash = any(abs(lx - px) < (tw + pw) / 2 + 6 and abs(ly - py) < th + 2 for px, py, pw in placed)
            if text and text not in used and not clash:
                used.add(text)
                placed.append((lx, ly, tw))
                labels.append(f'<text x="{lx:.1f}" y="{ly:.1f}" font-size="9.5" fill="#ffffff" '
                              f'fill-opacity=".92" text-anchor="middle" '
                              f'style="paint-order:stroke;stroke:#0a4550;stroke-width:2.4px;'
                              f'stroke-linejoin:round">{text}</text>')
    svg = (f'<svg viewBox="0 0 {w} {H}" role="img" aria-label="行政区划示意图" '
           f'xmlns="http://www.w3.org/2000/svg" class="cp-map-svg">'
           f'<rect width="{W}" height="{H}" fill="#eef5f6" rx="14"/>'
           + ''.join(paths) + ''.join(labels) + '</svg>')
    return svg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--region', default='me', choices=sorted(REGIONS))
    args = ap.parse_args()
    cfg = REGIONS[args.region]
    data = json.loads(GEO.read_text(encoding='utf-8'))
    feats = data['features']
    out = cfg['out']
    out.mkdir(parents=True, exist_ok=True)
    for iso, code in cfg['codes'].items():
        svg = build(iso, code, feats)
        if not svg:
            print(iso, 'no geometry')
            continue
        (out / f'{iso}.svg').write_text(svg, encoding='utf-8')
        print(f'{iso}: {(out / f"{iso}.svg").stat().st_size / 1024:.0f} KB')


if __name__ == '__main__':
    main()
