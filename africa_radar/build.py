"""Build the standalone Africa radar from reviewed JSON data.

Usage (from repository root):

    python africa_radar/build.py

The Middle-East site in ../airport_radar is only read for its shared layout
and script.  Every file written by this script is under ../africa/.
"""
from __future__ import annotations

import base64
import colorsys
import html
import json
import re
import shutil
from pathlib import Path

from make_covers import build_covers
from make_workbook import build_workbook

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
ME = REPO / "airport_radar"
OUT = REPO / "africa"
DATA = ROOT / "data"
N_CN = len(json.loads((DATA / "countries.json").read_text(encoding="utf-8")))

SNAP_DATE = "2026-12-25"
SNAP_TIME = "2026-12-25T10:30:00+08:00"

PAGE_SPECS = {
    "home": ("index.html", f"非洲 {N_CN} 国机场项目雷达", "BHS + PASSENGER SCREENING · AFRICA"),
    "leads": ("leads.html", "项目线索 / 持续跟踪", "PROJECT WATCH · AFRICA"),
    "tenders": ("tenders.html", "招标 / 采购动态", "PROCUREMENT SIGNALS · AFRICA"),
    "history": ("history.html", "过往项目 / 装机地图", "INSTALLED BASE · AFRICA"),
    "economy": ("economy.html", "国别窗口 / 经济与局势", "COUNTRY INTELLIGENCE · AFRICA"),
}

STATUS_CN = {
    "open": "开放中",
    "closed": "已截止",
    "awarded": "已授标",
    "tracking": "持续跟进",
    "planning": "规划中",
    "monitor": "范围待核",
    "delivered": "已交付",
    "renewed": "维保续约",
    "cancelled": "已取消",
}

FEED_KEYS = {
    "home": [
        "af-za-cpt-bhs-controls-2026",
        "af-ke-jkia-terminal-2026",
        "af-et-bishoftu-2026",
        "af-za-acsa-screening-2026",
        "af-ma-casablanca-terminal-2026",
        "af-gh-new-concourse-2026",
        "af-sn-aibd-expansion-2026",
        "af-ng-lagos-t1-2026",
        "af-tz-msalato-2026",
        "af-ma-pemia-2026",
    ],
    "leads": [
        "af-za-acsa-screening-2026",
        "af-ke-jkia-terminal-2026",
        "af-et-bishoftu-2026",
        "af-ma-casablanca-terminal-2026",
        "af-ma-pemia-2026",
        "af-gh-new-concourse-2026",
        "af-sn-aibd-expansion-2026",
    ],
    "tenders": ["af-za-cpt-bhs-controls-2026"],
    "economy": [
        "news-ma-afdb-pemia",
        "news-ke-jkia-crbc",
        "news-sn-aibd-extension",
        "news-gh-accra-concourse",
        "news-ug-kabalega-funding",
        "news-et-bishoftu-contractor",
        "news-za-acsa-queues",
    ],
    "history": [
        "af-eg-cairo-t2-ct-2026",
        "af-ke-jkia-3d-egates-2026",
        "af-gh-accra-3d-scanners-2026",
        "af-sn-aibd-xray-2026",
        "af-ma-cmn-t1-bhs-2019",
    ],
}


def _load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def _theme_hex(value):
    """Shift the Middle-East teal/sand palette to African emerald/gold/sage.

    The original site is a carefully tuned palette, so a hue-family remap keeps
    all the contrast states (alerts, pills, hover, disabled) intact while
    making the new site feel related but clearly different.
    """
    raw = value.lstrip("#")
    if len(raw) in (3, 4):
        raw = "".join(c * 2 for c in raw)
    if len(raw) not in (6, 8):
        return value
    rgb = [int(raw[i:i + 2], 16) for i in (0, 2, 4)]
    alpha = int(raw[6:8], 16) / 255 if len(raw) == 8 else 1.0
    hue, light, sat = colorsys.rgb_to_hls(*(x / 255 for x in rgb))
    hue *= 360
    if sat < 0.035:
        return value
    nh, ns, nl = hue, sat, light
    if sat < 0.10 and light < 0.25 and hue < 80:
        nh, ns, nl = 135, 0.08, light
    elif light > 0.78 and 20 <= hue < 95:
        nh = 118 + (hue - 40) * 0.25
        ns = min(0.32, sat * 0.55 + 0.025)
        nl = min(0.975, light + 0.005) if light < 0.99 else light
    elif 150 <= hue <= 260:
        nh = min(166, max(139, 153 + (hue - 195) * 0.09))
        ns = min(0.9, max(0.09, sat * 0.85))
        nl = min(0.2, light + 0.01) if light < 0.2 else light
    elif 45 <= hue < 95:
        nh = 40 + (hue - 60) * 0.15
        ns = min(0.89, max(0.6, sat * 1.02))
        nl = min(0.68, max(0.37, light * 1.08 + 0.065))
    elif 95 <= hue < 150:
        nh = 148 + (hue - 100) * 0.16
        ns = min(0.72, sat * 0.90)
    elif 10 <= hue < 45:
        nh = hue * 0.92 + 1.5
        ns = min(0.78, sat * 0.96)
    rgb = colorsys.hls_to_rgb(nh / 360, nl, ns)
    out = "".join(f"{max(0, min(255, round(v * 255))):02x}" for v in rgb)
    if alpha < 0.999:
        out += f"{round(alpha * 255):02x}"
    return "#" + out


def retheme_css(css: str) -> str:
    return re.sub(r"#[0-9a-fA-F]{3,8}\b", lambda m: _theme_hex(m.group(0)), css)


AFRICA_OVERRIDES = r"""
/* ---- Africa edition: rainforest green + savanna gold + sage ---- */
:root{--navy:#0b3b2e;--teal:#0d7b58;--yellow:#eab851;--ink:#15382b;--muted:#60776c;--line:#d9e1d2;--bg:#f0f3ea;--white:#fffdf6;--card:#fffdf7;--card-soft:#edf2e9;--card-line:#dae4d8;--region-base:#0b3b2e;--region-deep:#072a20;--region-mid:#145b44;--region-sand:#d7b572;--region-clay:#c36b3e;--region-olive:#6e8c56}
body{background:var(--bg);color:var(--ink)}
.topbar{background:#e9f0e5;border-bottom:2px solid #b9cdbd}
/* 54-country hero: unlabelled states stay as dots so nothing collides */
.hero-labels .hl{font-size:10.6px;gap:1.5px;line-height:1.12}
.hero-labels .hl img{width:17px;height:11.5px;border-radius:2px;box-shadow:0 0 0 1.3px #fffdf6cc,0 1px 3px #05160f99}
.hero-labels .hero-links{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:0}
.hero-labels .hero-links line{stroke:#fffdf6;stroke-opacity:.62;stroke-width:1.2;vector-effect:non-scaling-stroke}
.hero-labels .hf{position:absolute;left:var(--x);top:var(--y);transform:translate(-50%,-50%);line-height:0;z-index:1}
.hero-labels .hf img{width:15.5px;height:10.5px;object-fit:cover;border-radius:2px;box-shadow:0 0 0 1.4px #fffdf6d8,0 1px 4px #05160f99}
.hero-labels .hf:hover{z-index:3}
.hero-labels .hf:hover img{width:22px;height:15px}
@media(max-width:900px){.hero-labels .hf img{width:12px;height:8px}}
.brand{color:#123b2c}
.topnav a{color:#2d5847}
.topnav a.current,.topnav a:hover{background:var(--card);box-shadow:inset 0 -3px var(--teal)}
.topnav .admin-link{border-color:#9fc3b0}
.hero{background-color:#0a392b;background-image:linear-gradient(96deg,#05251c 3%,#0b4a38d9 58%,#0d5140a6),url("__HERO_DATA__")}
.hero.leads{background-color:#0a3c2d}.hero.tenders{background-color:#0b4030}.hero.economy{background-color:#0c4535}.hero.history{background-color:#0b4532}
.countries-subtitle{font-size:12.5px!important;color:#deeee5!important}
.cp-grid2.single{grid-template-columns:1fr}
.regionbar{background:#e8f0e4;border-bottom:1px solid #c4d5c6}
.regionbar .lead{color:#4e6d5d}
.region-chip{background:#f8fbf3;border-color:#c5d8c8;color:#3c6555}
.region-chip b{color:#1e4d3c}
.region-chip.active{background:var(--navy);border-color:var(--navy);color:#fff}
.region-chip.active b{color:#ffe2a0}
.region-chip.region-jump{border-style:dashed;background:transparent;color:#426b58}
.region-note{color:#728b7d}
.today-summary .sum.accent b{color:#7d5b09}
.spot.lead{border-top-color:var(--teal)}.spot.tender{border-top-color:#d9a640}.spot.portal{border-top-color:#7db29b}.spot.news{border-top-color:#a8c0ad}
.card:before{background:#5bb692}.card.new:before{background:#e7b54f}
.tag{background:#e9f3ec;color:#246d55}
.tag.stage.awarded{background:#fdf1d6;color:#8a6114}
.tag.stage.open{background:#dff3e8;color:#0d6b4b}
.tag.stage.closed{background:#edf0ec;color:#778a80}
.video-card .frame{background:linear-gradient(140deg,#0b3b2e,#0d7b58)}
#country-profiles .ccard{transition:transform .18s,border-color .18s}
#country-profiles .ccard:hover{transform:translateY(-3px);border-color:#8dbca0}
"""


