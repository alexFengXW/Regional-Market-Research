"""Build the repository-root index.html.

The generated site lives under airport_radar/. A person who downloads the
repository should be able to double-click one file at the top level and see
what the platform contains, without installing Python or starting a server.
"""
from __future__ import annotations

import base64
import collections
import html
import json
from pathlib import Path

import storage

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
OUT = REPO / 'index.html'

COUNTRY_ORDER = ('sa', 'ae', 'qa', 'kw', 'bh', 'om', 'iq', 'jo', 'lb', 'sy', 'ye', 'tr')
def africa_banner_html():
    """A visual bridge from the ME landing to the standalone Africa edition."""
    cur = {}
    open_n = countries = curated_n = resources_n = 0
    try:
        cur = json.loads((REPO / 'africa' / 'snapshot.json').read_text(encoding='utf-8'))
        countries = len(cur.get('countries') or [])
        curated_n = len(cur.get('curated') or [])
        resources_n = sum(1 for r in cur.get('resources') or [] if r.get('is_active'))
        open_n = sum(1 for x in cur.get('curated') or [] if x.get('kind') == 'tender_notice' and x.get('status') == 'open')
    except Exception:
        pass
    return f'''<div class="africa-banner">
<img class="africa-badge" src="africa/assets/region-africa.svg" alt="非洲 12 国区域标识">
<div class="africa-copy"><div class="eyebrow">AFRICA EDITION · 2026-12-25</div>
<h2>新增非洲 12 国平台 <span>雨林绿 × 赤金</span></h2>
<p>独立的五页结构、12 张国别页与 40 座重点机场。埃塞俄比亚比绍夫图、肯尼亚 JKIA、摩洛哥卡萨布兰卡等 BHS 线索，以及 ACSA 九机场 3D CT 换装、加纳/塞内加尔旅检升级等旅检信号，均按与中东平台相同的证据链整理。</p>
<div class="africa-chips"><span>首发 {countries} 国</span><span>{resources_n} 个来源与入口</span><span>{curated_n} 条证据</span><span>{open_n} 条开放 BHS/旅检标</span></div></div>
<a class="africa-open" href="africa/index.html">进入非洲平台 <span aria-hidden="true">→</span></a></div>'''



def sea_banner_html():
    """A visual bridge from the ME landing to the standalone Southeast-Asia edition."""
    cur = {}
    open_n = countries = curated_n = resources_n = 0
    try:
        cur = json.loads((REPO / 'sea' / 'snapshot.json').read_text(encoding='utf-8'))
        countries = len(cur.get('countries') or [])
        curated_n = len(cur.get('curated') or [])
        resources_n = sum(1 for r in cur.get('resources') or [] if r.get('is_active'))
        open_n = sum(1 for x in cur.get('curated') or [] if x.get('kind') == 'tender_notice' and x.get('status') == 'open')
    except Exception:
        pass
    return f'''<div class="africa-banner sea-banner">
<img class="africa-badge" src="sea/assets/region-sea.svg" alt="东南亚 11 国区域标识">
<div class="africa-copy"><div class="eyebrow">SOUTHEAST ASIA EDITION · 2026-12-25</div>
<h2>新增东南亚 11 国平台 <span>深海蓝 × 孔雀绿 × 暖沙</span></h2>
<p>独立的五页结构、11 张国别页与 38 座重点机场。越南新山一 T3 与隆城（Vanderlande）、马来西亚 KLIA T1 升级（VL T7 联合体）、柬埔寨德崇机场（SITA 追踪）、菲律宾伊洛伊洛 BHS 维保授标，以及泰国 AOT 的 HBS 改造与毫米波安检门中标，均按与中东、非洲平台相同的证据链整理。</p>
<div class="africa-chips"><span>首发 {countries} 国</span><span>{resources_n} 个来源与入口</span><span>{curated_n} 条证据</span><span>{open_n} 条开放 BHS/旅检标</span></div></div>
<a class="africa-open sea-open" href="sea/index.html">进入东南亚平台 <span aria-hidden="true">→</span></a></div>'''

KIND_NAMES = {
    'lead_opportunity': '项目线索',
    'tender_notice': '招标公告',
    'historical_project': '过往项目',
    'video': '旅检视频',
    'country_news': '国别要闻',
    'project_contact': '公开触达',
    'portal_update': '入口观察',
}


def _e(value):
    return html.escape(str(value if value not in (None, '') else ''))


