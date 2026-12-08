"""Static per-country pages under the 经济 section.

One page per country: economy, politics, security, administrative divisions,
airports and the leads that touch them. Content comes from ``country_profiles``
which is filled from public sources with the year attached to every number.
"""
from __future__ import annotations

import base64
import html
import re
from pathlib import Path

import storage

ROOT = Path(__file__).resolve().parent
MISSING = '待核实'


def _e(value):
    return html.escape(str(value if value not in (None, '') else MISSING))


def _style():
    raw = (ROOT / 'site.template.html').read_text(encoding='utf-8')
    m = re.search(r'<style>(.*?)</style>', raw, re.S)
    return m.group(1) if m else ''


def _kpi(p):
    rows = [('GDP（美元计价）', p.get('gdp_usd_bn'), ''), ('人均 GDP', p.get('gdp_per_capita_usd'), ''),
            ('实际增速', p.get('gdp_growth'), ''), ('人口', p.get('population'), ''),
            ('国土面积', p.get('area_km2'), ' 平方公里'), ('货币', p.get('currency'), '')]
    out = []
    for label, value, suffix in rows:
        v = MISSING if value in (None, '') else f'{value}{suffix}'
        out.append(f'<div><small>{label}</small><b>{_e(v)}</b></div>')
    return ''.join(out)


def _chips(p):
    chip = [('首都', p.get('capital')), ('货币', p.get('currency')), ('语言', p.get('languages'))]
    return ''.join(f'<span>{_e(k)}：{_e(v)}</span>' for k, v in chip if v)


def _politics(p):
    rows = [('国家元首', p.get('head_of_state')), ('政府首脑', p.get('head_of_government')),
            ('执政格局', p.get('ruling_party')), ('立法机构', p.get('legislature')),
            ('最近/下次选举', p.get('next_election'))]
    return ''.join(f'<dt>{k}</dt><dd>{_e(v)}</dd>' for k, v in rows)


def _security(p):
    extra = ''
    cross = p.get('cross_border') or []
    if cross:
        extra = '<p>' + ''.join(
            f'<span class="cp-tag">{_e(c.get("label"))}：{_e(c.get("note"))}</span>' for c in cross if isinstance(c, dict)
        ) + '</p>'
    return extra


def _admin(p):
    divs = p.get('admin_divisions') or []
    if not divs:
        return '<div class="cp-admin"><div><b>待核实</b><span>行政区划尚未录入</span></div></div>'
    out = []
    for d in divs:
        if isinstance(d, dict):
            out.append(f'<div><b>{_e(d.get("name"))}</b><span>{_e(d.get("note") or d.get("capital") or "")}</span></div>')
        else:
            out.append(f'<div><b>{_e(d)}</b></div>')
    return ''.join(out)


def _airports(p):
    rows = p.get('major_airports') or []
    if not rows:
        return f'<p>{MISSING}：主要机场尚未录入。</p>'
    body = []
    for a in rows:
        if not isinstance(a, dict):
            continue
        body.append('<tr><td><b>{}</b><br><span style="color:#6a848a;font-size:11.5px">{}</span></td>'
                    '<td>{}</td><td>{}</td></tr>'.format(
                        _e(a.get('name')), _e(a.get('iata') or ''), _e(a.get('note') or ''), _e(a.get('bhs') or '')))
    return ('<table class="cp-air"><thead><tr><th>机场</th><th>说明</th><th>BHS / 安检关联</th></tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table>')


def _leads(p, curated):
    rows = [x for x in curated if x.get('country') == p.get('name_zh')
            and x.get('kind') in ('lead_opportunity', 'tender_notice', 'project_contact')]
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
        return '<li>待核实：尚未登记来源。</li>'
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
            '__ECONOMY_NOTE__': _e(p.get('economy_note')),
            '__SECTORS__': ''.join(f'<span class="cp-tag">{_e(s)}</span>' for s in (p.get('key_sectors') or [])),
            '__POLITICS__': _politics(p),
            '__SECURITY_LEVEL__': _e(p.get('security_level')),
            '__SECURITY_NOTE__': _e(p.get('security_note')),
            '__CROSS_BORDER__': _security(p),
            '__ADMIN_NOTE__': _e(p.get('admin_note')),
            '__ADMIN__': _admin(p),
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