def theme_template(doc: str) -> str:
    m = re.search(r"<style>(.*?)</style>", doc, re.S)
    if not m:
        return doc
    themed = retheme_css(m.group(1)) + AFRICA_OVERRIDES
    return doc[:m.start(1)] + themed + doc[m.end(1):]


def region_bar_html():
    return (
        f'<a class="region-chip active" href="index.html">非洲 {N_CN} 国 <b>{N_CN}</b></a>'
        '<span class="region-chip">北非 6</span>'
        '<span class="region-chip">西非 16</span>'
        '<span class="region-chip">中非 9</span>'
        '<span class="region-chip">东非 18</span>'
        '<span class="region-chip">南部非洲 5</span>'
        '<a class="region-chip region-jump" href="../airport_radar/index.html">中东 12 国 ↗</a>'
        '<a class="region-chip region-jump" href="../sea/index.html">东南亚 11 国 ↗</a>'
        f'<span class="region-note">全 {N_CN} 国（UN M49）· 12 国人工复核 · 其余宏观与机场自动核 · 雨林绿 / 赤金</span>'
    )


COUNTRIES_LINE = (
    f"<b>全非洲 {N_CN} 国</b>北非 6 · 西非 16 · 中非 9 · 东非 18 · 南部非洲 5"
    "（UN M49 口径；埃及归非洲）· 12 国人工复核，其余宏观与机场自动核"
)


# Positions tuned against the Natural Earth 1:50m bounding box (not label data
# from the Middle-East map). Some crowded West/East Africa labels are nudged
# a little from the geographic centroid so flags and names never overlap.
HERO_LABELS = [
    ("dz", "阿尔及利亚", 31.4, 19.5, "in"),
    ("eg", "埃及", 64.4, 20.8, "in"),
    ("ly", "利比亚", 50.5, 21.3, "in"),
    ("ma", "摩洛哥", 19.4, 18.7, "in"),
    ("sd", "苏丹", 64.8, 33.4, "in"),
    ("tn", "突尼斯", 40.9, 12.8, "in"),
    ("bj", "贝宁", 40.0, 46.5, "out"),
    ("bf", "布基纳法索", 29.4, 37.5, "in"),
    ("cv", "佛得角", 6.2, 25.5, "out"),
    ("ci", "科特迪瓦", 22.0, 47.5, "out"),
    ("gm", "冈比亚", 6.2, 34.9, "out"),
    ("gh", "加纳", 28.5, 47.5, "out"),
    ("gn", "几内亚", 6.2, 44.3, "out"),
    ("gw", "几内亚比绍", 6.2, 39.6, "out"),
    ("lr", "利比里亚", 6.2, 53.7, "out"),
    ("ml", "马里", 29.9, 31.4, "in"),
    ("mr", "毛里塔尼亚", 17.6, 26.2, "in"),
    ("ne", "尼日尔", 42.1, 31.2, "in"),
    ("ng", "尼日利亚", 40.5, 40.3, "in"),
    ("sn", "塞内加尔", 6.2, 30.2, "out"),
    ("sl", "塞拉利昂", 6.2, 49.0, "out"),
    ("tg", "多哥", 34.5, 47.0, "out"),
    ("ao", "安哥拉", 53.0, 66.5, "in"),
    ("cm", "喀麦隆", 47.5, 42.8, "in"),
    ("cf", "中非", 55.5, 43.0, "in"),
    ("td", "乍得", 52.0, 33.9, "in"),
    ("cg", "刚果布", 50.5, 56.5, "out"),
    ("cd", "刚果金", 57.5, 57.5, "in"),
    ("gq", "赤道几内亚", 37.0, 54.0, "out"),
    ("ga", "加蓬", 46.0, 53.5, "out"),
    ("st", "圣多美", 30.0, 60.0, "out"),
    ("bi", "布隆迪", 71.0, 55.5, "out"),
    ("dj", "吉布提", 84.5, 31.5, "out"),
    ("er", "厄立特里亚", 75.5, 33.5, "in"),
    ("et", "埃塞俄比亚", 76.5, 40.5, "in"),
    ("ke", "肯尼亚", 77.0, 52.0, "in"),
    ("km", "科摩罗", 81.0, 68.0, "out"),
    ("mg", "马达加斯加", 86.0, 74.0, "in"),
    ("mw", "马拉维", 70.0, 66.0, "in"),
    ("mu", "毛里求斯", 93.5, 79.0, "out"),
    ("mz", "莫桑比克", 74.5, 72.0, "out"),
    ("rw", "卢旺达", 71.0, 51.0, "out"),
    ("sc", "塞舌尔", 91.0, 57.0, "out"),
    ("so", "索马里", 86.5, 46.5, "in"),
    ("ss", "南苏丹", 66.0, 44.0, "in"),
    ("tz", "坦桑尼亚", 72.0, 60.5, "in"),
    ("ug", "乌干达", 71.5, 46.5, "out"),
    ("zm", "赞比亚", 60.5, 67.5, "in"),
    ("zw", "津巴布韦", 66.0, 75.0, "out"),
    ("bw", "博茨瓦纳", 59.0, 79.5, "out"),
    ("ls", "莱索托", 55.0, 96.0, "out"),
    ("na", "纳米比亚", 49.0, 79.5, "in"),
    ("sz", "埃斯瓦蒂尼", 64.0, 96.0, "out"),
    ("za", "南非", 57.5, 86.0, "out"),
]


LEAD = {
    # label flags for the crowded West-African / Great-Lakes states are pulled
    # into open water or empty land and tied back with a hairline
    "gm": (5.4, 38.6), "gw": (5.4, 41.4), "gn": (5.4, 44.2),
    "sl": (5.4, 47.0), "lr": (5.4, 49.8),
    "tg": (40.0, 45.6), "bj": (44.4, 48.0),
    "rw": (66.4, 57.6), "bi": (66.4, 61.4),
}

_HERO_REAL = {"zw": [64.3, 73.2], "zm": [59.8, 66.4], "ug": [68.1, 49.9], "tn": [40.9, 12.8], "tg": [31.9, 41.6], "tz": [69.9, 58.7], "sz": [66.7, 81.8], "ss": [64.0, 42.5], "sd": [64.8, 33.8], "za": [60.6, 84.0], "so": [84.4, 45.4], "sl": [17.2, 41.8], "sn": [14.0, 34.9], "st": [38.3, 51.3], "rw": [65.0, 53.6], "ng": [39.8, 41.1], "ne": [42.1, 31.2], "na": [50.4, 77.7], "mz": [70.4, 72.8], "ma": [19.4, 18.7], "eh": [16.4, 23.8], "mr": [17.6, 27.4], "ml": [29.9, 31.4], "mw": [69.3, 66.7], "mg": [84.2, 73.0], "ly": [50.5, 21.3], "lr": [19.8, 44.1], "ls": [63.0, 85.3], "ke": [73.7, 51.0], "gw": [14.1, 38.0], "gn": [19.7, 40.1], "gh": [29.5, 42.3], "gm": [14.4, 36.1], "ga": [44.1, 52.4], "et": [75.3, 41.0], "er": [74.3, 34.1], "gq": [42.8, 49.5], "eg": [64.4, 20.8], "dj": [79.2, 38.0], "ci": [24.3, 42.9], "cd": [56.4, 56.1], "cg": [49.1, 52.3], "km": [81.5, 65.4], "td": [52.0, 33.9], "cf": [54.3, 43.9], "cv": [2.0, 32.0], "cm": [46.3, 43.0], "bi": [65.0, 55.3], "bf": [29.4, 37.5], "bw": [58.7, 77.0], "bj": [33.4, 40.8], "ao": [52.3, 65.1], "dz": [31.4, 19.5], "mu": [96.5, 74.5], "sc": [94.1, 56.7]}

def _hero_stat(c):
    """地图标签的悬停统计（不占版面，避免密集国家标签互相压盖）。"""
    if not c:
        return ""
    m = c.get("metrics") or {}
    bits = []
    if m.get("gdp_bn"):
        bits.append(f"GDP {m['gdp_bn'] * 10:,.0f} 亿美元（{m.get('year','2025')}，世行）")
    if m.get("gdp_pc"):
        bits.append(f"人均 {m['gdp_pc']:,.0f} 美元")
    if m.get("growth") is not None:
        bits.append(f"增速 {m['growth']:+.1f}%")
    if m.get("pop"):
        bits.append(f"人口 {m['pop'] / 1e4:,.0f} 万")
    if m.get("airports"):
        bits.append(f"重点机场 {m['airports']} 座")
    if m.get("leads") or m.get("tenders"):
        bits.append(f"线索 {m.get('leads', 0)} · 招标 {m.get('tenders', 0)}")
    return "｜".join(bits)


