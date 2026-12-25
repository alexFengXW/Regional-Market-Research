"""Build the repository-root index.html.

The generated site lives under airport_radar/. A person who downloads the
repository should be able to double-click one file at the top level and pick a
region: the Middle East edition, the Africa edition or the Southeast Asia
edition. Each edition is a standalone site with the same five-page structure.

The landing page is deliberately neutral white: it belongs to no single region,
it only lists them.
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


def _e(value):
    return html.escape(str(value if value not in (None, '') else ''))


def _num(value):
    return f'{int(value):,}'


def _when(value):
    text = str(value or '')
    return text[:16].replace('T', ' ') if len(text) >= 16 else text


def _read_snapshot(slug):
    """Counts for a standalone edition, read from its published snapshot."""
    try:
        cur = json.loads((REPO / slug / 'snapshot.json').read_text(encoding='utf-8'))
    except Exception:
        return {'countries': 0, 'resources': 0, 'curated': 0, 'open': 0}
    curated = cur.get('curated') or []
    return {
        'countries': len(cur.get('countries') or []),
        'resources': sum(1 for r in cur.get('resources') or [] if r.get('is_active')),
        'curated': len(curated),
        'open': sum(1 for x in curated
                    if x.get('kind') == 'tender_notice' and x.get('status') == 'open'),
    }


def _region_card(region, stats):
    chips = (
        f'<span>首发 {stats["countries"]} 国</span>'
        f'<span>{_num(stats["resources"])} 个来源与入口</span>'
        f'<span>{_num(stats["curated"])} 条证据</span>'
        f'<span>{stats["open"]} 条开放 BHS/旅检标</span>'
    )
    return (
        f'<article class="region-banner {region["cls"]}">'
        f'<img class="region-badge" src="{region["badge"]}" alt="{_e(region["name"])}区域标识">'
        f'<div class="region-copy">'
        f'<div class="eyebrow">{region["kicker"]}</div>'
        f'<h2>{_e(region["name"])}</h2>'
        f'<p>{region["desc"]}</p>'
        f'<div class="chips">{chips}</div>'
        f'</div>'
        f'<a class="region-open" href="{region["href"]}">进入{region["short"]}平台 '
        f'<span aria-hidden="true">&rarr;</span></a>'
        f'</article>'
    )


def build(state=None):
    state = state or storage.state()
    con = storage.db()
    try:
        total_sources = con.execute('SELECT COUNT(*) FROM resources').fetchone()[0]
        active_sources = con.execute('SELECT COUNT(*) FROM resources WHERE is_active=1').fetchone()[0]
        tender_active = con.execute(
            "SELECT COUNT(*) FROM resources WHERE is_active=1 AND section='tender'"
        ).fetchone()[0]
        open_tenders = con.execute(
            "SELECT COUNT(*) FROM curated_items WHERE kind='tender_notice' AND status='open'"
        ).fetchone()[0]
    finally:
        con.close()

    curated = state.get('curated') or []
    profiles = {p.get('iso'): p for p in (state.get('countries') or [])}
    me_countries = len([iso for iso in COUNTRY_ORDER if iso in profiles]
                       + [iso for iso in profiles if iso not in COUNTRY_ORDER and iso != 'eg'])

    me = {'countries': me_countries, 'resources': active_sources,
          'curated': len(curated), 'open': open_tenders}
    af = _read_snapshot('africa')
    sea = _read_snapshot('sea')

    regions = (
        dict(cls='me', name='中东 12 国平台', short='中东',
             href='airport_radar/index.html',
             badge='airport_radar/assets/region-me.svg',
             kicker='MIDDLE EAST · 12 国',
             desc='沙特、阿联酋、卡塔尔、科威特、阿曼等 12 个市场的机场台账。'
                  '以项目、业主与总包为主线，逐条线索附官方来源与核实状态；'
                  '含国别页、招标入口目录与装机矩阵。'),
        dict(cls='af', name='非洲 12 国平台', short='非洲',
             href='africa/index.html',
             badge='africa/assets/region-africa.svg',
             kicker='AFRICA · 12 国',
             desc='独立的五页结构、12 张国别页与 40 座重点机场。埃塞俄比亚比绍夫图、'
                  '肯尼亚 JKIA、摩洛哥卡萨布兰卡等 BHS 线索，以及 ACSA 九机场 3D CT 换装、'
                  '加纳与塞内加尔旅检升级等信号，均按与中东平台相同的证据链整理。'),
        dict(cls='sea', name='东南亚 11 国平台', short='东南亚',
             href='sea/index.html',
             badge='sea/assets/region-sea.svg',
             kicker='SOUTHEAST ASIA · 11 国',
             desc='独立的五页结构、11 张国别页与 38 座重点机场。越南新山一 T3 与隆城'
                  '（Vanderlande）、马来西亚 KLIA T1 升级（VL T7 联合体）、柬埔寨德崇机场'
                  '（SITA 追踪）、菲律宾伊洛伊洛 BHS 维保授标，以及泰国 AOT 的 HBS 改造与'
                  '毫米波安检门中标。'),
    )
    stats_by_key = {'me': me, 'af': af, 'sea': sea}
    cards = ''.join(_region_card(r, stats_by_key[r['cls']]) for r in regions)

    logo = base64.b64encode((ROOT / 'logo.png').read_bytes()).decode('ascii')
    built_at = _when(state.get('generated_at'))
    server_date = _e(state.get('server_date'))

    markets = me['countries'] + af['countries'] + sea['countries']
    resources = me['resources'] + af['resources'] + sea['resources']
    evidence = me['curated'] + af['curated'] + sea['curated']
    open_all = me['open'] + af['open'] + sea['open']

    page = TEMPLATE
    replacements = {
        '__LOGO__': 'data:image/png;base64,' + logo,
        '__REGION_CARDS__': cards,
        '__REGION_COUNT__': '3',
        '__MARKET_COUNT__': str(markets),
        '__EVIDENCE__': _num(evidence),
        '__RESOURCES__': _num(resources),
        '__OPEN_ALL__': str(open_all),
        '__TENDER_ACTIVE__': _num(tender_active),
        '__TOTAL_SOURCES__': _num(total_sources),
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
<meta name="theme-color" content="#ffffff">
<title>德利 BHS 资源雷达｜区域总览</title>
<style>
:root{--ink:#12262e;--muted:#66797b;--line:#e4e1d6;--line2:#efede4;--bg:#fff;--soft:#f8f7f2;--teal:#087f94;--gold:#c9a24a}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 Inter,-apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",sans-serif;-webkit-font-smoothing:antialiased}
a{color:var(--teal)}
.shell{max-width:1240px;margin:auto;padding:0 32px}
/* no top bar: the logo sits where the title used to be, the title moves right */
.hero{padding:42px 0 30px;border-bottom:1px solid var(--line2)}
.hero-top{display:flex;align-items:center;gap:18px}
.brand-logo{display:block;width:300px;max-width:52vw;height:auto}
.doc-btn{display:inline-flex;align-items:center;gap:8px;background:var(--ink);color:#fff;border:0;cursor:pointer;
 font:inherit;font-size:13.5px;font-weight:750;padding:10px 16px;border-radius:9px}
.doc-btn:hover{background:#1b3944}
.hero-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:36px;align-items:start;margin-top:26px}
.hero-right{display:flex;flex-direction:column;align-items:flex-end;justify-content:center;align-self:stretch;gap:8px;text-align:right}
.kicker{font-size:11px;letter-spacing:.2em;font-weight:850;color:var(--gold);text-align:right}
.hero h1{font-size:clamp(36px,4.5vw,62px);line-height:1.04;letter-spacing:-.02em;margin:0;color:#0d222a}
.hero .lead{font-size:15.5px;line-height:1.85;color:#536a70;margin:0}
.hero .lead b{color:var(--ink);font-weight:750}
.totals{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:26px}
.totals div{background:var(--soft);border:1px solid var(--line);border-radius:12px;padding:14px 17px}
.totals b{display:block;font-size:30px;line-height:1.1;letter-spacing:-.02em}
.totals span{display:block;font-size:11.5px;color:var(--muted);margin-top:3px}
main{padding:34px 0 52px}
.list-head{display:flex;align-items:baseline;justify-content:space-between;gap:14px;flex-wrap:wrap;margin-bottom:16px}
.list-head h2{font-size:22px;margin:0;letter-spacing:-.01em}
.list-head p{margin:0;font-size:12.5px;color:var(--muted)}
.region-list{display:grid;gap:16px}

.region-banner{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:24px;
 border-radius:20px;padding:24px 28px;color:#fff;overflow:hidden;position:relative;
 background:var(--rb-bg);border:1px solid var(--rb-edge);box-shadow:0 16px 40px #0b2b3a1a}
.region-banner:after{content:"";position:absolute;right:-90px;top:-120px;width:340px;height:340px;border-radius:50%;border:1px solid var(--rb-ring);pointer-events:none}
.region-badge{width:150px;height:150px;display:block;border-radius:50%;box-shadow:0 0 0 1px #ffffff33,0 14px 28px #00000047;position:relative;z-index:1}
.region-copy{position:relative;z-index:1}
.region-copy .eyebrow{font-size:10.5px;font-weight:850;letter-spacing:.18em;margin-bottom:6px;color:var(--rb-accent)}
.region-banner h2{font-size:27px;line-height:1.2;margin:0 0 8px;letter-spacing:-.01em;color:#fff}
.region-banner p{margin:0;font-size:13.2px;line-height:1.9;max-width:800px;color:var(--rb-desc)}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:11px}
.chips span{display:inline-flex;border:1px solid #ffffff2b;background:#ffffff12;border-radius:99px;padding:3px 10px;font-size:11px;color:var(--rb-chip)}
.region-open{position:relative;z-index:1;display:inline-flex;align-items:center;gap:8px;white-space:nowrap;
 background:var(--rb-btn);color:var(--rb-btn-ink);text-decoration:none;font-size:13.5px;font-weight:850;
 border-radius:11px;padding:12px 17px;transition:transform .16s,filter .16s}
.region-open:hover{transform:translateY(-1px);filter:brightness(1.06)}
.region-banner.me .region-badge{filter:brightness(1.14) saturate(1.06)}
.region-banner.me{--rb-bg:linear-gradient(108deg,#082d38,#0a3644 46%,#11606f);--rb-edge:#c8b26a4d;--rb-ring:#dce01f3d;--rb-accent:#dce01f;--rb-desc:#dbe9ea;--rb-chip:#e4eff1;--rb-btn:#dce01f;--rb-btn-ink:#15323a}
.region-banner.af{--rb-bg:linear-gradient(108deg,#06261d,#0b3b2e 48%,#125c46);--rb-edge:#d0ac5c59;--rb-ring:#eab8513d;--rb-accent:#eab851;--rb-desc:#d8ebe1;--rb-chip:#e2f1e8;--rb-btn:#eab851;--rb-btn-ink:#15382b}
.region-banner.sea{--rb-bg:linear-gradient(108deg,#0e3e60,#1a5b86 48%,#2f83ad);--rb-edge:#d8b98a59;--rb-ring:#e8c27a3d;--rb-accent:#e8c27a;--rb-desc:#d3e3ec;--rb-chip:#e2edf3;--rb-btn:#e8c27a;--rb-btn-ink:#1a5b86}

/* 说明文档弹窗 */
dialog#doc-dialog{width:min(820px,92vw);max-height:86vh;overflow:auto;padding:0;border:1px solid var(--line);
 border-radius:18px;background:#fff;color:var(--ink);box-shadow:0 30px 80px #0b223333}
dialog#doc-dialog::backdrop{background:#0b1f2a66;backdrop-filter:blur(3px)}
.doc-head{position:sticky;top:0;display:flex;align-items:center;justify-content:space-between;gap:16px;
 padding:20px 26px;border-bottom:1px solid var(--line2);background:#fff}
.doc-head h3{font-size:18px;margin:0}
.doc-close{background:var(--ink);color:#fff;border:0;border-radius:8px;font:inherit;font-size:12.5px;font-weight:700;padding:7px 13px;cursor:pointer}
.doc-body{padding:22px 26px 26px}
.doc-body h4{font-size:14px;margin:18px 0 6px;color:#0d222a}
.doc-body h4:first-child{margin-top:0}
.doc-body p,.doc-body li{font-size:13px;line-height:1.9;color:#526b70;margin:0}
.doc-body ol{padding-left:20px;margin:6px 0 0}
.doc-body code{background:var(--soft);border:1px solid var(--line);border-radius:5px;padding:1px 5px;font-size:12px}
.doc-links{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.doc-links a{font-size:12.5px;text-decoration:none;color:#0d222a;background:var(--soft);border:1px solid var(--line);border-radius:8px;padding:7px 11px}
.doc-links a:hover{border-color:#b9b3a1}
.foot{border-top:1px solid var(--line);padding:22px 0 30px;color:#7b8e88;font-size:11.5px}
.foot .shell{display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap;align-items:center}
.foot a{color:#5c7480;text-decoration:none;border-bottom:1px solid #d8d3c4;padding-bottom:1px}
.foot a:hover{color:var(--ink);border-color:var(--ink)}
@media(max-width:1100px){.region-banner{grid-template-columns:auto 1fr}.region-open{grid-column:1/-1;justify-self:start;margin-left:174px}}
@media(max-width:860px){.totals{grid-template-columns:1fr 1fr}.region-banner{grid-template-columns:1fr;padding:20px;gap:16px}.region-badge{width:118px;height:118px}.region-banner h2{font-size:23px}.region-open{grid-column:auto;margin-left:0;justify-self:start}
.hero-grid{grid-template-columns:1fr;gap:18px}.hero-right{align-items:flex-start;text-align:left}.kicker{text-align:left}}
@media(max-width:760px){.shell{padding:0 18px}.brand-logo{width:210px}.hero{padding:34px 0 22px}.hero h1{font-size:34px}.hero .lead{font-size:14px}.list-head h2{font-size:19px}}
@media(max-width:480px){.totals{grid-template-columns:1fr 1fr}.region-banner p{font-size:12.2px}}
</style>
</head>
<body>
<section class="hero"><div class="shell">
<div class="hero-top">
<img class="brand-logo" src="__LOGO__" alt="CIMC Pteris">
</div>
<div class="hero-grid">
<div class="hero-left">
<p class="lead">同一套证据链，<b>三个区域</b>并行维护：中东 12 国、非洲 12 国、东南亚 11 国。每个区域是独立平台，同样五页结构、同样来源与核实口径，可直接离线打开；选择下方区域进入。</p>
<div class="totals">
<div><b>3</b><span>区域独立平台</span></div>
<div><b>__MARKET_COUNT__</b><span>优先市场</span></div>
<div><b>__EVIDENCE__</b><span>证据条目</span></div>
<div><b>__RESOURCES__</b><span>来源与观察入口</span></div>
</div>
</div>
<div class="hero-right">
<button class="doc-btn" type="button" onclick="document.getElementById('doc-dialog').showModal()">说明文档</button>
<div class="kicker">REGIONAL OVERVIEW</div>
<h1>德利 BHS 资源雷达</h1>
</div>
</div>
</div></section>

<main><div class="shell">
<div class="list-head"><h2>选择区域</h2><p>截至 __SERVER_DATE__：三个平台合计 __OPEN_ALL__ 条开放 BHS/旅检标 · __RESOURCES__ 个来源与入口 · 离线快照，随仓库更新</p></div>
<div class="region-list">
__REGION_CARDS__
</div>
</div></main>

<dialog id="doc-dialog">
<div class="doc-head"><h3>说明文档 · 德利 BHS 资源雷达</h3>
<form method="dialog"><button class="doc-close">关闭</button></form></div>
<div class="doc-body">
<h4>这是什么</h4>
<p>机场行李处理系统（BHS）与旅客安检（旅检）的区域项目智库。仓库并行维护三个独立平台——中东 12 国、非洲 12 国、东南亚 11 国，每个平台都是同样的五页结构（首页、线索、招标、过往项目、经济）加国别页，并把公开来源整理成可回溯的线索、公告、装机证据与要闻。</p>
<h4>怎么打开</h4>
<ol><li>下载或克隆仓库，解压到本地。</li>
<li>双击根目录的 <code>index.html</code>，在本页选择区域进入。</li>
<li>全部页面可离线浏览；外部来源、原始公告与视频需要联网。</li></ol>
<h4>更新与复建</h4>
<p>只重建静态页（需要 Python 3.10+）：</p>
<ol><li>中东：<code>python -c "import sys; sys.path.insert(0,'airport_radar'); import app; app.build_static()"</code></li>
<li>非洲：<code>python africa_radar/build.py</code></li>
<li>东南亚：<code>python sea_radar/build.py</code></li>
<li>本地后台（仅中东）：<code>python airport_radar/app.py serve --port 8765</code></li></ol>
<h4>口径</h4>
<p>线索先记为 candidate，回查公告原文后才转 open；招标只收 BHS 与旅检，聚合站一条公告一条线索；金额按三类分开，不加总；未能核实的字段写「未披露」或「待核实」，不做推测性填充。</p>
<div class="doc-links">
<a href="README.md">平台总说明</a><a href="CHANGELOG.md">更新日志</a>
<a href="airport_radar/README.md">中东：数据与字段</a>
<a href="africa_radar/README.md">非洲平台说明</a>
<a href="sea_radar/README.md">东南亚平台说明</a>
</div>
</div>
</dialog>
<script>
(function(){var d=document.getElementById('doc-dialog');
d.addEventListener('click',function(e){if(e.target===d)d.close();});})();
</script>
<footer class="foot"><div class="shell"><span>数据截至 __SERVER_DATE__ · 页面生成于 __BUILT_AT__ · 公开来源与证据链，未核实项标注「待核实」</span><span><a href="README.md">平台说明</a> · <a href="CHANGELOG.md">更新日志</a></span></div></footer>
</body></html>
'''