def _num(value):
    return f'{int(value):,}'


def _when(value):
    text = str(value or '')
    return text[:16].replace('T', ' ') if len(text) >= 16 else text


def build(state=None):
    state = state or storage.state()
    con = storage.db()
    try:
        total_sources = con.execute('SELECT COUNT(*) FROM resources').fetchone()[0]
        active_sources = con.execute('SELECT COUNT(*) FROM resources WHERE is_active=1').fetchone()[0]
        tender_active = con.execute(
            "SELECT COUNT(*) FROM resources WHERE is_active=1 AND section='tender'"
        ).fetchone()[0]
    finally:
        con.close()

    curated = state.get('curated') or []
    counts = collections.Counter(x.get('kind') for x in curated)
    country_counts = collections.Counter(
        (x.get('country'), x.get('kind')) for x in curated
    )
    profiles = {p.get('iso'): p for p in (state.get('countries') or [])}
    iso_order = [iso for iso in COUNTRY_ORDER if iso in profiles]
    # 只补 COUNTRY_ORDER 之外但仍在当前区域内的国家；埃及已归入非洲，不再出现在首页
    iso_order += [iso for iso in profiles
                  if iso not in iso_order and iso != 'eg']

    logo = base64.b64encode((ROOT / 'logo.png').read_bytes()).decode('ascii')
    built_at = _when(state.get('generated_at'))
    server_date = _e(state.get('server_date'))

    country_cards = []
    for iso in iso_order:
        p = profiles[iso]
        name = _e(p.get('name_zh'))
        name_en = _e(p.get('name_en'))
        airports = len(p.get('major_airports') or [])
        lead = country_counts[(p.get('name_zh'), 'lead_opportunity')]
        tender = country_counts[(p.get('name_zh'), 'tender_notice')]
        history = country_counts[(p.get('name_zh'), 'historical_project')]
        country_cards.append(
            f'<a class="country" href="airport_radar/country-{iso}.html">'
            f'<div class="country-head"><b>{name}</b><span>{iso.upper()}</span></div>'
            f'<div class="country-en">{name_en}</div>'
            f'<div class="country-stats"><span>机场 {airports}</span>'
            f'<span>线索 {lead}</span><span>公告 {tender}</span><span>过往 {history}</span></div>'
            f'</a>'
        )

    inventory = []
    for kind, label in KIND_NAMES.items():
        inventory.append(
            f'<span class="inv"><b>{_num(counts.get(kind, 0))}</b>{label}</span>'
        )

    page = TEMPLATE
    replacements = {
        '__LOGO__': 'data:image/png;base64,' + logo,
        '__TOTAL_SOURCES__': _num(total_sources),
        '__ACTIVE_SOURCES__': _num(active_sources),
        '__TENDER_ACTIVE__': _num(tender_active),
        '__CURATED__': _num(len(curated)),
        '__COUNTRY_COUNT__': str(len(iso_order)),
        '__COUNTRY_CARDS__': ''.join(country_cards),
        '__INVENTORY__': ''.join(inventory),
        '__AFRICA_BANNER__': africa_banner_html(),
        '__SEA_BANNER__': sea_banner_html(),
        '__BUILT_AT__': _e(built_at),
        '__SERVER_DATE__': server_date,
    }
    for token, value in replacements.items():
        page = page.replace(token, value)
    OUT.write_text(page, encoding='utf-8')
    return OUT


