# -*- coding: utf-8 -*-
"""中东区域徽标与 hero 底图的唯一生成源。

徽标 = 12 国真实边界（Natural Earth 1:10m，按 iso_a2 dissolve）+ 雷达同心环 + 扫描扇区 + 圆心。
输出：
  assets/region-me.svg          512 圆盘徽标（对外/深底使用）
  assets/region-me-mark.svg     透明底线稿（叠进 hero 大图）
  assets/region-me.png          1024 PNG
  hero-{home,leads,tenders,economy,history}.svg  带区域水印的页头底图
用法：python make_region_mark.py
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GEO = Path('C:/Users/Alexf/.wpscomate/agent/workspace/.scratch/'
           '2268a673-5f29-44f8-b981-60b17e31d7b9/geo/admin1_10m.geojson')
ISO = ['SA', 'YE', 'OM', 'AE', 'QA', 'BH', 'KW', 'IQ', 'JO', 'SY', 'LB', 'CY']
SAND, CLAY, LIME, DEEP = '#DCC79E', '#C1703A', '#DCE01F', '#082E39'


def build_paths():
    """按国投影并简化，输出 300×300 视口内的 path d。"""
    import geopandas as gpd
    from shapely.ops import unary_union

    g = gpd.read_file(GEO)
    g = g[g['iso_a2'].isin(ISO)].to_crs(3857)
    un = unary_union(g.geometry)
    minx, miny, maxx, maxy = un.bounds
    s = min(272 / (maxx - minx), 272 / (maxy - miny))
    ox, oy = (300 - (maxx - minx) * s) / 2, (300 - (maxy - miny) * s) / 2

    def d_of(geom):
        polys = list(geom.geoms) if hasattr(geom, 'geoms') else [geom]
        out = []
        for poly in polys:
            for ring in [poly.exterior] + list(poly.interiors):
                pts = [((x - minx) * s + ox, 300 - ((y - miny) * s + oy)) for x, y in ring.coords]
                out.append('M' + ' '.join(f'{x:.1f},{y:.1f}' for x, y in pts) + 'Z')
        return ''.join(out)

    return {iso: d_of(unary_union(g[g.iso_a2 == iso].geometry).simplify(3500, preserve_topology=True))
            for iso in ISO}


def ticks(cx=256, cy=256, r1=243, r2=251, step=15, color=SAND, op=.30):
    out = []
    for deg in range(0, 360, step):
        a = math.radians(deg)
        x1, y1 = cx + r1 * math.cos(a), cy + r1 * math.sin(a)
        x2, y2 = cx + r2 * math.cos(a), cy + r2 * math.sin(a)
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                   f'stroke="{color}" stroke-opacity="{op}" stroke-width="1"/>')
    return ''.join(out)


def sweep_fan(cx, cy, r, lead, spread, peak, slices=12):
    """雷达扫描扇形：前缘向后铺 slices 条扇片，透明度按角度衰减，形成渐隐尾迹。"""
    out, step = [], spread / slices
    for i in range(slices):
        a1, a2 = math.radians(lead - i * step), math.radians(lead - (i + 1) * step)
        x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
        x2, y2 = cx + r * math.cos(a2), cy + r * math.sin(a2)
        op = peak * (1 - i / slices) ** 1.7
        out.append(f'<path d="M{cx} {cy} L{x1:.1f} {y1:.1f} A{r} {r} 0 0 1 {x2:.1f} {y2:.1f} Z" '
                   f'fill="{LIME}" fill-opacity="{op:.3f}"/>')
    a = math.radians(lead)
    out.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + r * math.cos(a):.1f}" '
               f'y2="{cy + r * math.sin(a):.1f}" stroke="{LIME}" '
               f'stroke-opacity="{min(peak * 2, .6):.2f}" stroke-width="2"/>')
    return ''.join(out)


def composition(paths, line_art=False):
    """返回徽标内部图层（不含外圈底与文字）。"""
    if line_art:
        land_fill, land_op, land_stroke = SAND, '.52', '#F1E7D0'
        ring, ring_op, tick_op = SAND, '.34', '.30'
        peak = .20
        border = 'none'
    else:
        land_fill, land_op, land_stroke = 'url(#land)', '1', DEEP
        ring, ring_op, tick_op = LIME, '.15', '.30'
        peak = .28
        border = 'none'
    g = []
    g.append(f'<circle cx="256" cy="256" r="252" fill="{border}" stroke="{SAND}" '
             f'stroke-opacity="{".35" if not line_art else ".22"}" stroke-width="2"/>')
    g.append(ticks(op=tick_op))
    for r in (196, 150, 104):
        g.append(f'<circle cx="256" cy="256" r="{r}" fill="none" stroke="{ring}" '
                 f'stroke-opacity="{ring_op}" stroke-width="1.5" stroke-dasharray="2 7"/>')
    # 陆地
    g.append(f'<g transform="translate(106 106)" fill="{land_fill}" fill-opacity="{land_op}" '
             f'stroke="{land_stroke}" stroke-width="1" stroke-opacity=".5">')
    for iso in ISO:
        g.append(f'<path d="{paths[iso]}"/>')
    g.append('</g>')
    # 扫描扇形（渐隐尾迹 + 前缘线）
    g.append(sweep_fan(256, 256, 250, -30, 70, peak))
    # 圆心
    g.append(f'<circle cx="256" cy="256" r="12" fill="none" stroke="{LIME}" stroke-opacity=".45" stroke-width="1"/>')
    g.append(f'<circle cx="256" cy="256" r="5.5" fill="{LIME}"/>')
    return ''.join(g)


def badge(paths):
    inner = composition(paths)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
<defs>
 <radialGradient id="bg" cx="36%" cy="28%" r="84%"><stop stop-color="#12525F"/><stop offset="1" stop-color="#082E39"/></radialGradient>
 <linearGradient id="land" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#E6D5B0"/><stop offset="1" stop-color="#C7A468"/></linearGradient>
 </defs>
<circle cx="256" cy="256" r="252" fill="url(#bg)"/>
{inner}
<g font-family="Inter, 'Segoe UI', 'Microsoft YaHei', sans-serif" text-anchor="middle">
 <text x="256" y="404" fill="#F4EADA" font-size="25" font-weight="700" letter-spacing="7">MIDDLE EAST</text>
 <text x="256" y="436" fill="{SAND}" font-size="16" font-weight="600" letter-spacing="4.5">12 COUNTRIES · BHS RADAR</text>
 <text x="256" y="96" fill="{LIME}" font-size="13" font-weight="700" letter-spacing="4">德利 · 中东区域</text>
</g>
</svg>'''


def mark(paths):
    return '''<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
''' + composition(paths, line_art=True) + '</svg>'


def hero_art(paths):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="780" height="370" viewBox="0 0 780 370"><defs>
<linearGradient id="wave" x1="0" y1="0" x2="560" y2="0" gradientUnits="userSpaceOnUse"><stop stop-color="#DCC79E" stop-opacity=".55"/><stop offset=".45" stop-color="#C1703A" stop-opacity=".26"/><stop offset=".72" stop-color="#C1703A" stop-opacity="0"/><stop offset="1" stop-color="#C1703A" stop-opacity="0"/></linearGradient>
<linearGradient id="wave2" x1="0" y1="0" x2="560" y2="0" gradientUnits="userSpaceOnUse"><stop stop-color="{LIME}" stop-opacity=".45"/><stop offset=".45" stop-color="{LIME}" stop-opacity=".2"/><stop offset=".72" stop-color="{LIME}" stop-opacity="0"/><stop offset="1" stop-color="{LIME}" stop-opacity="0"/></linearGradient>
</defs>
<path d="M-20 292 C140 150 260 380 520 226" fill="none" stroke="url(#wave)" stroke-width="42" stroke-linecap="round"/>
<path d="M-20 322 C130 190 270 410 520 264" fill="none" stroke="url(#wave2)" stroke-width="8" stroke-linecap="round"/>
</svg>'''

def render_png(size=1024):
    """把徽标 SVG 渲染成透明底 PNG（需要 playwright + 本机 Chrome）。"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print('skip png: playwright 未安装')
        return
    html = ROOT / '.region-mark-preview.html'
    html.write_text('<html><head><style>html,body{margin:0;background:transparent}svg{display:block}'
                    '</style></head><body>' + (ROOT / 'assets/region-me.svg').read_text(encoding='utf-8')
                    + '</body></html>', encoding='utf-8')
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, channel='chrome')
        pg = b.new_page(viewport={'width': 512, 'height': 512})
        pg.goto(html.resolve().as_uri())
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(ROOT / 'assets/region-me.png'), omit_background=True)
        b.close()
    html.unlink()
    print('png rendered', size)


def main():
    paths = build_paths()
    (ROOT / 'assets').mkdir(exist_ok=True)
    (ROOT / 'assets/region-me.svg').write_text(badge(paths), encoding='utf-8')
    (ROOT / 'assets/region-me-mark.svg').write_text(mark(paths), encoding='utf-8')
    art = hero_art(paths)
    for kind in ['home', 'leads', 'tenders', 'economy', 'history']:
        (ROOT / f'hero-{kind}.svg').write_text(art, encoding='utf-8')
    json.dump(paths, open(ROOT / 'region-me.paths.json', 'w', encoding='utf-8'), ensure_ascii=False)
    render_png()
    print('badge / mark / hero x5 written')


if __name__ == '__main__':
    main()
