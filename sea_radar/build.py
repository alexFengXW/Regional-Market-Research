"""Build the standalone Southeast-Asia radar from reviewed JSON data.

Usage (from repository root):

    python sea_radar/build.py

The Middle-East site in ../airport_radar is only read for its shared layout
and script.  Every file written by this script is under ../sea/.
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
OUT = REPO / "sea"
DATA = ROOT / "data"

SNAP_DATE = "2026-12-25"
SNAP_TIME = "2026-12-25T10:30:00+08:00"

PAGE_SPECS = {
    "home": ("index.html", "东南亚 11 国机场项目雷达", "BHS + PASSENGER SCREENING · SOUTHEAST ASIA"),
    "leads": ("leads.html", "项目线索 / 持续跟踪", "PROJECT WATCH · SEA"),
    "tenders": ("tenders.html", "招标 / 采购动态", "PROCUREMENT SIGNALS · SEA"),
    "history": ("history.html", "过往项目 / 装机地图", "INSTALLED BASE · SEA"),
    "economy": ("economy.html", "国别窗口 / 经济与局势", "COUNTRY INTELLIGENCE · SEA"),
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
        "sea-sg-t5-intra-bhs-2025",
        "sea-th-aot-terminal-program-2026",
        "sea-kh-kte-sita-bag-2025",
        "news-th-bkk-ct-2026",
        "sea-tl-dil-terminal-2026",
        "sea-vn-pqc-t2-ics-2026",
        "news-ph-naia-egate-2026",
        "sea-la-vte-terminal-2026",
        "news-id-injourney-ai-2026",
        "sea-id-cgk-t1a-2026",
    ],
    "leads": [
        "sea-vn-pqc-t2-ics-2026",
        "sea-th-aot-terminal-program-2026",
        "sea-id-cgk-t1a-2026",
        "sea-ph-naia-modernization-2026",
        "sea-la-vte-terminal-2026",
        "sea-tl-dil-terminal-2026",
        "sea-my-kul-t1-delay-2026",
        "sea-my-miri-terminal-2026",
        "sea-mm-rgn-t2-2026",
    ],
    "tenders": [
        "sea-sg-t5-intra-bhs-2025",
        "sea-ph-drp-bhs-pms-2026",
        "sea-th-bfv-inbound-conveyor-2025",
    ],
    "economy": [
        "news-id-injourney-ai-2026",
        "news-th-aot-160m-2026",
        "news-th-bkk-ct-2026",
        "news-ph-naia-bhs-upgrade-2026",
        "news-ph-naia-egate-2026",
        "news-kh-kte-opening-2025",
        "news-la-vte-groundbreaking-2026",
        "news-tl-dil-terminal-2026",
        "news-my-miri-2026",
        "news-vn-sgn-lth-2025",
        "news-sg-t5-bhs-2025",
        "news-mm-rgn-t2-2025",
        "news-bn-bwn-cargo-2026",
    ],
    "history": [
        "sea-vn-sgn-t3-bhs-2025",
        "sea-vn-lth-bhs-2025",
        "sea-my-kul-t1-bhs-upgrade-2022",
        "sea-th-aot-qps201-2026",
        "sea-th-bkk-hbs-surescan-2026",
        "sea-kh-kte-sita-bag-2025",
        "sea-ph-ilo-bhs-om-2026",
        "sea-ph-naia-t3-eds-2024",
        "sea-la-vte-japan-equipment-2026",
    ],
}

def _load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def _theme_hex(value):
    """Shift the Middle-East teal/sand palette to deep sea / peacock / sand.

    Hues are re-targeted by family so every contrast state in the original
    palette (alerts, pills, hover, disabled) survives the regional remap.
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
        nh, ns, nl = 212, 0.16, min(0.34, light + 0.16)
    elif light > 0.78 and 20 <= hue < 95:
        nh = 200 + (hue - 40) * 0.18
        ns = min(0.30, sat * 0.42 + 0.02)
        nl = min(0.975, light + 0.006) if light < 0.99 else light
    elif 150 <= hue <= 260:
        if light < 0.22:
            nh, ns, nl = 210, min(0.55, max(0.26, sat * 0.78)), min(0.40, light + 0.15)
        else:
            nh = 174 + (hue - 195) * 0.04
            ns = min(0.90, max(0.10, sat * 0.86))
            nl = light
    elif 45 <= hue < 95:
        nh = 40 + (hue - 60) * 0.16
        ns = min(0.82, max(0.56, sat * 0.98))
        nl = min(0.72, max(0.40, light * 1.05 + 0.05))
    elif 95 <= hue < 150:
        nh = 168 + (hue - 100) * 0.12
        ns = min(0.70, sat * 0.88)
    elif 10 <= hue < 45:
        nh = hue * 0.92 + 1.5
        ns = min(0.78, sat * 0.96)
    elif light < 0.25:
        nh, nl = 210, min(0.40, light + 0.15)
    rgb = colorsys.hls_to_rgb(nh / 360, nl, ns)
    out = "".join(f"{max(0, min(255, round(v * 255))):02x}" for v in rgb)
    if alpha < 0.999:
        out += f"{round(alpha * 255):02x}"
    return "#" + out

