"""Country pages: visuals first, then text.

The 附件二 complaint was a grid of seven-line KPI cells followed by two columns
of unbroken prose. This rewrite keeps the same evidence but changes the reading
order: one big number per KPI tile, a province map instead of a name list, every
airport of the country in one table (code / opened / owner), and the long
country notes cut into short bullets with the rest folded away.
"""
from __future__ import annotations

import base64
import html
import json
import re
from pathlib import Path

import storage

ROOT = Path(__file__).resolve().parent
MAP_DIR = ROOT / 'assets' / 'maps'
MISSING = '未披露'
FILLS = ['#0d5f70', '#12798c', '#1d93a6', '#3aa8a4', '#63b79f', '#93c496', '#c2d38c']


def _e(value):
    return html.escape(str(value if value not in (None, '') else MISSING))


def _style():
    raw = (ROOT / 'site.template.html').read_text(encoding='utf-8')
    m = re.search(r'<style>(.*?)</style>', raw, re.S)
    return m.group(1) if m else ''


def _headline(value):
    """Split "约 2,796 亿美元（2024，世界银行）；约 2,544 亿美元（2025）" into
    a short headline and a provenance line, so a KPI cell can be read at a glance."""
    if value in (None, ''):
        return MISSING, ''
    text = str(value).strip()
    parts = re.split(r'[；;]\s*', text)
    head = parts[0]
    # keep the number, move the parenthetical basis to the small line
    m = re.match(r'^(.*?)(?:（([^）]*)）)?$', head)
    main = (m.group(1) if m else head).strip() if m else head
    basis = (m.group(2) if m and m.group(2) else '').strip() if m else ''
    if len(parts) > 1:
        basis = (basis + '；' if basis else '') + '、'.join(parts[1:])
    return main or MISSING, basis


def _kpi(p):
    rows = [('GDP（美元计价）', p.get('gdp_usd_bn'), ''),
            ('人均 GDP', p.get('gdp_per_capita_usd'), ''),
            ('实际增速', p.get('gdp_growth'), ''),
            ('人口', p.get('population'), ''),
            ('国土面积', p.get('area_km2'), ' 平方公里'),
            ('货币', p.get('currency'), '')]
    out = []
    for label, value, suffix in rows:
        raw = None if value in (None, '') else f'{value}{suffix}'
        main, basis = _headline(raw)
        tip = html.escape(str(raw or MISSING))[:400]
        out.append(f'<div title="{tip}"><small>{label}</small><b>{_e(main)}</b>'
                   + (f'<em>{_e(basis)}</em>' if basis else '')
                   + '</div>')
    return ''.join(out)


def _chips(p):
    out = []
    cap = p.get('capital')
    if cap:
        out.append(f'<span>首都：{_e(cap)}</span>')
    lvl = p.get('security_level')
    if lvl:
        out.append(f'<span>局势：{_e(lvl)}</span>')
    langs = p.get('languages')
    if langs:
        out.append(f'<span>语言：{_e(langs)}</span>')
    return ''.join(out)


def _politics(p):
    rows = [('国家元首', p.get('head_of_state')), ('政府首脑', p.get('head_of_government')),
            ('执政党', p.get('ruling_party')), ('立法机构', p.get('legislature')),
            ('下次选举', p.get('next_election'))]
    return ''.join(f'<dt>{k}</dt><dd>{_e(v) if v else MISSING}</dd>' for k, v in rows)


def _bullets(text, keep=3):
    """Turn one long paragraph into a few bullets, folding the tail away."""
    if not text:
        return '<p class="cp-brief">未披露（2026-12-11 核查）</p>'
    parts = [x.strip() for x in re.split(r'(?<=[。！？])\s*', str(text)) if x.strip()]
    if len(parts) <= keep:
        return '<ul class="cp-brief">' + ''.join(f'<li>{_e(x)}</li>' for x in parts) + '</ul>'
    head = ''.join(f'<li>{_e(x)}</li>' for x in parts[:keep])
    tail = ''.join(f'<li>{_e(x)}</li>' for x in parts[keep:])
    return (f'<ul class="cp-brief">{head}</ul>'
            f'<details class="cp-more"><summary>其余 {len(parts) - keep} 句</summary>'
            f'<ul class="cp-brief">{tail}</ul></details>')


def _security(p):
    rows = p.get('cross_border') or []
    if isinstance(rows, str):
        return f'<p>{_e(rows)}</p>'
    out = []
    for r in rows:
        if isinstance(r, dict):
            label = r.get('label') or r.get('name')
            note = _e(r.get('note') or '')
            if label and str(label) != MISSING:
                out.append(f'<li><b>{_e(label)}</b> {note}</li>')
            else:
                out.append(f'<li>{note}</li>')
        elif r:
            out.append(f'<li>{_e(r)}</li>')
    return f'<ul class="cp-brief">{"".join(out)}</ul>' if out else ''