MATRIX_CSS = """
<style>
.mtable-wrap{margin:14px 0 4px;max-width:100%;box-sizing:border-box}
.mtable-head{display:flex;align-items:baseline;gap:10px;margin:0 0 8px}
.mtable-head h3{font-size:15px;margin:0}
.mtable-head p{margin:0;font-size:11.5px;color:var(--muted)}
.mtable-scroll{overflow-x:auto;max-width:100%;border:1px solid var(--line);border-radius:12px;background:var(--card)}
table.mtable{width:100%;border-collapse:collapse;font-size:11.5px;min-width:1040px}
table.mtable th,table.mtable td{padding:7px 9px;border-bottom:1px solid #e6eee7;text-align:right;white-space:nowrap}
table.mtable th:first-child,table.mtable td:first-child,
table.mtable th:nth-child(2),table.mtable td:nth-child(2){text-align:left}
table.mtable thead th{background:#f2f7f1;color:#3d5b64;font-weight:800;font-size:11px;position:sticky;top:0}
table.mtable tbody tr:nth-child(even){background:#fbfdfa}
table.mtable tbody tr:hover{background:#eff7f0}
table.mtable td b{font-weight:800;color:#173f34}
table.mtable .rk{color:var(--muted);font-size:10px;margin-left:3px}
table.mtable .risk-high{color:#b4372a;font-weight:800}
table.mtable .risk-mid{color:#a06a12;font-weight:800}
table.mtable .risk-low{color:#1c7a4a;font-weight:800}
table.mtable th:last-child,table.mtable td:last-child{min-width:62px}
table.mtable tfoot td{background:#f7faf6;font-weight:800;color:#2b4b55;border-top:2px solid #dfe9df}
@media(max-width:760px){table.mtable{font-size:11px}}
</style>
"""


def _country_matrix_html(countries):
    """全非口径总表：宏观 + 机场 + 证据，一屏横向对比。"""
    def num(v, d=0):
        return "–" if v in (None, "") else f"{v:,.{d}f}"

    rows = []
    for c in sorted(countries, key=lambda c: -(c["metrics"].get("gdp_bn") or 0)):
        m = c["metrics"]
        risk = {"high": "高风险", "mid": "局部风险", "low": "总体稳定"}.get(c.get("risk"), "待核实")
        rk = {"high": "risk-high", "mid": "risk-mid", "low": "risk-low"}.get(c.get("risk"), "")
        rows.append(
            f'<tr><td><b>{_e(c["name_zh"])}</b></td><td>{_e(c.get("subregion") or "–")}</td>'
            f'<td><b>{num((m.get("gdp_bn") or 0) * 10)}</b><span class="rk">#{m.get("gdp_rank","–")}</span></td>'
            f'<td>{num(m.get("gdp_pc"))}<span class="rk">#{m.get("pc_rank","–")}</span></td>'
            f'<td>{"–" if m.get("growth") is None else f"{m[chr(103)+chr(114)+chr(111)+chr(119)+chr(116)+chr(104)]:+.1f}%"}</td>'
            f'<td>{num((m.get("pop") or 0) / 1e4)} 万</td>'
            f'<td>{num(m.get("area"))}</td>'
            f'<td>{num(m.get("density"), 1)}</td>'
            f'<td>{num(m.get("airports"))}</td>'
            f'<td>{num(m.get("leads"))}</td>'
            f'<td>{num(m.get("tenders"))}<span class="rk">{num(m.get("open"))}开</span></td>'
            f'<td class="{rk}">{risk}</td></tr>'
        )
    tot_gdp = sum((c["metrics"].get("gdp_bn") or 0) for c in countries) * 10
    tot_pop = sum((c["metrics"].get("pop") or 0) for c in countries) / 1e4
    tot_ap = sum((c["metrics"].get("airports") or 0) for c in countries)
    tot_ev = sum((c["metrics"].get("evidence") or 0) for c in countries)
    return (
        MATRIX_CSS
        + f'<div class="mtable-wrap"><div class="mtable-head"><h3>{len(countries)} 国统计口径总表</h3>'
        + '<p>宏观为世界银行 2025 现价／人均／实际增速；机场为重点机场清单条数；线索与招标为站内已核条目。未披露以「–」表示，不做估算。</p></div>'
        + '<div class="mtable-scroll"><table class="mtable"><thead><tr>'
        + '<th>国家</th><th>次区域</th><th>GDP（亿美元）</th><th>人均（美元）</th><th>增速</th>'
        + '<th>人口（万）</th><th>面积（km²）</th><th>密度</th><th>重点机场</th><th>线索</th><th>招标（开放）</th><th>风险</th>'
        + '</tr></thead><tbody>' + "".join(rows) + '</tbody>'
        + f'<tfoot><tr><td>合计 / 平均</td><td>{len(countries)} 国</td><td><b>{tot_gdp:,.0f}</b></td><td>–</td><td>–</td>'
        + f'<td>{tot_pop:,.0f} 万</td><td>–</td><td>–</td><td>{tot_ap}</td><td>–</td><td>–</td>'
        + f'<td>证据 {tot_ev} 条</td></tr></tfoot></table></div></div>'
    )


def hero_map_wrap_html(countries=None):
    """Flags with names for the 24 countries a reader must find at a glance,
    bare dots (with the full stat in the tooltip) for the other 30 — 54 labels
    with text would collide across West Africa and the Great Lakes."""
    idx = {c["iso"]: c for c in (countries or [])}
    parts, links = [], []
    for iso, name, x, y, kind in HERO_LABELS:
        stat = _hero_stat(idx.get(iso))
        tip = f"{name}｜{stat}" if stat else name
        real = _HERO_REAL.get(iso, (x, y))
        if kind == "out":
            links.append(f'<line x1="{real[0]}" y1="{real[1]}" x2="{x}" y2="{y}"/>')
        parts.append(
            f'<span class="hl" style="--x:{x}%;--y:{y}%" title="{tip}">'
            f'<img src="thumbs/flags/{iso}.png" alt="" loading="lazy"><b>{name}</b></span>')
    labels = ('<svg class="hero-links" viewBox="0 0 100 100" preserveAspectRatio="none" '
              'aria-hidden="true">' + "".join(links) + "</svg>") + "".join(parts)
    return (
        '<div class="hero-map-wrap only-home" aria-hidden="true">'
        '<img class="hero-map" src="assets/region-map-africa.svg" alt="">'
        f'<div class="hero-labels">{labels}</div></div>'
    )


def _make_resources(countries, resdata):
    resources, accesses = [], []

    def add(**kw):
        rid = len(resources) + 1
        row = {
            "id": rid, "region": "africa", "is_active": 1,
            "origin": "首版", "access": "公开网页", "frequency": "每周",
            "priority": "B", "access_note": "", "last_change_at": None,
            "source_published_at": None, "summary_status": "verified",
            "created_at": SNAP_TIME, "updated_at": SNAP_TIME, "added_at": SNAP_DATE,
            "checked_at": SNAP_TIME, "evidence_url": kw.get("url"),
            "stage": "background", "bhs_scope": "context", "bhs_components": [],
            "bhs_note": "宏观或背景信息，不构成 BHS/旅检采购证据。",
            "purpose": "", "summary": "", "source_type": "机构/业主",
        }
        row.update(kw)
        comps = row.pop("bhs_components", [])
        row["bhs_components"] = json.dumps(comps if isinstance(comps, list) else ["待核"], ensure_ascii=False)
        row["evidence_url"] = row.get("evidence_url") or row["url"]
        resources.append(row)
        return rid

    # Background: World Bank data for every country in scope (54 by UN M49).
    for c in countries:
        m = c["macro"]
        bits = [f"GDP {m['gdp_usd']/1e8:,.0f} 亿美元" if m.get("gdp_usd")
                else "GDP 世行未公布（不以估算填充）"]
        if m.get("gdp_pc"):
            bits.append(f"人均 {m['gdp_pc']:,.0f} 美元")
        if m.get("growth") is not None:
            bits.append(f"实际增速 {m['growth']:+.1f}%")
        if m.get("pop"):
            bits.append(f"人口 {m['pop']:,}")
        summary = (f"世界银行公开指标（{m['year']}）：" + "、".join(bits)
                   + "。用于区域规模与增长比较，不构成项目证据。")
        add(country=c["name_zh"], category="经济", title=f"世界银行国别数据｜{c['name_zh']}",
            url=c["macro_source_url"], purpose="宏观对照：GDP、人均、增速、人口",
            source_type="国际机构", summary=summary, access="公开网页", frequency="每年",
            priority="C", bhs_scope="context", bhs_components=[], section="economy",
            stage="background", bhs_note="统计机构背景数据；不作为具体项目线索。",
            last_check_outcome="targeted_readable")

    for e in resdata["economy_extra"]:
        add(country=e["country"], category=e["category"], title=e["title"], url=e["url"],
            purpose=e.get("purpose", ""), source_type=e.get("source_type", "机构/业主"),
            summary=e.get("summary", ""), frequency="每月", priority=e.get("priority", "B"),
            section="economy", stage="background", bhs_scope="context",
            bhs_components=e.get("bhs_components", []),
            bhs_note=e.get("bhs_note", "战略与市场背景；具体包件与采购时间须回询业主。"),
            last_check_outcome="targeted_readable")

    for e in resdata["specialists"]:
        add(country=e["country"], category="行业", title=e["title"], url=e["url"],
            purpose=e.get("purpose", "专业厂商与案例参照"),
            source_type=e.get("source_type", "专业厂商"), summary=e.get("summary", ""),
            frequency="每月", priority="B", bhs_scope="specialized",
            bhs_components=e.get("bhs_components", []), bhs_note=e.get("bhs_note", ""),
            section="lead", stage="verified", last_check_outcome="targeted_readable")

    for e in resdata["monitors"]:
        add(country=e["country"], category="行业", title=e["title"], url=e["url"],
            purpose=e.get("purpose", "机场/业主项目动态入口"),
            source_type=e.get("source_type", "机构/业主"), summary=e.get("summary", ""),
            frequency="每周", priority="A", bhs_scope="monitor",
            bhs_components=e.get("bhs_components", ["待核"]),
            bhs_note="机场/业主动态入口；是否构成 BHS 或旅检采购须回查公告原文。",
            section="lead", stage="source", last_check_outcome="targeted_readable")

    for e in resdata["portals"]:
        probe = e.get("probe", {})
        pstatus = probe.get("status", "partial")
        rid = add(country=e["country"], category="招标", title=e["title"], url=e["url"],
                  purpose=e.get("purpose", "招标入口观察"), source_type=e.get("source_type", "政府门户"),
                  summary=e.get("summary", ""), frequency="每周", priority=e.get("priority", "A"),
                  bhs_scope="monitor", bhs_components=["待核"],
                  bhs_note="招标入口只作监测；开放状态须以采购人原公告与现行截止日为准。",
                  section="tender", stage="portal", last_check_outcome="targeted_readable" if pstatus != "blocked" else "blocked")
        accesses.append({
            "resource_id": rid, "status": pstatus, "observed_at": SNAP_TIME,
            "method": "首版 HTTP 探测", "note": probe.get("note", e["summary"]),
            "evidence_url": e["url"], "sample_title": probe.get("sample_title"),
            "sample_date": probe.get("sample_date"), "sample_deadline": probe.get("sample_deadline"),
        })

    return resources, accesses