COUNTRY_HERO_CSS = (
    '\n/* Southeast-Asia country pages: unify the banner with the deep-sea palette */'
    '.cp-hero{background:linear-gradient(120deg,#0e3e60,#17547c 70%,#2b7ba6)!important}'
    '.cp-hero .en{color:#bfd8e6!important}'
)

def retheme_css(css: str) -> str:
    return re.sub(r"#[0-9a-fA-F]{3,8}\b", lambda m: _theme_hex(m.group(0)), css)


SEA_OVERRIDES = r"""
/* ---- Southeast Asia edition: deep sea navy + peacock teal + warm sand ---- */
:root{--navy:#1a5b86;--teal:#2aa08a;--yellow:#e8c27a;--ink:#16394b;--muted:#5c7583;--line:#d5e0e6;--bg:#eef4f6;--white:#ffffff;--card:#ffffff;--card-soft:#eaf1f5;--card-line:#d5e1e8;--region-base:#1a5b86;--region-deep:#10395a;--region-mid:#22688f;--region-sand:#e8c27a;--region-clay:#c98a4b;--region-olive:#4d8f8a}
body{background:var(--bg);color:var(--ink)}
.topbar{background:#e7eff3;border-bottom:2px solid #b3c9d4}
.brand{color:#1a5b86}
.topnav a{color:#2c5266}
.topnav a.current,.topnav a:hover{background:var(--card);box-shadow:inset 0 -3px var(--teal)}
.topnav .admin-link{border-color:#9dbccb}
.hero{background-color:#11395c;background-image:linear-gradient(96deg,#0e3e60 3%,#17547cd9 58%,#2b7ba6a6),url("__HERO_DATA__")}
.hero.leads{background-color:#12436a}.hero.tenders{background-color:#154a72}.hero.economy{background-color:#164d75}.hero.history{background-color:#134268}
.countries-subtitle{font-size:12.5px!important;color:#dbe9f0!important}
.regionbar{background:#e6eff3;border-bottom:1px solid #bfd4de}
.regionbar .lead{color:#4e6d7d}
.region-chip{background:#f7fbfd;border-color:#c2d6e0;color:#356075}
.region-chip b{color:#1a5b86}
.region-chip.active{background:var(--navy);border-color:var(--navy);color:#fff}
.region-chip.active b{color:#f3d79c}
.region-chip.region-jump{border-style:dashed;background:transparent;color:#3d6b7e}
.region-note{color:#6f8894}
.today-summary .sum.accent b{color:#8a6114}
.spot.lead{border-top-color:var(--teal)}.spot.tender{border-top-color:#d3a35c}.spot.portal{border-top-color:#6aa9bb}.spot.news{border-top-color:#9db8c4}
.card:before{background:#46b9a8}.card.new:before{background:#e8c27a}
.tag{background:#e6f1f3;color:#0f6f74}
.tag.stage.awarded{background:#fbf1dc;color:#8a6114}
.tag.stage.open{background:#dcf1ec;color:#12806c}
.tag.stage.closed{background:#eceff2;color:#75858f}
.video-card .frame{background:linear-gradient(140deg,#1a5b86,#2aa08a)}
#country-profiles .ccard{transition:transform .18s,border-color .18s}
#country-profiles .ccard:hover{transform:translateY(-3px);border-color:#8fc6d8}
/* keep long Chinese notes inside the fixed-height spotlight cards */
.spot.no-img .spot-body h3{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.spot.no-img .spot-body p{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
"""