TEMPLATE = r'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#0a3644">
<title>德利 BHS 资源雷达｜总览入口</title>
<style>
:root{--navy:#0a3644;--deep:#082d38;--teal:#087f94;--yellow:#dce01f;--ink:#14333e;--muted:#687d79;--line:#ded6bf;--bg:#f2eee1;--card:#fbf8ee;--soft:#f7f1e2;--clay:#b56a3c}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 Inter,-apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",sans-serif}a{color:var(--teal)}
.shell{max-width:1320px;margin:auto;padding:0 32px}
.top{position:sticky;top:0;z-index:20;background:#f7f2e4e8;border-bottom:1px solid var(--line);backdrop-filter:blur(14px)}
.top .shell{display:flex;align-items:center;justify-content:space-between;gap:20px;min-height:68px}
.brand{display:flex;align-items:center;gap:12px;text-decoration:none;color:var(--ink)}
.brand img{width:166px;height:44px;object-fit:contain;display:block}
.brand span{font-size:12px;color:var(--muted);border-left:1px solid #cfc5aa;padding-left:12px;line-height:1.35}
.nav{display:flex;align-items:center;gap:4px;flex-wrap:wrap}
.nav a{color:#31545d;text-decoration:none;font-size:13px;padding:7px 10px;border-radius:7px}
.nav a:hover{background:var(--card);color:var(--navy)}
.nav .download{background:var(--navy);color:#fff;border-radius:8px;padding:8px 13px}
.nav .africa-cta{background:#0b3b2e;color:#ffe3a5}
.nav .africa-cta:hover{background:#16583f;color:#fff}
.hero{position:relative;overflow:hidden;background:var(--navy);color:#fff}
.hero:before{content:"";position:absolute;inset:0;background-image:linear-gradient(#ffffff0d 1px,transparent 1px),linear-gradient(90deg,#ffffff0d 1px,transparent 1px);background-size:46px 46px;mask-image:linear-gradient(90deg,#000,transparent 78%)}
.hero:after{content:"";position:absolute;right:-150px;top:-210px;width:620px;height:620px;border:1px solid #dce01f35;border-radius:50%;box-shadow:0 0 0 70px #dce01f08,0 0 0 140px #dce01f05;pointer-events:none}
.hero .shell{position:relative;z-index:1;padding-top:58px;padding-bottom:46px}
.kicker{font-size:11px;letter-spacing:.2em;font-weight:800;color:var(--yellow)}
.hero h1{font-size:clamp(38px,5vw,70px);line-height:1.04;letter-spacing:-.02em;margin:12px 0 14px;max-width:880px}
.hero .lead{font-size:16px;line-height:1.85;color:#d3e5e5;max-width:760px;margin:0}
.hero .lead b{color:#fff;font-weight:750}
.btn.africa{background:#0b3b2e;color:#ffe3a5;border-color:#eab851}
.btn.sea{background:#0a2e4a;color:#f2d79c;border-color:#e8c27a}
.cta{display:flex;gap:10px;flex-wrap:wrap;margin-top:25px}
.btn{display:inline-flex;align-items:center;gap:8px;text-decoration:none;border-radius:9px;padding:11px 17px;font-weight:800;font-size:13px;border:1px solid #ffffff2b}
.btn.primary{background:var(--yellow);color:#152d32;border-color:var(--yellow)}
.btn.ghost{color:#e7f2f2;background:#ffffff0a}
.btn:hover{transform:translateY(-1px)}
.hero-stats{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:#ffffff1f;border:1px solid #ffffff1f;border-radius:13px;overflow:hidden;margin-top:34px;max-width:860px}
.hero-stat{background:#0b3a47;padding:13px 16px}
.hero-stat b{display:block;font-size:26px;line-height:1.1;color:#fff}
.hero-stat small{display:block;color:#a9c9cb;font-size:11px;margin-top:4px}
main{padding:40px 0 60px}
.section{margin-bottom:46px;scroll-margin-top:84px}
.section-head{display:flex;align-items:end;justify-content:space-between;gap:16px;margin-bottom:16px}
.section-head h2{font-size:26px;margin:0;line-height:1.2}
.section-head p{margin:5px 0 0;color:var(--muted);font-size:13px}
.eyebrow{font-size:10px;letter-spacing:.18em;color:var(--teal);font-weight:850;margin-bottom:5px}
.entries{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}
.entry{display:flex;flex-direction:column;min-height:190px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px;text-decoration:none;color:var(--ink);position:relative;overflow:hidden;transition:transform .18s,border-color .18s}
.entry:hover{transform:translateY(-3px);border-color:#a9c9c9}
.entry .n{font-size:11px;letter-spacing:.12em;color:#8b9b92;font-weight:800}
.entry h3{font-size:20px;margin:24px 0 7px;line-height:1.25}
.entry p{font-size:12.5px;line-height:1.65;color:#5b7377;margin:0}
.entry .go{margin-top:auto;padding-top:17px;font-size:12px;font-weight:800;color:var(--teal)}
.entry.primary{background:var(--navy);border-color:var(--navy);color:#fff}
.entry.primary .n{color:#9dc2c5}.entry.primary p{color:#c8dedf}.entry.primary .go{color:var(--yellow)}
.entry.primary:after{content:"";position:absolute;right:-36px;bottom:-44px;width:130px;height:130px;border:1px solid #dce01f42;border-radius:50%}
.ledger{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:12px}
.ledger .cell{background:var(--soft);border:1px solid var(--line);border-radius:12px;padding:15px 17px}
.ledger b{display:block;font-size:29px;line-height:1.15}
.ledger span{display:block;font-size:11.5px;color:var(--muted);margin-top:2px}
.inventory{display:flex;flex-wrap:wrap;gap:7px;margin-top:10px}
.inv{display:inline-flex;align-items:baseline;gap:6px;background:var(--card);border:1px solid var(--line);border-radius:99px;padding:5px 11px;font-size:11.5px;color:#577075}
.inv b{font-size:14px;color:var(--ink)}
.countries{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.country{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 15px;text-decoration:none;color:var(--ink);transition:transform .16s,border-color .16s}
.country:hover{transform:translateY(-2px);border-color:#9ec7c8}
.country-head{display:flex;align-items:center;justify-content:space-between;gap:8px}
.country-head b{font-size:16px}.country-head span{font-size:10px;color:#80918c;letter-spacing:.08em}
.country-en{font-size:10.5px;color:#7b8d88;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:1px}
.country-stats{display:flex;flex-wrap:wrap;gap:5px 9px;margin-top:11px;padding-top:9px;border-top:1px solid #e8e0cc;font-size:10.5px;color:#5e777a}

.africa-banner{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:22px;background:linear-gradient(108deg,#06261d,#0b3b2e 48%,#125c46);border:1px solid #d0ac5c;border-radius:20px;padding:20px 24px;color:#fff;box-shadow:0 18px 44px #0b3b2e24;overflow:hidden}
.africa-badge{width:142px;height:142px;display:block;filter:drop-shadow(0 14px 28px #0005)}
.africa-copy .eyebrow{color:#eab851;font-size:10.5px;font-weight:850;letter-spacing:.18em;margin-bottom:5px}
.africa-banner h2{font-size:26px;line-height:1.2;margin:0 0 7px;letter-spacing:-.01em}
.africa-banner h2 span{display:inline-block;font-size:12px;font-weight:750;border:1px solid #eab85180;color:#ffe3a5;border-radius:99px;padding:3px 10px;margin-left:8px;vertical-align:3px;letter-spacing:.05em}
.africa-banner p{margin:0;color:#cfe5d9;font-size:12.5px;line-height:1.8;max-width:760px}
.africa-chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:9px}
.africa-chips span{display:inline-flex;border:1px solid #ffffff25;background:#ffffff10;border-radius:99px;padding:3px 9px;font-size:11px;color:#d9ede1}
.africa-open{display:inline-flex;align-items:center;gap:8px;white-space:nowrap;background:#eab851;color:#15382b;text-decoration:none;font-size:13px;font-weight:850;border-radius:10px;padding:11px 15px}
.africa-open:hover{background:#f5d074;transform:translateY(-1px)}
@media(max-width:1100px){.africa-banner{grid-template-columns:auto 1fr}.africa-open{grid-column:1/-1;justify-self:start}}
@media(max-width:760px){.africa-banner{grid-template-columns:1fr;padding:17px}.africa-badge{width:112px;height:112px}.africa-banner h2{font-size:22px}.africa-open{grid-column:auto}}
.sea-banner{background:linear-gradient(108deg,#041c2c,#0a2e4a 48%,#0d4f63);border-color:#d8b98a;box-shadow:0 18px 44px #0a2e4a24}
.sea-banner .eyebrow{color:#e8c27a}
.sea-banner h2 span{border-color:#e8c27a80;color:#f6e2b8}
.sea-banner p{color:#c6dae6}
.sea-banner .africa-chips span{color:#d8e7ef}
.sea-open{background:#e8c27a;color:#0a2e4a}
.sea-open:hover{background:#f2d79c}
.how{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.how .card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px}
.how .num{font-size:11px;font-weight:850;letter-spacing:.14em;color:var(--clay)}
.how h3{font-size:18px;margin:9px 0 7px}
.how p{font-size:13px;line-height:1.75;color:#526b70;margin:0}
.how strong{color:var(--ink)}
.use{display:grid;grid-template-columns:1.05fr .95fr;gap:12px}
.usebox{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px 22px}
.usebox h3{font-size:17px;margin:0 0 8px}
.usebox p,.usebox li{font-size:13px;line-height:1.75;color:#526b70}
.usebox ol{margin:8px 0 0;padding-left:19px}
.usebox li{margin:4px 0}
.code{background:var(--navy);color:#dcebed;border-radius:10px;padding:12px 14px;font:12px/1.7 ui-monospace,SFMono-Regular,Consolas,monospace;overflow:auto;margin-top:10px}
.code span{color:var(--yellow)}
.docs{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.docs a{font-size:12px;color:var(--teal);background:#f4efe0;border:1px solid var(--line);border-radius:8px;padding:6px 9px;text-decoration:none}
.foot{border-top:1px solid var(--line);padding:20px 0 28px;color:#7b8e88;font-size:11.5px}
.foot .shell{display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap}
@media(max-width:1100px){.entries{grid-template-columns:repeat(3,1fr)}.countries{grid-template-columns:repeat(3,1fr)}.hero-stats{grid-template-columns:repeat(2,1fr)}}
@media(max-width:760px){.shell{padding:0 18px}.brand span{display:none}.brand img{width:145px;height:38px}.nav a:not(.download){display:none}.hero .shell{padding-top:38px;padding-bottom:34px}.hero h1{font-size:38px}.hero .lead{font-size:14px}.entries,.countries,.how,.use,.ledger{grid-template-columns:1fr 1fr}.section-head{align-items:start;flex-direction:column;gap:4px}.section-head h2{font-size:22px}.top .shell{min-height:60px}}
@media(max-width:480px){.entries,.countries,.how,.use,.ledger{grid-template-columns:1fr}.hero-stats{grid-template-columns:1fr 1fr}.entry{min-height:0}.entry h3{margin-top:16px}}
</style>
</head>
<body>
<header class="top"><div class="shell">
<a class="brand" href="index.html"><img src="__LOGO__" alt="CIMC Pteris"><span>中东 12 国<br>BHS / 旅客安检</span></a>
<nav class="nav"><a href="#start">功能入口</a><a href="#ledger">台账</a><a href="#countries">12 国</a><a href="#how">运行方式</a><a class="download africa-cta" href="africa/index.html">非洲平台 ↗</a><a class="download" href="README.md">说明文档</a></nav>
</div></header>

<section class="hero"><div class="shell">
<div class="kicker">下载即用 · 本地总览</div>
<h1>德利 BHS 资源雷达</h1>
<p class="lead">中东 12 国机场<b>行李处理系统（BHS）</b>与<b>旅客安检</b>的项目台账。下载仓库后，直接双击根目录的 <b>index.html</b> 就能浏览全部页面，不需要安装 Python，也不需要启动服务器。2026-12-25 新增独立的 <b>非洲 12 国平台</b>（雨林绿 × 赤金）与 <b>东南亚 11 国平台</b>（深海蓝 × 孔雀绿 × 暖沙）。</p>
<div class="cta"><a class="btn primary" href="#start">选择入口 →</a><a class="btn africa" href="africa/index.html">进入非洲平台 →</a><a class="btn sea" href="sea/index.html">进入东南亚平台 →</a><a class="btn ghost" href="#use">下载后怎么用</a></div>
<div class="hero-stats">
<div class="hero-stat"><b>__ACTIVE_SOURCES__</b><small>启用监测来源 / 共 __TOTAL_SOURCES__</small></div>
<div class="hero-stat"><b>__CURATED__</b><small>证据条目</small></div>
<div class="hero-stat"><b>__COUNTRY_COUNT__</b><small>国家与地区</small></div>
<div class="hero-stat"><b>__TENDER_ACTIVE__</b><small>启用招标入口</small></div>
</div>
</div></section>

<main><div class="shell">

<section class="section" id="start">
<div class="section-head"><div><div class="eyebrow">START HERE</div><h2>从五个入口开始</h2><p>每一页都可以直接打开；所有页面共用同一套台账。</p></div></div>
<div class="entries">
<a class="entry primary" href="airport_radar/index.html"><span class="n">01</span><h3>总览首页</h3><p>今日更新、四类工作入口、值得打开的原始来源。</p><span class="go">打开首页 →</span></a>
<a class="entry" href="airport_radar/leads.html"><span class="n">02</span><h3>项目线索</h3><p>按 BHS / 旅检、项目阶段、业主与总包筛选。</p><span class="go">看线索 →</span></a>
<a class="entry" href="airport_radar/tenders.html"><span class="n">03</span><h3>招标</h3><p>有编号的具体公告、招标入口目录、访问状态。</p><span class="go">看招标 →</span></a>
<a class="entry" href="airport_radar/history.html"><span class="n">04</span><h3>过往项目</h3><p>12 国装机矩阵、供应商、部件与合同信息。</p><span class="go">看装机 →</span></a>
<a class="entry" href="airport_radar/economy.html"><span class="n">05</span><h3>国别窗口</h3><p>经济、局势、机场统计与该国相关线索。</p><span class="go">看国家 →</span></a>
</div>
</section>

<section class="section" id="africa">
__AFRICA_BANNER__
</section>

<section class="section" id="sea">
__SEA_BANNER__
</section>

<section class="section" id="ledger">
<div class="section-head"><div><div class="eyebrow">LEDGER</div><h2>台账里有什么</h2><p>数字随数据库更新；不是另做的一份汇总表。</p></div></div>
<div class="ledger">
<div class="cell"><b>__ACTIVE_SOURCES__</b><span>启用来源（共 __TOTAL_SOURCES__ 条 URL）</span></div>
<div class="cell"><b>__CURATED__</b><span>线索、公告、项目、视频与要闻</span></div>
<div class="cell"><b>__TENDER_ACTIVE__</b><span>启用招标入口</span></div>
<div class="cell"><b>__COUNTRY_COUNT__</b><span>国别档案与国别页</span></div>
</div>
<div class="inventory">__INVENTORY__</div>
</section>

<section class="section" id="countries">
<div class="section-head"><div><div class="eyebrow">COUNTRY VIEWS</div><h2>12 国入口</h2><p>每国一页：机场统计、经济与局势、相关线索与公告、来源与核实状态。</p></div></div>
<div class="countries">__COUNTRY_CARDS__</div>
</section>

<section class="section" id="how">
<div class="section-head"><div><div class="eyebrow">HOW IT WORKS</div><h2>平台怎么运转</h2><p>台账、判断与呈现连成一条工作流，不是按关键词导表。</p></div></div>
<div class="how">
<div class="card"><div class="num">01 / 维护</div><h3>一套持续更新的台账</h3><p>来源、线索、招标、项目、国家档案和链接状态都在同一个 SQLite 里；同一项目后续有授标、开工、投运，可以在原条目上续接，不重复造条。</p></div>
<div class="card"><div class="num">02 / 判断</div><h3>AI 筛选 + 外部通道</h3><p>执行助手读原文，判断是否属于 BHS / 旅检、处于什么阶段、公告是否仍有效；遇到 Cloudflare、机房 IP 或本国 IP 限制，再用 ZenRows 取回原文。关键词命中不直接入库。</p></div>
<div class="card"><div class="num">03 / 呈现</div><h3>能直接看的页面</h3><p>五页加 12 个国别页，按国家、阶段、业主/总包和入口类型筛选；过往项目用装机矩阵看供应商和部件，不上来堆一张大表。</p></div>
</div>
</section>

<section class="section" id="use">
<div class="section-head"><div><div class="eyebrow">GET STARTED</div><h2>下载后怎么用</h2><p>只看内容不需要安装；要更新数据或使用后台，再起本地服务。</p></div></div>
<div class="use">
<div class="usebox"><h3>直接浏览</h3><ol><li>下载或克隆仓库，解压到本地。</li><li>双击根目录的 <b>index.html</b>。</li><li>从五个入口或 12 国卡片进入；页面之间可直接跳转。</li></ol><p>总览、五页、国别页和筛选都能离线打开；外部来源、视频和原始公告需要联网。</p></div>
<div class="usebox"><h3>更新数据与后台</h3><p>需要 Python 3.10+。在仓库根目录执行：</p><div class="code">cd airport_radar<br><span>python app.py serve --port 8765</span></div><p>浏览 <b>http://127.0.0.1:8765/</b>；后台在 <b>/admin.html</b>。只重建静态页可执行 <b>python app.py rebuild</b>。</p><div class="docs"><a href="README.md">平台说明</a><a href="CHANGELOG.md">更新日志</a><a href="airport_radar/README.md">数据与字段</a><a href="airport_radar/DAILY_RUNBOOK.md">每日运行手册</a></div></div>
</div>
</section>

</div></main>

<footer class="foot"><div class="shell"><span>数据截至 __SERVER_DATE__ · 页面生成于 __BUILT_AT__</span><span>公开来源与证据链 · 未核实项标注「待核实」</span></div></footer>
</body></html>
'''