def _feed_item(lookup, key, accent=None, label=None, cta=None):
    x = lookup[key]
    d = x["details"]
    kind = x["kind"]
    if accent is None:
        accent = {"lead_opportunity": "lead", "tender_notice": "tender",
                  "country_news": "news", "historical_project": "news"}.get(kind, "news")
    day = (x.get("published_at") or SNAP_DATE)[:10]
    if label is None:
        if kind == "lead_opportunity":
            label = f"项目线索 · {STATUS_CN.get(x['status'], x['status'])} · {day}"
        elif kind == "tender_notice":
            label = ("开放招标 · 截止 " + str(d.get("deadline", ""))) if x["status"] == "open" else f"招标公告 · {STATUS_CN.get(x['status'], x['status'])}"
        elif kind == "country_news":
            label = f"{'跨国动态' if d.get('cross_border') else '国别要闻'} · {day}"
        elif kind == "historical_project":
            label = f"装机证据 · {day}"
        else:
            label = f"资料 · {day}"
    if cta is None:
        cta = {"lead_opportunity": "查看项目与证据", "tender_notice": "查看原公告",
               "country_news": "查看原文", "historical_project": "查看装机与合同"}.get(kind, "查看详情")
    note = re.sub(r"\s+", " ", str(d.get("note") or ""))[:180]
    return {
        "key": "c:" + key, "item_key": key, "kind": kind, "accent": accent,
        "country": x["country"], "title": x["title"][:90], "note": note,
        "url": d.get("official_notice_url") or x["source_url"],
        "image_source": x["source_url"], "cta": cta, "date": day,
        "label": label, "status": x["status"], "publisher": d.get("publisher", ""),
        "thumb": x.get("thumb"),
    }


def build_state():
    countries = _load("countries.json")
    resdata = _load("resources.json")
    curated_raw = []
    for name in ("leads", "tenders", "history", "news", "videos"):
        curated_raw += _load(f"{name}.json")

    cover_map = build_covers(curated_raw)
    # normalise country metrics for the shared JS chart/cards
    for c in countries:
        m = c["macro"]
        c["metrics"] = {
            # 厄立特里亚与南苏丹世行不公布现价 GDP，留空而不是填估算
            "gdp_bn": round(m["gdp_usd"] / 1e9, 2) if m.get("gdp_usd") else None,
            "gdp_pc": m.get("gdp_pc"),
            "growth": m["growth"], "pop": m["pop"], "risk": c["risk"], "year": m["year"],
        }
        c["region"] = "africa"
        c["airports_updated_at"] = SNAP_DATE

    resources, accesses = _make_resources(countries, resdata)
    curated = []
    for i, raw in enumerate(curated_raw, 1):
        x = json.loads(json.dumps(raw, ensure_ascii=False))
        x["id"] = i
        x["linked_resource_id"] = None
        x["observed_at"] = SNAP_DATE
        x["updated_at"] = SNAP_TIME
        x["first_seen"] = SNAP_DATE
        x["effective_status"] = x["status"]
        cover = x.pop("cover", None)
        cover_ref = x.pop("cover_ref", None)
        if cover_ref and cover_ref in cover_map:
            x["thumb"] = cover_map[cover_ref]
        elif cover_map.get(x["item_key"]):
            x["thumb"] = cover_map[x["item_key"]]
        curated.append(x)
    # per-country counters: evidence mix + airport seats (口径扩展 2026-12-25)
    for c in countries:
        rows = [x for x in curated if x.get("country") == c["name_zh"]]
        aps = c.get("major_airports") or []
        pop = (c.get("macro") or {}).get("pop") or 0
        area = 0
        try:
            area = int(float(str(c.get("area_km2") or "0").replace(",", "").split("（")[0].strip() or 0))
        except ValueError:
            area = 0
        c["metrics"].update({
            "airports": len(aps),
            "evidence": len(rows),
            "leads": sum(1 for x in rows if x["kind"] == "lead_opportunity"),
            "tenders": sum(1 for x in rows if x["kind"] == "tender_notice"),
            "open": sum(1 for x in rows if x["kind"] == "tender_notice" and x["status"] == "open"),
            "tracking": sum(1 for x in rows if x["kind"] == "tender_notice"
                            and x["status"] in ("tracking", "planning")),
            "pop": pop,
            "area": area,
            "density": round(pop / area, 1) if pop and area else None,
            "bhs_leads": sum(1 for x in rows if x["kind"] == "lead_opportunity" and x.get("track") == "bhs"),
        })
    for i, c in enumerate(sorted(countries, key=lambda c: -(c["metrics"].get("gdp_bn") or 0)), 1):
        c["metrics"]["gdp_rank"] = i
    for i, c in enumerate(sorted(countries, key=lambda c: -(c["metrics"].get("gdp_pc") or 0)), 1):
        c["metrics"]["pc_rank"] = i

    lookup = {x["item_key"]: x for x in curated}
    feeds = {}
    for page, keys in FEED_KEYS.items():
        feeds[page] = [_feed_item(lookup, k) for k in keys if k in lookup]
    state = {
        "resources": resources,
        "curated": curated,
        "countries": countries,
        "tender_access": accesses,
        "feeds": feeds,
        "today_feed": feeds["home"],
        "archives": {p: [] for p in PAGE_SPECS},
        "tracked": sorted(
            [x for x in curated if x.get("kind") == "tender_notice"
             and x.get("status") in ("open", "tracking", "planning")],
            key=lambda x: ({"open": 0, "tracking": 1, "planning": 2}.get(x.get("status"), 9),
                            str(x.get("published_at") or "")), reverse=False),
        "reports": {"open_urls": {}, "open": 0, "resolved": 0},
        "events_today": [], "runs": [], "today_changes": 0,
        "challenges": {"pending": 0, "items": []},
        "server_date": SNAP_DATE, "generated_at": SNAP_TIME,
        "timezone": "Asia/Shanghai",
    }
    # internal sanity: ensure every feed key exists and every referenced thumb exists
    missing = [k for keys in FEED_KEYS.values() for k in keys if k not in lookup]
    if missing:
        raise SystemExit(f"Missing feed keys: {missing}")
    for x in curated:
        if x.get("thumb") and not (OUT / x["thumb"]).exists():
            raise SystemExit(f"Missing thumb: {x['thumb']}")
    return state


def _e(value):
    return html.escape(str(value if value not in (None, "") else "未披露"))


def _headline(value):
    if value in (None, ""):
        return "未披露", ""
    raw = str(value).strip()
    m = re.match(r"^(.*?)(?:（([^）]*)）)?$", raw)
    if m:
        return (m.group(1).strip() or raw), (m.group(2) or "").strip()
    return raw, ""


def _bullets(text, keep=3):
    if not text:
        return '<p class="cp-brief">未披露</p>'
    parts = [x.strip() for x in re.split(r"(?<=[。！？])\s*", str(text)) if x.strip()]
    if len(parts) <= keep:
        return '<ul class="cp-brief">' + "".join(f"<li>{html.escape(x)}</li>" for x in parts) + "</ul>"
    return (
        '<ul class="cp-brief">' + "".join(f"<li>{html.escape(x)}</li>" for x in parts[:keep]) + "</ul>"
        + f'<details class="cp-more"><summary>其余 {len(parts)-keep} 句</summary><ul class="cp-brief">'
        + "".join(f"<li>{html.escape(x)}</li>" for x in parts[keep:]) + "</ul></details>"
    )


def _kpi_html(p):
    rows = [("GDP（美元计价）", p.get("gdp_usd_bn")), ("人均 GDP", p.get("gdp_per_capita_usd")),
            ("实际增速", p.get("gdp_growth")), ("人口", p.get("population")),
            ("国土面积", p.get("area_km2"), " 平方公里"), ("货币", p.get("currency"))]
    out = []
    for row in rows:
        label, value = row[0], row[1]
        suffix = row[2] if len(row) > 2 else ""
        raw = "" if value in (None, "") else f"{value}{suffix}"
        main, basis = _headline(raw)
        out.append(
            f'<div title="{html.escape(raw or "未披露")[:400]}"><small>{label}</small>'
            f'<b>{_e(main)}</b>' + (f'<em>{html.escape(basis)}</em>' if basis else "") + "</div>"
        )
    return "".join(out)