def theme_template(doc: str) -> str:
    m = re.search(r"<style>(.*?)</style>", doc, re.S)
    if not m:
        return doc
    themed = retheme_css(m.group(1)) + SEA_OVERRIDES
    return doc[:m.start(1)] + themed + doc[m.end(1):]


def region_bar_html():
    return (
        '<a class="region-chip active" href="index.html">东南亚 11 国 <b>11</b></a>'
        '<span class="region-chip">中南半岛 5</span>'
        '<span class="region-chip">海洋东南亚 5</span>'
        '<span class="region-chip">东帝汶 1</span>'
        '<a class="region-chip region-jump" href="../airport_radar/index.html">中东 12 国 ↗</a>'
        '<a class="region-chip region-jump" href="../africa/index.html">非洲 12 国 ↗</a>'
        '<span class="region-note">首版 11 个优先市场 · 海蓝 / 孔雀绿 / 暖沙 · 非东盟十国口径</span>'
    )

COUNTRIES_LINE = (
    "<b>首发 11 国</b>印度尼西亚 · 泰国 · 越南 · 菲律宾 · 马来西亚 · 新加坡 · "
    "缅甸 · 柬埔寨 · 老挝 · 文莱 · 东帝汶"
)

HERO_LABELS = [
    ("mm", "缅甸", 10.3, 25.5),
    ("th", "泰国", 19.2, 37.5),
    ("la", "老挝", 24.6, 30.8),
    ("vn", "越南", 32.8, 35.8),
    ("kh", "柬埔寨", 26.9, 42.3),
    ("ph", "菲律宾", 59.6, 35.9),
    ("my", "马来西亚", 20.2, 58.3),
    ("sg", "新加坡", 26.9, 66.0),
    ("bn", "文莱", 46.1, 58.5),
    ("id", "印度尼西亚", 44.9, 67.8),
    ("tl", "东帝汶", 68.5, 84.8),
]

def hero_map_wrap_html():
    labels = "".join(
        f'<span class="hl" style="--x:{x}%;--y:{y}%">'
        f'<img src="thumbs/flags/{iso}.png" alt="" loading="lazy"><b>{name}</b></span>'
        for iso, name, x, y in HERO_LABELS
    )
    return (
        '<div class="hero-map-wrap only-home" aria-hidden="true">'
        '<img class="hero-map" src="assets/region-map-sea.svg" alt="">'
        f'<div class="hero-labels">{labels}</div></div>'
    )