def _map(p):
    iso = (p.get('iso') or '').lower()
    svg = MAP_DIR / f'{iso}.svg'
    if not svg.exists():
        return ('<div class="cp-map-empty">待接入：该国防行政区划底图尚未生成</div>')
    text = svg.read_text(encoding='utf-8')
    # 图例直接取 SVG 里的实际填色，保证与地图颜色一一对应（不再依赖外部顺序表）
    pairs, seen = [], set()
    for fill, name in re.findall(r'fill="([^"]+)"[^>]*>\s*<title>([^<]*)</title>', text):
        name = (name or '').strip()
        if not name or name in seen:
            continue
        seen.add(name)
        pairs.append((name, fill))
    legend = ''.join(f'<span class="cp-leg"><i style="background:{f}"></i>{_e(n)}</span>'
                     for n, f in pairs)
    cls = ('cp-leg-wrap compact scroll' if len(pairs) > 40 else
           'cp-leg-wrap compact' if len(pairs) > 20 else 'cp-leg-wrap')
    return (f'<div class="cp-map">{text}'
            f'<div class="cp-map-side"><div class="{cls}">{legend}</div></div></div>')

def _terminals(terms, idx, codes, name):
    """机场行下方的整行展开块（checkbox + :has 选择器，无需 JS）。"""
    if not terms:
        inner = ('<p class="cp-term-none">该机场暂无公开的航站楼明细，未披露（2026-12-11 核查）。</p>')
    else:
        rows = []
        for t in terms:
            if not isinstance(t, dict):
                continue
            pax = t.get('pax') or MISSING
            open_y = t.get('opened') or MISSING
            routes = t.get('routes') or MISSING
            ops = t.get('ops') or ''
            src = t.get('source') or ''
            link = (f'<a href="{html.escape(src)}" target="_blank" rel="noopener noreferrer">来源</a>'
                    if src else '<span class="cp-term-na">来源待补</span>')
            rows.append(
                f'<tr><td><b>{_e(t.get("name"))}</b></td><td class="cp-term-y">{_e(open_y)}</td>'
                f'<td>{_e(routes)}</td><td>{_e(pax)}</td>'
                f'<td>{_e(ops) if ops else "—"}<br><span class="cp-term-src">{link}</span></td></tr>')
        inner = ('<div class="cp-term-wrap"><table class="cp-term-tb"><thead><tr>'
                 '<th>航站楼</th><th>启用</th><th>主要航司与航线</th><th>客流</th><th>运营说明</th>'
                 f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    return (f'<tr class="cp-term-detail"><td colspan="4"><div class="cp-term-box">'
            f'<div class="cp-term-head">{_e(name)} · 航站楼明细'
            f'{" · " + str(len(terms)) + " 座" if terms else ""}</div>{inner}</div></td></tr>')


def _airports(p):
    rows = p.get('major_airports') or []
    if not rows:
        return f'<p>{MISSING}：机场清单尚未录入。</p>'
    civil = [a for a in rows if '军用' not in str(a.get('type') or '') and '停用' not in str(a.get('type') or '')]
    body = []
    idx = 0
    for a in rows:
        if not isinstance(a, dict):
            continue
        codes = ' · '.join(x for x in (a.get('iata'), a.get('icao')) if x and x != MISSING)
        name = _e(a.get('name_zh'))
        en = a.get('name_en')
        owner = a.get('owner') or MISSING
        op = a.get('operator') or ''
        kind = a.get('type') or ''
        badge = ''
        if '军用' in str(kind):
            badge = '<span class="cp-air-tag mil">军用</span>'
        elif '停用' in str(kind) or '历史' in str(kind):
            badge = '<span class="cp-air-tag old">已停用</span>'
        note = a.get('note') or ''
        pax = a.get('pax')
        parts = [x.strip() for x in note.split('；') if x.strip()]
        short = '；'.join(parts[:2])
        if len(short) > 70:
            short = short[:68] + '…'
        extra = '；'.join(x for x in (f'客流 {pax}' if pax and pax != MISSING else '',
                                      short) if x)
        full = html.escape('；'.join(x for x in (f'客流 {pax}' if pax and pax != MISSING else '',
                                                 note) if x))[:900]
        terms = a.get('terminals') or []
        idx += 1
        toggle = (f'<label class="cp-term-btn" for="cp-t{idx}">航站楼 '
                  f'{len(terms)} 座 <i>▾</i></label>'
                  f'<input type="checkbox" class="cp-term-chk" id="cp-t{idx}" aria-label="展开航站楼明细">'
                  if terms else
                  f'<label class="cp-term-btn empty" for="cp-t{idx}">航站楼详情 <i>▾</i></label>'
                  f'<input type="checkbox" class="cp-term-chk" id="cp-t{idx}" aria-label="展开航站楼明细">')
        body.append(
            f'<tr><td><b>{name}</b>{badge}<br>'
            f'<span class="cp-air-code">{_e(codes or "代码未披露")}</span>'
            + (f'<br><span class="cp-air-en">{_e(en)}</span>' if en else '')
            + f'</td><td class="cp-air-y">{_e(a.get("opened"))}</td>'
            f'<td>{_e(owner)}'
            + (f'<br><span class="cp-air-op">运营：{_e(op)}</span>' if op and op != owner else '')
            + f'</td><td class="cp-air-note" title="{full}">{_e(extra) if extra else "—"}{toggle}</td></tr>')
        body.append(_terminals(terms, idx, codes, name))
    head = (f'<p class="cp-air-sum">共 <b>{len(rows)}</b> 座机场，其中 <b>{len(civil)}</b> 座民用 / 商业；'
            f'代码、建成年份与业主逐条列示；「未披露」表示 2026-12-11 核查后仍无公开数据，BHS 栏多因厂商合同未公开，不代表该机场没有行李系统。</p>')
    return (head + '<div class="cp-air-wrap"><table class="cp-air"><thead><tr>'
            '<th>机场 / 代码</th><th>建成年份</th><th>业主</th><th>运营与说明</th>'
            f'</tr></thead><tbody>{"".join(body)}</tbody></table></div>')


def _leads(p, curated):
    rows = [x for x in curated if x.get('country') == p.get('name_zh')
            and x.get('kind') in ('lead_opportunity', 'tender_notice', 'project_contact')
            and x.get('status') != 'outside_scope']
    rows = rows[:8]
    if not rows:
        return ''
    items = []
    for x in rows:
        url = html.escape(x.get('source_url') or '#')
        status = html.escape(str(x.get('effective_status') or x.get('status') or ''))
        details = x.get('details') or dict()
        note = str(details.get('note') or '')[:130]
        items.append(
            '<article><small style="color:#087b8b;font-weight:800;font-size:11px">'
            + _e(status) + ' · ' + _e((x.get('published_at') or '')[:10]) + '</small>'
            + '<h3><a href="' + url + '" target="_blank" rel="noopener noreferrer">' + _e(x.get('title')) + '</a></h3>'
            + '<p>' + _e(note) + '</p></article>')
    return ('<div class="cp-sec"><h2>相关线索与公告</h2>'
            f'<div class="cp-feed">{"".join(items)}</div></div>')


def _sources(p):
    srcs = p.get('sources') or []
    if not srcs:
        return '<li>尚未登记来源，未披露。</li>'
    out = []
    for s in srcs:
        if isinstance(s, dict):
            url = html.escape(s.get('url') or '')
            title = _e(s.get('title') or url)[:120]
            pub = _e(s.get('publisher')) if s.get('publisher') else ''
            out.append('<li><a href="' + url + '" target="_blank" rel="noopener noreferrer">' + title + '</a>'
                       + (' · ' + pub if pub else '') + '</li>')
        else:
            out.append('<li>' + _e(s) + '</li>')
    return ''.join(out)


def build(curated=None, profiles=None):
    template = (ROOT / 'country.template.html').read_text(encoding='utf-8')
    style = _style()
    logo = base64.b64encode((ROOT / 'logo.png').read_bytes()).decode('ascii')
    if profiles is None:
        profiles = storage.country_profiles()
    if curated is None:
        curated = storage.state()['curated']
    written = []
    for p in profiles:
        iso = p.get('iso') or ''
        if not iso:
            continue
        html_out = template
        for token, value in {
            '__STYLE__': style,
            '__LOGO_DATA__': 'data:image/png;base64,' + logo,
            '__NAME_ZH__': _e(p.get('name_zh')),
            '__NAME_EN__': _e(p.get('name_en')),
            '__CAPITAL__': _e(p.get('capital')),
            '__CHIPS__': _chips(p),
            '__KPI__': _kpi(p),
            '__ECONOMY_NOTE__': _bullets(p.get('economy_note')),
            '__SECTORS__': ''.join(f'<span class="cp-tag">{_e(s)}</span>' for s in (p.get('key_sectors') or [])),
            '__POLITICS__': _politics(p),
            '__SECURITY_LEVEL__': _e(p.get('security_level')),
            '__SECURITY_NOTE__': _e(p.get('security_note')),
            '__CROSS_BORDER__': _security(p),
            '__ADMIN_NOTE__': _e(p.get('admin_note')),
            '__ADMIN__': _map(p),
            '__AIRPORTS__': _airports(p),
            '__LEADS__': _leads(p, curated),
            '__CONFIDENCE__': _e(p.get('confidence')),
            '__SOURCES__': _sources(p),
        }.items():
            html_out = html_out.replace(token, value)
        (ROOT / f'country-{iso}.html').write_text(html_out, encoding='utf-8')
        written.append(f'country-{iso}.html')
    return written


if __name__ == '__main__':
    print(build())