def _airports_html(p):
    rows = p.get("major_airports") or []
    if not rows:
        return "<p>未披露：重点机场尚未录入。</p>"
    body = []
    for a in rows:
        codes = " · ".join(x for x in (a.get("iata"), a.get("icao")) if x and "待" not in str(x))
        if not codes:
            codes = "代码待分配"
        owner = _e(a.get("owner"))
        op = a.get("operator") or ""
        op_html = f'<br><span class="cp-air-op">运营：{_e(op)}</span>' if op and op != a.get("owner") else ""
        src = a.get("source")
        src_html = f'<br><a href="{html.escape(src)}" target="_blank" rel="noopener noreferrer">来源 ↗</a>' if src else ""
        bhs = a.get("bhs") or "未披露"
        note = a.get("note") or ""
        pax = a.get("pax") or ""
        meta = "；".join(x for x in (f"客流 {pax}" if pax else "", note) if x)
        body.append(
            "<tr>"
            f'<td><b>{_e(a.get("name_zh"))}</b><br><span class="cp-air-code">{html.escape(codes)}</span>'
            + (f'<br><span class="cp-air-en">{_e(a.get("name_en"))}</span>' if a.get("name_en") else "")
            + "</td>"
            f'<td class="cp-air-y">{_e(a.get("opened"))}</td>'
            f'<td>{owner}{op_html}</td>'
            f'<td class="cp-air-note"><span class="cp-bhs-pill">BHS / 旅检</span> {_e(bhs)}<br>'
            f'<span class="cp-air-op">{html.escape(meta)}</span>{src_html}</td>'
            "</tr>"
        )
    return (
        f'<p class="cp-air-sum">共 <b>{len(rows)}</b> 座重点机场 / 项目机场，逐个列出公开证据。'
        "「未披露」表示首版检索未找到可靠公开信息，不等于该机场没有行李或安检系统；"
        "旅客吞吐、启用年份与 BHS 口径见各行。</p>"
        '<div class="cp-air-wrap"><table class="cp-air"><thead><tr>'
        '<th>机场 / 代码</th><th>启用 / 投运</th><th>业主与运营</th><th>BHS、旅检与证据</th>'
        f'</tr></thead><tbody>{"".join(body)}</tbody></table></div>'
    )