def _make_resources(countries, resdata):
    resources, accesses = [], []

    def add(**kw):
        rid = len(resources) + 1
        row = {
            "id": rid, "region": "sea", "is_active": 1,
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

    # Background: World Bank data for each of the twelve markets.
    for c in countries:
        m = c["macro"]
        summary = (
            f"世界银行公开指标（{m['year']}）：GDP {m['gdp_usd']/1e9:,.1f} 亿美元、"
            f"人均 {m['gdp_pc']:,.1f} 美元、实际增速 {m['growth']:+.1f}%、人口 {m['pop']:,}。"
            "用于区域规模与增长比较，不构成项目证据。"
        )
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
            "gdp_bn": round(m["gdp_usd"] / 1e9, 2), "gdp_pc": m["gdp_pc"],
            "growth": m["growth"], "pop": m["pop"], "risk": c["risk"], "year": m["year"],
        }
        c["region"] = "sea"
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
        r"<style>(.*?)</style>", lambda m: "<style>" + retheme_css(m.group(1)) + COUNTRY_HERO_CSS + "</style>", template, count=1, flags=re.S
    )
    logo = base64.b64encode((ME / "logo.png").read_bytes()).decode("ascii")
    hero = base64.b64encode((OUT / "assets" / "hero-sea.svg").read_bytes()).decode("ascii")
    css_shared = site_css.replace("__HERO_DATA__", "data:image/svg+xml;base64," + hero)
    written = []
    for p in state["countries"]:
        iso = p["iso"]
        doc = template.replace("__STYLE__", css_shared)
        # header + region bar

        doc = doc.replace("<title>__NAME_ZH__ 国别页｜德利BHS资源雷达</title>", "<title>__NAME_ZH__ 国别页｜德利BHS资源雷达 · 东南亚</title>")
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
.cp-map .cp-map-svg{border-radius:14px;border:1px solid #cbdde8}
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
        doc = doc.replace("本页数据来自公开统计与官方发布，标注年份；未能核实的字段写「未披露」，核查日期 2026-12-11，不做推测性填充。",
                          "本页数据来自公开统计、官方发布与公开报道，标注年份；未能核实的字段写「未披露」或「待核实」，首版快照 2026-12-25。")
        # remove any unknown double-underscore token if one was accidentally left from the imported template
        leftover = re.findall(r"__[A-Z][A-Z0-9_]+__", doc)
        if leftover:
            raise SystemExit(f"unresolved tokens in country-{iso}.html: {leftover[:5]}")
        (OUT / f"country-{iso}.html").write_text(doc, encoding="utf-8")
        written.append(f"country-{iso}.html")
    return written


def build_site(state):
    site_raw = (ME / "site.template.html").read_text(encoding="utf-8")
    script = (ROOT / "site_sea.js").read_text(encoding="utf-8").replace("</", "<\\/")
    logo = base64.b64encode((ME / "logo.png").read_bytes()).decode("ascii")
    hero = base64.b64encode((OUT / "assets" / "hero-sea.svg").read_bytes()).decode("ascii")
    snapshot = json.dumps(state, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    terms = json.dumps({"components": [], "terms": [], "general": []}, ensure_ascii=False)
    site_themed = theme_template(site_raw)
    site_css = re.search(r"<style>(.*?)</style>", site_themed, re.S).group(1)
    total_airports = sum(len(c.get("major_airports") or []) for c in state["countries"])
    for kind, (filename, title, eyebrow) in PAGE_SPECS.items():
        doc = site_themed
        # Head, brand and shared chrome. These exact strings come from the ME12 template.
        doc = doc.replace("<title>__PAGE_TITLE__｜德利BHS资源雷达</title>", f"<title>{title}｜德利BHS资源雷达 · 东南亚</title>")
        doc = doc.replace('content="#16394b"', 'content="#1a5b86"')
        doc = doc.replace('<a href="admin.html" class="admin-link">维护后台</a>', '<a href="about.html" class="admin-link">首版说明</a>')
        # Big square map + labelled flags on home; wide alias map on the other pages
        # (matches the scoped design introduced upstream on 2026-12-25 11:13).
        doc = doc.replace('<img class="hero-map-wide" src="assets/region-map-me-wide.svg" alt="">',
                          '<img class="hero-map-wide" src="assets/region-map-sea-wide.svg" alt="">')
        doc, nhero = re.subn(r'<div class="hero-map-wrap[^"]*".*?</div></div>(?=<div class="shell">)', lambda _m: hero_map_wrap_html(), doc, count=1, flags=re.S)
        if nhero != 1:
            raise SystemExit('ME hero-map wrapper not found — upstream template changed; update build.py hero handling')
        doc = re.sub(r'(<p class="countries-subtitle[^"]*">).*?</p>', lambda m: m.group(1) + COUNTRIES_LINE + "</p>", doc, count=1)
        # Regional copy and the Africa airport workbook.
        doc = doc.replace("<i>中东 12 国</i>", "<i>东南亚 11 国</i>")
        doc = doc.replace("万亿美元 · 2024 现价", "万亿美元 · 2025 现价")
        doc = doc.replace("高风险国家", "高风险关注国家")
        doc = doc.replace("中东 12 国机场与航站楼明细（131 座机场）", f"东南亚 11 国重点机场与实证线索（{total_airports} 座机场）")
        doc = doc.replace("每座机场一行，含 12 国 131 座机场的 2025 客流、Terminal A–D 航站楼明细、Stand / PBB、CT Count、BPH、BHS 供应商与逐项来源链接。未披露字段留空。",
                          "每座机场一行，含 11 国重点机场的公开启用年份、业主、BHS/安检要点与来源链接。未披露字段留空，不代表没有系统；本表为首版观察清单，不是东南亚机场统计全量。")
        doc = doc.replace('href="assets/中东12国机场详情.xlsx"', 'href="assets/东南亚11国重点机场.xlsx"')
        doc = doc.replace("每国一页：经济、局势、行政区划、执政格局与机场线索", "每国一页：宏观与营商环境、重点机场、BHS / 旅检线索与证据来源")
        doc = doc.replace("国别专页</h2>", "东南亚 11 国 · 国别专页</h2>")
        doc = doc.replace("站内记录分清原站日期、观察日期与核查日期。第三方转载、报价和宣传视频不等于官方开放招标或合同金额。",
                          "东南亚首版 · 快照 2026-12-25 · 公开来源与证据链。第三方转载、报价和宣传材料不等于官方开放招标或合同金额；未核实项已标注「待核」。")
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
            "__PAGE_DESC__": "",
            "__PAGE_SCRIPT__": script,
            "__REGION_BAR__": region_bar_html(),
        }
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
.about-hero{position:relative;overflow:hidden;color:#fff;background:linear-gradient(110deg,#0e3e60 0%,#1a5b86 48%,#2f83ad 100%)}
.about-hero .shell{display:flex;align-items:center;justify-content:space-between;gap:32px;padding-top:38px;padding-bottom:38px}
.about-hero h1{font-size:clamp(30px,4vw,51px);line-height:1.14;margin:10px 0 12px;letter-spacing:-.015em}
.about-hero p{max-width:800px;margin:0;color:#d4e6ef;font-size:14px;line-height:1.85}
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
.about-card p,.about-card li{font-size:13px;line-height:1.85;color:#3f6274}
.about-card ul,.about-card ol{padding-left:19px;margin:6px 0}
.about-card li{margin:4px 0}
.about-card a{color:var(--teal);font-weight:750}
.about-tags{display:flex;flex-wrap:wrap;gap:6px;margin:9px 0 5px}
.about-tag{display:inline-flex;align-items:center;gap:5px;border:1px solid var(--line);background:var(--soft);border-radius:99px;padding:4px 10px;font-size:11.5px;color:#2c5568}
.about-tag b{font-size:11px;color:#8a6631;font-weight:750}
.swatches{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:13px 0 4px}
.swatch{background:#fbfdfe;border:1px solid var(--line);border-radius:11px;overflow:hidden}
.swatch i{display:block;height:60px}
.swatch b{display:block;font-size:12.5px;padding:8px 10px 1px;color:var(--ink)}
.swatch code{display:block;font-size:10.5px;padding:0 10px 9px;color:var(--muted)}
.about-quote{background:#f8f5ec;border-left:4px solid var(--yellow);border-radius:0 10px 10px 0;padding:10px 14px;margin:10px 0;color:#6b5730;font-size:12.5px;line-height:1.75}
.about-code{display:block;background:var(--navy);color:#d9e9f1;border-radius:9px;padding:11px 14px;font:12px/1.75 ui-monospace,Consolas,monospace;overflow:auto;white-space:pre-wrap}
.about-code span{color:var(--yellow)}
.about-links{display:flex;gap:9px;flex-wrap:wrap;margin-top:12px}
.about-links a{display:inline-flex;text-decoration:none;font-size:12px;font-weight:800;border:1px solid #b7d2e0;border-radius:8px;padding:7px 11px;background:#f7fbfd}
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
    nav = (
        '<nav class="topnav" aria-label="主导航"><a href="index.html">首页</a><a href="leads.html">线索</a>'
        '<a href="tenders.html">招标</a><a href="history.html">过往项目</a><a href="economy.html">经济</a>'
        '<a href="about.html" class="admin-link current">首版说明</a></nav>'
    )
    html_doc = f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#1a5b86"><title>首版说明｜德利BHS资源雷达 · 东南亚</title>
<style>{css}</style></head><body data-page="about">
<header class="topbar"><div class="shell"><a class="brand" href="index.html"><img src="data:image/png;base64,{logo}" alt="CIMC Pteris"><span>德利BHS资源雷达</span></a>{nav}</div></header>
<div class="regionbar"><div class="shell"><span class="lead">区域</span>{region_bar_html()}</div></div>
<section class="about-hero"><div class="shell"><div><span class="eyebrow">ABOUT THIS EDITION · SOUTHEAST ASIA</span>
<h1>海蓝 × 孔雀绿 × 暖沙</h1>
<p>同一个德利 BHS 资源雷达、同一套五页结构与证据链；东南亚首版从 11 个优先市场起步，用更清冷的海域配色区分区域身份，与中东沙色、非洲雨林绿形成三代同源的视觉族。</p></div>
<img src="assets/region-sea.svg" alt="东南亚 11 国区域标识"></div></section>
<main class="shell about-main">
<div class="about-stats">
  <div class="about-stat"><b>11</b><small>首版优先市场（东盟十国 + 东帝汶）</small></div>
  <div class="about-stat"><b>{len(state["resources"])}</b><small>公开来源与观察入口</small></div>
  <div class="about-stat"><b>{len(state["curated"])}</b><small>线索 / 公告 / 装机 / 要闻条目</small></div>
  <div class="about-stat"><b>{open_n}</b><small>截至 2026-12-25 官方仍开放的 BHS/旅检标</small></div>
</div>
<div class="about-grid">
  <section class="about-card"><h2>为什么是海蓝 + 孔雀绿 + 暖沙</h2>
  <div class="swatches">
    <div class="swatch"><i style="background:#1A5B86"></i><b>海蓝</b><code>#1A5B86</code></div>
    <div class="swatch"><i style="background:#2AA08A"></i><b>孔雀绿</b><code>#2AA08A</code></div>
    <div class="swatch"><i style="background:#E8C27A"></i><b>暖沙</b><code>#E8C27A</code></div>
    <div class="swatch"><i style="background:#EEF4F6"></i><b>海雾底</b><code>#EEF4F6</code></div>
  </div>
  <p>中东平台是沙色，非洲平台是雨林绿与赤金；东南亚是群岛与长海岸线，主色取海蓝作导航与 Hero，孔雀绿承接互动与状态，暖沙保留品牌里一贯的强调色。三个平台放在一起，能一眼分辨区域，但仍是同一套版式与证据口径。</p>
  <div class="about-tags"><span class="about-tag">海蓝导航与 Hero</span><span class="about-tag">孔雀绿互动状态</span><span class="about-tag">暖沙开放标提示</span><span class="about-tag">CIMC Pteris 标识不变</span></div>
  <p class="about-foot-note">页眉、栏目标题、按钮、标签、图表与地图均沿用同一组颜色。地图轮廓来自 Natural Earth 公有领域 1:50m 数据（仅取 11 国），仅作市场定位，不构成边界立场。</p>
  </section>
  <section class="about-card"><h2>首版范围与选择</h2>
  <p>首版取 <b>11 个航空市场</b>：东盟十国全数纳入，另加东帝汶。东帝汶虽为东盟观察员并于 2025 年原则性获批入盟，其帝力机场扩建由 ADB 与 JICA 分别融资，是区域内少数仍在招标窗口的航站楼项目，故单列一国。</p>
  <div class="about-tags">{''.join(f'<span class="about-tag">{_e(c["name_zh"])} <b>{c["subregion"]}</b></span>' for c in state["countries"])}</div>
  <p>这是「优先市场首版」，不是东南亚全部机场的统计全量。机场清单只列能核到业主、启用年份或项目证据的重点机场；未收录的机场不视为空白，只是尚未进入首版范围。</p>
  <div class="about-quote">与中东/非洲平台一样：资源、线索、公告、历史项目、国家档案五类字段固定，后续扩围只需补数据，不必另起一套站点。</div>
  </section>

  <section class="about-card wide"><h2>证据口径：哪些数字能直接用于决策</h2>
  <ul>
    <li><b>宏观数据</b>：世界银行 2025 年现价 GDP、人均 GDP、实际增速、人口；国别页同时给出货币、语言、政治与安全背景。GDP 图表中的「高风险关注」仅为首版编辑判断，不是信用评级。</li>
    <li><b>开放招标</b>：仅统计公告本身明确涉及 BHS 或旅客安检、截至 2026-12-25 仍有未来截止日、且有官方/原公告链接的条目，目前 {open_n} 条。已截止公告（{closed_n} 条）保留为证据，不混入开放标数量。</li>
    <li><b>项目线索</b>：{counts.get('lead_opportunity', 0)} 条，包括已授标、在建、规划与范围待核；每条的「范围等级」显示 explicit（公告/文件明确）或 vague/monitor（需继续核实）。项目线索不等于可投标。</li>
    <li><b>历史装机</b>：{counts.get('historical_project', 0)} 条，越南、马来西亚、菲律宾、泰国、柬埔寨、老挝均有可核条目；供应商、总包、系统部件与金额按公开证据填，未公开写「未公开」而非推测。泰国两笔旅检授标（SureScan 的 HBS 改造、Rohde &amp; Schwarz 的毫米波安检门）是目前区域最明确的旅检证据。</li>
    <li><b>招标门户</b>：{media_n} 个入口，标出首轮 HTTP 探测的可读/受限状态（2026-12-25）。印尼 LPSE 返 502、越南 muasamcong 与老挝业主站 TLS 失败，均已如实标注；入口页可读不等于存在相关招标。</li>
    <li><b>国别要闻</b>：{counts.get('country_news', 0)} 条，覆盖 11 国，保留原报道标题与发布时间，并标明发布方是业主、政府还是媒体。</li>
    <li><b>旅检视频</b>：首版未收录。未核到可确认原片与安装实景的视频，宁缺不凑；需要时可直接补 videos.json。</li>
  </ul>
  </section>

  <section class="about-card"><h2>五个入口，一套证据链</h2>
  <h3>首页</h3><p>今日更新、精选线索、招标、装机与要闻，全部来自同一份快照；右侧方形地图标注 11 国国旗。</p>
  <h3>线索</h3><p>BHS / 旅检双方向；项目机会、专业厂商、机场动态入口三种视角；可按设备细分、国家、阶段筛选。</p>
  <h3>招标</h3><p>默认看具体公告，含状态、截止日、采购人、原文；切「招标门户」看 14 个官方与第三方入口的可读性。</p>
  <h3>过往项目</h3><p>按 BHS / 旅检拆分；卡片显示供应商、总包、系统与金额，点证据链看全部来源。</p>
  <h3>经济</h3><p>11 国 GDP 对比 + 国别要闻 + 战略资料 + 国别卡，点进去是完整国别页（经济、政治、安全、机场表、相关线索）。</p>
  </section>

  <section class="about-card"><h2>怎么用与本地保存</h2>
  <p>直接双击本目录的 <b>index.html</b> 即可离线浏览；五个页面和 11 张国别页之间的链接、筛选、搜索与详情弹窗不依赖服务器。外部原文、PDF、招标网站和地图来源需要联网。</p>
  <p>「归档到跟踪」与链接反馈记录保存在当前浏览器的 localStorage，不发送到网络；清除站点数据会清空。</p>
  <div class="about-quote">这是一份研究快照，不构成投标资格、合同或法律意见。投标前请回到采购人原始公告、招标文件与官方答疑逐项核对。</div>
  </section>

  <section class="about-card wide"><h2>维护与复建</h2>
  <p>所有内容从仓库根目录的 <b>sea_radar/data/</b> 下读取：11 国档案、线索、招标公告、历史项目、国别要闻、视频、资源目录与边界数据。修改 JSON 后在仓库根目录执行：</p>
  <code class="about-code"><span>python sea_radar/build.py</span>    # 重建 sea/ 五个主页面、11 张国别页与快照
<span>python sea_radar/make_assets.py</span>  # 仅在更新地图底图/主题标识时运行
<span>python sea_radar/make_covers.py</span>  # 仅在更新封面图文字时运行</code>
  <p style="margin-top:9px">源模板与交互脚本分别保存在 <b>sea_radar/site_sea.js</b>、<b>sea_radar/data/</b>；站点本身不需要 Python 运行。中东与非洲平台保持原样：<a href="../airport_radar/index.html">中东 12 国平台 →</a> · <a href="../africa/index.html">非洲 12 国平台 →</a> · <a href="../index.html">仓库总览入口 →</a></p>
  <p class="about-foot-note">首版快照：2026-12-25（北京时间） · 公开来源整理，已用「待核」「未披露」标注不确定性。</p>
  </section>
</div>
</main>
<footer class="foot"><div class="shell">东南亚首版 · 公开来源与证据链 · 数据截至 2026-12-25 · 投标与投资决策前请独立核验</div></footer>
</body></html>'''
    (OUT / "about.html").write_text(html_doc, encoding="utf-8")

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    state = build_state()
    site_css = build_site(state)
    wb_path, airport_rows = build_workbook(state["countries"])
    print(f"Southeast-Asia radar built: {len(state['countries'])} countries, "
          f"{len(state['resources'])} resources, {len(state['curated'])} curated items")
    print(f"Workbook: {wb_path.name} ({airport_rows} airport rows)")
    print("Open:", [x["title"] for x in state["curated"] if x["kind"] == "tender_notice" and x["status"] == "open"])
    return state


if __name__ == "__main__":
    main()