def _country_admin_map(p):
    """Province map, same treatment as the Middle-East country pages."""
    iso = (p.get("iso") or "").lower()
    svg_path = OUT / "assets" / "maps" / f"{iso}.svg"
    if not svg_path.exists():
        return '<div class="cp-map-empty">行政区划图待生成</div>'
    text = svg_path.read_text(encoding="utf-8")
    pairs, seen = [], set()
    for fill, name in re.findall(r'fill="([^"]+)"[^>]*>\s*<title>([^<]*)</title>', text):
        name = (name or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        pairs.append((name, fill))
    legend = "".join(f'<span class="cp-leg"><i style="background:{f}"></i>{_e(n)}</span>'
                     for n, f in pairs)
    cls = ("cp-leg-wrap compact scroll" if len(pairs) > 40 else
           "cp-leg-wrap compact" if len(pairs) > 20 else "cp-leg-wrap")
    return (f'<div class="cp-map">{text}'
            f'<div class="cp-map-side"><div class="{cls}">{legend}</div></div></div>')


def _country_leads(p, curated):
    rows = [x for x in curated if x.get("country") == p.get("name_zh")
            and x.get("kind") in ("lead_opportunity", "tender_notice")]
    # open tenders first, then stage priority
    pri = {"open": 0, "tracking": 1, "planning": 2, "awarded": 3, "monitor": 4, "closed": 5, "delivered": 6}
    rows.sort(key=lambda x: (pri.get(x.get("status"), 9), str(x.get("published_at") or "")), reverse=False)
    rows = rows[:8]
    if not rows:
        return ""
    cards = []
    for x in rows:
        d = x.get("details") or {}
        note = str(d.get("note") or "")
        short = (note[:130] + "…") if len(note) > 130 else note
        cards.append(
            f'<article><small class="cp-feed-meta">{_e(STATUS_CN.get(x.get("status"), x.get("status")))}'
            f' · {html.escape((x.get("published_at") or "日期未披露")[:10])}</small>'
            f'<h3><a href="{html.escape(x.get("source_url") or "#")}" target="_blank" rel="noopener noreferrer">{_e(x.get("title"))}</a></h3>'
            f"<p>{html.escape(short)}</p></article>"
        )
    return (
        '<div class="cp-sec"><h2>相关线索与公告</h2>'
        f'<div class="cp-feed">{"".join(cards)}</div>'
        '<p class="cp-feed-more"><a href="leads.html">查看全部线索 →</a> · <a href="tenders.html">查看全部招标公告 →</a></p></div>'
    )


def _country_politics(p):
    rows = [("国家元首", p.get("head_of_state")), ("政府首脑", p.get("head_of_government")),
            ("执政党", p.get("ruling_party")), ("立法机构", p.get("legislature")),
            ("下次选举", p.get("next_election"))]
    return "".join(f"<dt>{k}</dt><dd>{_e(v)}</dd>" for k, v in rows)


def _country_sources(p):
    out = []
    for s in p.get("sources") or []:
        if isinstance(s, dict):
            out.append(
                f'<li><a href="{html.escape(s.get("url") or "")}" target="_blank" rel="noopener noreferrer">'
                f'{_e(s.get("title") or s.get("url"))}</a>'
                + (f' · {_e(s.get("publisher"))}' if s.get("publisher") else "") + "</li>"
            )
        else:
            out.append(f"<li>{_e(s)}</li>")
    return "".join(out) or "<li>暂无登记来源</li>"


def build_country_pages(state, site_css):
    template = (ME / "country.template.html").read_text(encoding="utf-8")
    template = retheme_css(template) if "<style>" not in template else re.sub(
        r"<style>(.*?)</style>", lambda m: "<style>" + retheme_css(m.group(1)) + "</style>", template, count=1, flags=re.S
    )
    logo = base64.b64encode((ME / "logo.png").read_bytes()).decode("ascii")
    hero = base64.b64encode((OUT / "assets" / "hero-africa.svg").read_bytes()).decode("ascii")
    css_shared = site_css.replace("__HERO_DATA__", "data:image/svg+xml;base64," + hero)
    written = []
    for p in state["countries"]:
        iso = p["iso"]
        doc = template.replace("__STYLE__", css_shared)
        # header + region bar

        doc = doc.replace("<title>__NAME_ZH__ 国别页｜德利BHS资源雷达</title>", "<title>__NAME_ZH__ 国别页｜德利BHS资源雷达 · 非洲</title>")
        # Re-apply the small region tag style because the country CSS contains the shared site CSS.
        country_extra = r"""
.regionbar{background:#e8f0e4;border-bottom:1px solid #c4d5c6}
.regionbar .shell{display:flex;align-items:center;gap:8px;flex-wrap:wrap;min-height:46px;padding-top:7px;padding-bottom:7px}
.regionbar .lead{font-size:12px;color:var(--muted);font-weight:800;letter-spacing:.04em;margin-right:2px}
.region-chip{display:inline-flex;align-items:center;gap:6px;border:1px solid #c5d8c8;border-radius:99px;padding:4px 11px;font-size:12px;font-weight:750;color:#3c6555;background:#f8fbf3;text-decoration:none}
.region-chip b{font-weight:800;color:#1e4d3c}.region-chip.active{background:var(--navy);border-color:var(--navy);color:#fff}.region-chip.active b{color:#ffe2a0}.region-chip.region-jump{border-style:dashed;background:transparent;color:#426b58}.region-note{font-size:11px;color:#728b7d}
.region-tag{display:inline-block;margin-left:8px;padding:2px 9px 3px;border-radius:99px;background:var(--navy);color:#ffe3a5;font-style:normal;font-size:11px;letter-spacing:.1em;vertical-align:3px}
.cp-hero{background:linear-gradient(120deg,#07291f,#0f5a44)}
.cp-bhs-pill{display:inline-block;padding:1px 7px;border-radius:99px;background:#e5f2e9;color:#0d6b4c;font-size:10.5px;font-weight:800;letter-spacing:.02em}
.cp-feed-meta{color:#0d7b58!important;font-weight:800;font-size:11px}
.cp-feed article{border-top:3px solid #d8a746!important}
.cp-feed-more{font-size:12px!important;margin-top:2px!important}
.cp-sec h2:before{background:var(--yellow)!important}
.cp-air td{border-bottom:1px solid #e2eadf!important}
.cp-air{font-size:12.5px}
.cp-air th:nth-child(1),.cp-air td:nth-child(1){width:25%}.cp-air th:nth-child(2),.cp-air td:nth-child(2){width:9%}.cp-air th:nth-child(3),.cp-air td:nth-child(3){width:22%}.cp-air th:nth-child(4),.cp-air td:nth-child(4){width:44%}
.cp-map .cp-map-svg{border-radius:14px;border:1px solid #d9e6da}
.cp-todo{background:#f7f4e7!important;border-color:#eadbb8!important;color:#6b5828!important}
.cp-back{color:#f5d892!important;text-decoration:none}
.cp-pair{height:auto!important;min-height:0}
.cp-pair>.cp-sec{height:auto!important;min-height:0;overflow:visible!important}
.cp-map-wrap{min-height:0!important;flex:initial!important}
.cp-map-wrap .cp-map-svg{max-height:none!important}
.cp-pair .cp-air-body{overflow:visible!important}
"""
        doc = doc.replace("</style>", country_extra + "</style>", 1)
        doc = doc.replace("</header>", "</header>\n<div class=\"regionbar\"><div class=\"shell\"><span class=\"lead\">区域</span>"
                          + region_bar_html() + "</div></div>", 1)
        for token, value in {
            "__LOGO_DATA__": "data:image/png;base64," + logo,
            "__NAME_ZH__": _e(p.get("name_zh")), "__NAME_EN__": _e(p.get("name_en")),
            "__CAPITAL__": _e(p.get("capital")),
            "__CHIPS__": "".join([
                f"<span>首都：{_e(p.get('capital'))}</span>",
                f"<span>局势：{_e(p.get('security_level'))}</span>",
                f"<span>语言：{_e(p.get('languages'))}</span>",
            ]),
            "__KPI__": _kpi_html(p), "__ECONOMY_NOTE__": _bullets(p.get("economy_note")),
            "__SECTORS__": "".join(f'<span class="cp-tag">{_e(s)}</span>' for s in (p.get("key_sectors") or [])),
            "__POLITICS__": _country_politics(p), "__SECURITY_LEVEL__": _e(p.get("security_level")),
            "__SECURITY_NOTE__": _e(p.get("security_note")), "__CROSS_BORDER__": "",
            "__ADMIN_NOTE__": _e(p.get("admin_note")), "__ADMIN__": _country_admin_map(p),
            "__AIRPORTS__": _airports_html(p), "__LEADS__": _country_leads(p, state["curated"]),
            "__CONFIDENCE__": _e(p.get("confidence")), "__SOURCES__": _country_sources(p),
        }.items():
            doc = doc.replace(token, value)
        # province map now replaces the old continent locator, so keep the plain heading
        doc = doc.replace("核查日期 2026-12-11", "首版快照 2026-12-25")
        # 42 of the 54 countries have no verified political dossier yet — drop the
        # empty card rather than show five "未披露" rows
        if not any(p.get(k) for k in ("head_of_state", "head_of_government", "ruling_party",
                                      "legislature", "next_election")):
            doc = doc.replace('<div class="cp-sec"><h2>政治与治理</h2><dl class="cp-dl"></dl></div>', "")
            doc = doc.replace('<div class="cp-grid2">\n<div class="cp-sec"><h2>经济概况</h2>',
                              '<div class="cp-grid2 single">\n<div class="cp-sec"><h2>经济概况</h2>')
        doc = doc.replace("本页数据来自公开统计与官方发布，标注年份；未能核实的字段写「未披露」，核查日期 2026-12-11，不做推测性填充。",
                          "本页数据来自公开统计、官方发布与公开报道，标注年份；未能核实的字段写「未披露」或「待核实」，首版快照 2026-12-25。")
        # remove any unknown double-underscore token if one was accidentally left from the imported template
        leftover = re.findall(r"__[A-Z][A-Z0-9_]+__", doc)
        if leftover:
            raise SystemExit(f"unresolved tokens in country-{iso}.html: {leftover[:5]}")
        (OUT / f"country-{iso}.html").write_text(doc, encoding="utf-8")
        written.append(f"country-{iso}.html")
    return written


CARD_META_CSS = """
.ccard-meta{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:3px 10px;font-size:10.5px;color:#6f8a80;margin-top:7px;padding-top:7px;border-top:1px dashed #dbe6da}
.ccard-meta span{white-space:nowrap}
.ccard-meta b{color:#0d7b58;font-weight:800}
"""

HERO_STATS_CSS = """
.hero-stats{display:flex;flex-wrap:wrap;gap:9px;margin-top:16px}
.hero-stat{background:#ffffff12;border:1px solid #ffffff2b;border-radius:11px;padding:8px 13px 9px;min-width:104px}
.hero-stat b{display:block;font-size:21px;line-height:1.15;font-weight:800;color:#EAB851;letter-spacing:-.01em}
.hero-stat small{display:block;font-size:10.5px;color:#d5e7db;margin-top:3px;letter-spacing:.02em}
@media(max-width:700px){.hero-stat{min-width:92px;padding:7px 10px 8px}.hero-stat b{font-size:18px}}
"""

def hero_stats_html(state, total_airports):
    tender = [x for x in state["curated"] if x.get("kind") == "tender_notice"]
    open_n = sum(1 for x in tender if x.get("status") == "open")
    cells = [
        (len(state["countries"]), f"覆盖国家 · 非洲 {N_CN} 国"),
        (total_airports, f"重点机场 · {N_CN} 国清单"),
        (len(state["curated"]), "证据条目 · 线索/公告/装机/要闻"),
        (len(state["resources"]), "公开来源与观察入口"),
        (len(tender), f"招标公告 · 在售 {open_n} 条"),
    ]
    return ('<div class="hero-stats">'
            + "".join(f'<div class="hero-stat"><b>{v}</b><small>{k}</small></div>' for v, k in cells)
            + "</div>")

def build_site(state):
    site_raw = (ME / "site.template.html").read_text(encoding="utf-8")
    script = (ROOT / "site_africa.js").read_text(encoding="utf-8").replace("</", "<\\/")
    logo = base64.b64encode((ME / "logo.png").read_bytes()).decode("ascii")
    hero = base64.b64encode((OUT / "assets" / "hero-africa.svg").read_bytes()).decode("ascii")
    snapshot = json.dumps(state, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    terms = json.dumps({"components": [], "terms": [], "general": []}, ensure_ascii=False)
    site_themed = theme_template(site_raw)
    site_css = re.search(r"<style>(.*?)</style>", site_themed, re.S).group(1)
    total_airports = sum(len(c.get("major_airports") or []) for c in state["countries"])
    for kind, (filename, title, eyebrow) in PAGE_SPECS.items():
        doc = site_themed
        # Head, brand and shared chrome. These exact strings come from the ME12 template.
        doc = doc.replace("<title>__PAGE_TITLE__｜德利BHS资源雷达</title>", f"<title>{title}｜德利BHS资源雷达 · 非洲</title>")
        doc = doc.replace('content="#102f3a"', 'content="#0b3b2e"')
        doc = doc.replace('<a href="admin.html" class="admin-link">维护后台</a>', '<a href="about.html" class="admin-link">首版说明</a>')
        # Big square map + labelled flags on home; wide alias map on the other pages
        # (matches the scoped design introduced upstream on 2026-12-25 11:13).
        doc = doc.replace('<img class="hero-map-wide" src="assets/region-map-me-wide.svg" alt="">',
                          '<img class="hero-map-wide" src="assets/region-map-africa-wide.svg" alt="">')
        doc, nhero = re.subn(r'<div class="hero-map-wrap[^"]*".*?</div></div>(?=<div class="shell">)',
                             lambda _m: hero_map_wrap_html(state["countries"]), doc, count=1, flags=re.S)
        if nhero != 1:
            raise SystemExit('ME hero-map wrapper not found — upstream template changed; update build.py hero handling')
        doc = re.sub(r'(<p class="countries-subtitle[^"]*">).*?</p>', lambda m: m.group(1) + COUNTRIES_LINE + "</p>", doc, count=1)
        # Regional copy and the Africa airport workbook.
        doc = doc.replace("<i>中东 12 国</i>", f"<i>非洲 {N_CN} 国</i>")
        doc = doc.replace("万亿美元 · 2024 现价", "万亿美元 · 2025 现价")
        if kind == "economy":
            extra = (
                '<div class="ekpi"><span class="ico">'
                '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7">'
                '<path d="M2 16l6-4 4 3 5-6 5 4"/><path d="M13 9h5v5"/></svg></span>'
                f'<small>重点机场</small><b id="k-airports">–</b><i>座 · {N_CN} 国清单</i></div>'
                '<div class="ekpi"><span class="ico">'
                '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7">'
                '<path d="M6 3h9l4 4v14H6z"/><path d="M9 8h6M9 12h6M9 16h4"/></svg></span>'
                '<small>证据条目</small><b id="k-items">–</b><i>线索 / 公告 / 装机 / 要闻</i></div>'
                '<div class="ekpi"><span class="ico">'
                '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7">'
                '<path d="M4 6h16M4 12h10M4 18h7"/><circle cx="18" cy="16" r="3"/></svg></span>'
                '<small>开放招标</small><b id="k-open">–</b><i>在售标 · 可下标书</i></div>'
                '<div class="ekpi"><span class="ico">'
                '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7">'
                '<path d="M3 17l5-5 4 3 6-7"/><path d="M3 21h18"/></svg></span>'
                '<small>跟踪标的</small><b id="k-track">–</b><i>tracking / planning</i></div>'
            )
            _matrix = _country_matrix_html(state["countries"])
            doc, _nmat = re.subn(r'(<section id="econ-band".*?</section>)',
                                 lambda m: m.group(1) + _matrix, doc, count=1, flags=re.S)
            if _nmat != 1:
                raise SystemExit("econ-band anchor not found")
            needle = f'<i>非洲 {N_CN} 国</i></div>'
            if needle not in doc:
                raise SystemExit("econ KPI anchor not found")
            doc = doc.replace(needle, needle + extra, 1)
        doc = doc.replace("高风险国家", "高风险关注国家")
        doc = doc.replace("中东 12 国机场与航站楼明细（131 座机场）", f"非洲 {N_CN} 国重点机场与实证线索（{total_airports} 座机场）")
        doc = doc.replace("每座机场一行，含 12 国 131 座机场的 2025 客流、Terminal A–D 航站楼明细、Stand / PBB、CT Count、BPH、BHS 供应商与逐项来源链接。未披露字段留空。",
                          f"每座机场一行，含 {N_CN} 国重点机场的公开启用年份、业主、BHS/安检要点与来源链接。"
                          "12 国为人工复核条目（带业主与 BHS 证据），其余按 OurAirports 定期航班机场自动列出；未披露字段留空，不代表没有系统。")
        doc = doc.replace('href="assets/中东12国机场详情.xlsx"', f'href="assets/非洲{N_CN}国重点机场.xlsx"')
        doc = doc.replace("每国一页：经济、局势、行政区划、执政格局与机场线索", "每国一页：宏观与营商环境、重点机场、BHS / 旅检线索与证据来源")
        doc = doc.replace("国别专页</h2>", f"非洲 {N_CN} 国 · 国别专页</h2>")
        doc = doc.replace("站内记录分清原站日期、观察日期与核查日期。第三方转载、报价和宣传视频不等于官方开放招标或合同金额。",
                          "非洲首版 · 快照 2026-12-25 · 公开来源与证据链。第三方转载、报价和宣传材料不等于官方开放招标或合同金额；未核实项已标注「待核」。")
        # Show all recorded dates in this first-edition archive view (the ME default is 2y).
        doc = doc.replace('<select id="date-filter" aria-label="日期范围"><option value="2y">近两年（默认）</option><option value="all">全部日期</option></select>',
                          '<select id="date-filter" aria-label="日期范围"><option value="all" selected>全部日期（首版）</option><option value="2y">近两年</option></select>')
        replacements = {
            "__LOGO_DATA__": "data:image/png;base64," + logo,
            "__HERO_DATA__": "data:image/svg+xml;base64," + hero,
            "__STATE_JSON__": snapshot,
            "__KEYWORDS_JSON__": terms,
            "__PAGE_KIND__": kind,
            "__PAGE_TITLE__": title,
            "__PAGE_EYEBROW__": eyebrow,
            "__PAGE_DESC__": (hero_stats_html(state, total_airports) if kind == "home" else ""),
            "__PAGE_SCRIPT__": script,
            "__REGION_BAR__": region_bar_html(),
        }
        doc = doc.replace("</style>", CARD_META_CSS + (HERO_STATS_CSS if kind == "home" else "") + "</style>", 1)
        for token, value in replacements.items():
            doc = doc.replace(token, value)
        allowed_globals = {"__SNAPSHOT__", "__BHS_KEYWORDS__"}
        leftover = sorted(set(re.findall(r"__[A-Z][A-Z0-9_]+__", doc)) - allowed_globals)
        if leftover:
            raise SystemExit(f"unresolved tokens in {filename}: {leftover[:10]}")
        (OUT / filename).write_text(doc, encoding="utf-8")
    build_country_pages(state, site_css)
    (OUT / "snapshot.json").write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    build_about(state, site_css)
    return site_css


ABOUT_CSS = r"""
.about-hero{position:relative;overflow:hidden;color:#fff;background:linear-gradient(110deg,#06261d 0%,#0b3b2e 48%,#125c46 100%)}
.about-hero .shell{display:flex;align-items:center;justify-content:space-between;gap:32px;padding-top:38px;padding-bottom:38px}
.about-hero h1{font-size:clamp(30px,4vw,51px);line-height:1.14;margin:10px 0 12px;letter-spacing:-.015em}
.about-hero p{max-width:800px;margin:0;color:#d4e7dc;font-size:14px;line-height:1.85}
.about-hero img{width:212px;height:212px;flex:none;filter:drop-shadow(0 20px 40px #0005)}
.about-main{padding-top:24px;padding-bottom:54px}
.about-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-bottom:14px}
.about-stat{background:var(--card);border:1px solid var(--line);border-radius:13px;padding:15px 17px}
.about-stat b{display:block;color:var(--navy);font-size:31px;line-height:1.1}
.about-stat small{display:block;color:var(--muted);font-size:11.5px;margin-top:4px}
.about-grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.about-card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:19px 21px}
.about-card.wide{grid-column:1/-1}
.about-card h2{font-size:18px;margin:0 0 8px;color:var(--ink)}
.about-card h3{font-size:14px;margin:13px 0 3px;color:var(--ink)}
.about-card p,.about-card li{font-size:13px;line-height:1.85;color:#405f52}
.about-card ul,.about-card ol{padding-left:19px;margin:6px 0}
.about-card li{margin:4px 0}
.about-card a{color:var(--teal);font-weight:750}
.about-tags{display:flex;flex-wrap:wrap;gap:6px;margin:9px 0 5px}
.about-tag{display:inline-flex;align-items:center;gap:5px;border:1px solid var(--line);background:var(--soft);border-radius:99px;padding:4px 10px;font-size:11.5px;color:#355d4c}
.about-tag b{font-size:11px;color:#8c6c31;font-weight:750}
.swatches{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:13px 0 4px}
.swatch{background:#fbfdf8;border:1px solid var(--line);border-radius:11px;overflow:hidden}
.swatch i{display:block;height:60px}
.swatch b{display:block;font-size:12.5px;padding:8px 10px 1px;color:var(--ink)}
.swatch code{display:block;font-size:10.5px;padding:0 10px 9px;color:var(--muted)}
.about-quote{background:#f8f4e7;border-left:4px solid var(--yellow);border-radius:0 10px 10px 0;padding:10px 14px;margin:10px 0;color:#66552f;font-size:12.5px;line-height:1.75}
.about-code{display:block;background:var(--navy);color:#d9ebe0;border-radius:9px;padding:11px 14px;font:12px/1.75 ui-monospace,Consolas,monospace;overflow:auto;white-space:pre-wrap}
.about-code span{color:var(--yellow)}
.about-links{display:flex;gap:9px;flex-wrap:wrap;margin-top:12px}
.about-links a{display:inline-flex;text-decoration:none;font-size:12px;font-weight:800;border:1px solid #b8d0c0;border-radius:8px;padding:7px 11px;background:#f8fbf4}
.about-foot-note{font-size:11.5px;color:var(--muted);margin-top:13px}
@media(max-width:900px){.about-grid{grid-template-columns:1fr}.about-card.wide{grid-column:auto}.about-hero img{width:150px;height:150px}.about-stats{grid-template-columns:repeat(2,1fr)}}
@media(max-width:620px){.about-hero img{display:none}.about-hero .shell{padding-top:27px;padding-bottom:28px}.swatches{grid-template-columns:repeat(2,1fr)}}
"""


def build_about(state, site_css):
    """A readable colophon explaining the palette, scope and evidence rules."""
    logo = base64.b64encode((ME / "logo.png").read_bytes()).decode("ascii")
    css = site_css.replace("__HERO_DATA__", "") + ABOUT_CSS
    counts = {}
    for x in state["curated"]:
        counts[x["kind"]] = counts.get(x["kind"], 0) + 1
    open_n = sum(1 for x in state["curated"] if x["kind"] == "tender_notice" and x["status"] == "open")
    closed_n = sum(1 for x in state["curated"] if x["kind"] == "tender_notice" and x["status"] == "closed")
    media_n = sum(1 for r in state["resources"] if r["section"] == "tender")
    markets = " · ".join(c["name_zh"] for c in state["countries"])
    nav = (
        '<nav class="topnav" aria-label="主导航"><a href="index.html">首页</a><a href="leads.html">线索</a>'
        '<a href="tenders.html">招标</a><a href="history.html">过往项目</a><a href="economy.html">经济</a>'
        '<a href="about.html" class="admin-link current">首版说明</a></nav>'
    )
    html_doc = f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#0b3b2e"><title>首版说明｜德利BHS资源雷达 · 非洲</title>
<style>{css}</style></head><body data-page="about">
<header class="topbar"><div class="shell"><a class="brand" href="index.html"><img src="data:image/png;base64,{logo}" alt="CIMC Pteris"><span>德利BHS资源雷达</span></a>{nav}</div></header>
<div class="regionbar"><div class="shell"><span class="lead">区域</span>{region_bar_html()}</div></div>
<section class="about-hero"><div class="shell"><div><span class="eyebrow">ABOUT THIS EDITION · AFRICA</span>
<h1>把沙海的颜色，换成雨林绿与赤金</h1>
<p>同一个德利 BHS 资源雷达、同一套五页结构与证据链；非洲版按 UN M49 口径覆盖 <b>{N_CN} 个主权国家</b>，用更鲜明的非洲配色区分区域身份。宏观与机场字段已全量铺开，BHS／旅检线索仍只保留能核到来源的条目。</p></div>
<img src="assets/region-africa.svg" alt="非洲区域示意地图"></div></section>
<main class="shell about-main">
<div class="about-stats">
  <div class="about-stat"><b>{N_CN}</b><small>全非主权国家（UN M49）</small></div>
  <div class="about-stat"><b>{sum(len(c["major_airports"]) for c in state["countries"])}</b><small>重点机场清单条数</small></div>
  <div class="about-stat"><b>{len(state["resources"])}</b><small>公开来源与观察入口</small></div>
  <div class="about-stat"><b>{len(state["curated"])}</b><small>线索 / 公告 / 装机 / 要闻 / 视频条目</small></div>
  <div class="about-stat"><b>{open_n}</b><small>截至 2026-12-25 官方仍开放的 BHS/旅检标</small></div>
</div>
<div class="about-grid">
  <section class="about-card"><h2>为什么是非洲雨林绿 + 赤金</h2>
  <div class="swatches">
    <div class="swatch"><i style="background:#0B3B2E"></i><b>雨林绿</b><code>#0B3B2E</code></div>
    <div class="swatch"><i style="background:#0D7B58"></i><b>翡翠绿</b><code>#0D7B58</code></div>
    <div class="swatch"><i style="background:#EAB851"></i><b>赤金</b><code>#EAB851</code></div>
    <div class="swatch"><i style="background:#F0F3EA"></i><b>鼠尾草底</b><code>#F0F3EA</code></div>
  </div>
  <p>中东平台偏发黄的沙色，让人联想到沙漠与海湾。非洲首版换成雨林绿、翡翠绿为骨架，以赤金作强调，浅底用鼠尾草绿替代沙黄——一眼可辨是同一品牌，但不是同一区域的换皮。</p>
  <div class="about-tags"><span class="about-tag">深绿导航与 Hero</span><span class="about-tag">金色开放标提示</span><span class="about-tag">浅鼠尾草纸面</span><span class="about-tag">CIMC Pteris 标识不变</span></div>
  <p class="about-foot-note">页眉、栏目标题、按钮、标签、图表与地图均沿用同一组颜色。地图轮廓来自 Natural Earth 公有领域 1:50m 数据，仅作市场定位，不构成边界立场。</p>
  </section>
  <section class="about-card"><h2>覆盖范围与数据分层</h2>
  <p>国家口径为 <b>UN M49 非洲 {N_CN} 国</b>：北非 6、西非 16、中非 9、东非 18、南部非洲 5（埃及归非洲）。西撒哈拉、索马里兰等非联合国会员实体不单列。</p>
  <p>数据分两层：<b>12 国</b>（南非、肯尼亚、埃塞俄比亚、尼日利亚、加纳、卢旺达、坦桑尼亚、乌干达、塞内加尔、科特迪瓦、摩洛哥、埃及）做过逐项人工复核，机场条目带业主、BHS／旅检证据与来源链接；<b>其余 42 国</b>的宏观指标（GDP、人均、增速、人口、面积）取自世界银行开放数据，机场清单取自 OurAirports 定期航班机场表，风险分档取自世界银行 WGI 政治稳定百分位——这些字段可复现，但没有逐条人工核到项目层面，页面已用「待核实」标明。</p>
  <div class="about-tags">{''.join(f'<span class="about-tag">{_e(c["name_zh"])} <b>{c["subregion"]}</b></span>' for c in state["countries"])}</div>
  <p>机场清单只列有定期航班的大型／中型机场（12 国为人工筛选的重点机场，其余按 OurAirports 自动筛出），不是全部机场统计。没有收录到的机场不视为空白，只是尚未进入清单。</p>
  <div class="about-quote">BHS／旅检线索、招标公告、装机与要闻仍只覆盖有实证的少数市场；国家层面的统计全集与项目层面的稀疏证据是两件事，页面把它们分开标注。</div>
  </section>

  <section class="about-card wide"><h2>证据口径：哪些数字能直接用于决策</h2>
  <ul>
    <li><b>宏观数据</b>：世界银行 2025 年现价 GDP、人均 GDP、实际增速、人口；国别页同时给出货币、语言、政治与安全背景。GDP 图表中的“高风险关注”仅为首版编辑判断，不是信用评级。</li>
    <li><b>开放招标</b>：仅统计公告本身明确涉及 BHS 或旅客安检、截至 2026-12-25 仍有未来截止日、且有官方/原公告链接的条目，目前 {open_n} 条（南非 CTIA8277/2026/RFP，截止 2027-01-15）。另有 {closed_n} 条已截止具体公告保留为证据，不混入开放标数量。</li>
    <li><b>项目线索</b>：{counts.get('lead_opportunity', 0)} 条，包括已授标、在建、规划与范围待核；每条的“范围等级”显示 explicit（公告/文件明确）或 monitor（需继续核实）。项目线索不等于可投标。</li>
    <li><b>历史装机</b>：{counts.get('historical_project', 0)} 条，覆盖 8 个市场；供应商、总包、系统部件、金额与备件均按公开证据填，未公开写“未公开”而非推测。</li>
    <li><b>招标门户</b>：{media_n} 个入口，标出首轮 HTTP 探测的可读/受限状态；入口页可读不等于存在相关招标，也不代表网站永远可达。</li>
    <li><b>国别要闻</b>：{counts.get('country_news', 0)} 条，保留原报道标题与发布时间。产业媒体、政府新闻稿与业主公告分开标明，任何金额或工期在行动前应回到原文/业主确认。</li>
    <li><b>旅检视频</b>：{counts.get('video', 0)} 条，首版仅放跨区域公开方案参考，均明确标注「非非洲装机」，点击可打开原视频平台；供应商演示视频不等同于中标或落地证据。</li>
  </ul>
  </section>

  <section class="about-card"><h2>五个入口，一套证据链</h2>
  <h3>首页</h3><p>今日更新、今日汇总、精选线索、旅检视频与往日归档入口；项目、招标、装机与要闻均来自同一份快照。</p>
  <h3>线索</h3><p>BHS / 旅检双方向；项目机会、专业厂商、机场动态入口三种视角；可按设备细分、国家、阶段、日期筛选。</p>
  <h3>招标</h3><p>默认看“具体公告”，包含状态、截止日、采购人、原文；切“招标门户”看 20 个官方与第三方入口的可读性。</p>
  <h3>过往项目</h3><p>按 BHS / 旅检拆分，按国家与设备细分筛选；卡片显示供应商、系统、金额与备件，点证据链看全部来源。</p>
  <h3>经济</h3><p>{N_CN} 国 GDP 对比 + {N_CN} 国统计口径总表 + 国别要闻 + 战略/历史资料 + {N_CN} 张国别卡，点进去是完整国别页（经济、政治、安全、机场表、相关线索）。</p>
  </section>

  <section class="about-card"><h2>怎么用与本地保存</h2>
  <p>直接双击本目录的 <b>index.html</b> 即可离线浏览；五个页面和 {N_CN} 张国别页之间的链接、筛选、搜索与详情弹窗不依赖服务器。外部原文、PDF、招标网站和地图来源需要联网。</p>
  <p>在“招标”页 2027-01-15 开放标的卡片上可按「归档到跟踪」，记录保存在当前浏览器的 localStorage；再次打开同一浏览器仍可看到。链接反馈也是本机队列，不会发送到网络。清除浏览器站点数据会清空这两类本机记录。</p>
  <div class="about-quote">这是一份研究快照，不构成投标资格、合同或法律意见。投标前请回到采购人原始公告、招标文件与官方答疑逐项核对。</div>
  </section>

  <section class="about-card wide"><h2>维护与复建</h2>
  <p>所有内容从仓库根目录的 <b>africa_radar/data/</b> 下 7 个 JSON 文件读取：{N_CN} 国档案、线索、招标公告、历史项目、国别要闻、资源目录与非洲边界数据。修改 JSON 后，在仓库根目录执行：</p>
  <code class="about-code"><span>python africa_radar/build.py</span>    # 重建 africa/ 五个主页面、{N_CN} 张国别页与快照
<span>python africa_radar/make_assets.py</span>  # 仅在更新地图底图/主题标识时运行
<span>python africa_radar/make_covers.py</span>  # 仅在更新封面图文字时运行</code>
  <p style="margin-top:9px">源模板与交互脚本分别保存在 <b>africa_radar/site_africa.js</b>、<b>africa_radar/data/</b>；站点本身不需要 Python 运行。中东平台保持原样：<a href="../airport_radar/index.html">中东 12 国平台 →</a> · <a href="../index.html">仓库总览入口 →</a></p>
  <p class="about-foot-note">首版快照：2026-12-25（北京时间） · 数据为公开来源整理，部分海外站点仅通过公开检索摘要复核，已用「待核」「未披露」标注不确定性。</p>
  </section>
</div>
</main>
<footer class="foot"><div class="shell">非洲首版 · 公开来源与证据链 · 数据截至 2026-12-25 · 投标与投资决策前请独立核验</div></footer>
</body></html>'''
    (OUT / "about.html").write_text(html_doc, encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    state = build_state()
    site_css = build_site(state)
    wb_path, airport_rows = build_workbook(state["countries"])
    print(f"Africa radar built: {len(state['countries'])} countries, "
          f"{len(state['resources'])} resources, {len(state['curated'])} curated items")
    print(f"Workbook: {wb_path.name} ({airport_rows} airport rows)")
    print("Open:", [x["title"] for x in state["curated"] if x["kind"] == "tender_notice" and x["status"] == "open"])
    return state


if __name__ == "__main__":
    main()
