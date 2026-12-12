# -*- coding: utf-8 -*-
"""核对国家页「待核实」字段：先用维基百科信息框补齐，补不到的标「未披露」。

只做可复核的替换：
  - IATA/ICAO：必须是 3/4 位大写字母
  - opened：1900–2026 的四位年份
  - owner/operator：去模板与脚注后的纯文本，长度 < 90
  - pax：信息框 stat*-passengers + stat*-year，或正文「X passengers in YYYY」
拿不准的一律不写，交给 --apply 标「未披露（核查日期）」。

用法：
  python verify_profiles.py --report ../.scratch/verify-report.json
  python verify_profiles.py --apply ../.scratch/verify-report.json
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
UA = {'User-Agent': 'BHSRadar/1.0 (country profile verification)'}
API = 'https://en.wikipedia.org/w/api.php'
TODAY = date.today().isoformat()
UNKNOWN = f'未披露（{TODAY} 核查）'
FIELDS = ('iata', 'icao', 'opened', 'owner', 'operator', 'pax')


def wiki_text(titles):
    """批量取维基正文，返回 {title: wikitext}。"""
    out = {}
    for i in range(0, len(titles), 40):
        chunk = titles[i:i + 40]
        r = requests.get(API, params={
            'action': 'query', 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main',
            'titles': '|'.join(chunk), 'format': 'json', 'formatversion': 2,
            'redirects': 1}, headers=UA, timeout=40)
        r.raise_for_status()
        data = r.json().get('query', {})
        alias = {}
        for m in data.get('normalized', []) + data.get('redirects', []):
            alias[m['from']] = m['to']
        for page in data.get('pages', []):
            revs = page.get('revisions') or []
            if not revs:
                continue
            rev = revs[0].get('slots',).get('main', {})
            if rev.get('content'):
                out[page['title']] = rev['content']
        for src, dst in alias.items():
            if dst in out:
                out.setdefault(src, out[dst])
    return out


def infobox(text):
    m = re.search(r'\{\{Infobox airport(.*?)\n\}\}', text, re.S | re.I)
    if not m:
        return {}
    body, out = m.group(1), {}
    for line in body.split('\n'):
        mm = re.match(r'\s*\|\s*([a-z0-9_-]+)\s*=\s*(.*)', line, re.I)
        if mm:
            key, val = mm.group(1).lower(), mm.group(2).strip()
            if val and key not in out:
                out[key] = val
    return out


def clean(val):
    val = re.sub(r'<ref[^>]*>.*?</ref>', '', val, flags=re.S | re.I)
    val = re.sub(r'<ref[^>]*/>', '', val)
    val = re.sub(r'\{\{(?:nowrap|lang|start date|start date and age)\|?', '', val, flags=re.I)
    val = re.sub(r'\{\{[^{}]*\}\}', '', val)
    val = re.sub(r'\[\[[^\]|]*\|([^\]]*)\]\]', r'\1', val)
    val = re.sub(r'\[\[([^\]]*)\]\]', r'\1', val)
    val = re.sub(r"'''?", '', val)
    val = re.sub(r'\s+', ' ', val).strip(' ,;|')
    return val


def year_of(val):
    y = re.search(r'(19\d{2}|20\d{2})', clean(val))
    return y.group(1) if y and 1900 <= int(y.group(1)) <= 2026 else ''


def parse(text):
    box = infobox(text)
    got = {}
    for key, target in (('iata', 'iata'), ('icao', 'icao')):
        v = clean(box.get(key, ''))
        if re.fullmatch(r'[A-Z]{3,4}', v):
            got[target] = v
    for key in ('opened', 'opening'):
        if box.get(key):
            y = year_of(box[key])
            if y:
                got['opened'] = y
                break
    for key in ('operator', 'owner'):
        v = clean(box.get(key, ''))
        if 2 < len(v) < 90 and not v.lower().startswith('unknown'):
            got[key] = v
    # 客流：信息框 statN-passengers + statN-year
    for i in range(1, 5):
        pax = clean(box.get(f'stat{i}-passengers', '')).replace(',', '')
        num = re.search(r'(\d{4,9})', pax)
        yr = year_of(box.get(f'stat{i}-year', ''))
        if num and yr:
            got['pax'] = f'约 {int(num.group(1)) / 10000:.0f} 万人次（{yr}）'
            break
    # 客流：兼容 statN-passengers/statN-year 与 statN_data/stat_year 两种信息框写法
    sy = year_of(box.get('stat_year', '')) or year_of(box.get('stat1-year', ''))
    for i in range(1, 5):
        for key in (f'stat{i}-passengers', f'stat{i}_data'):
            if key not in box:
                continue
            raw = clean(box[key]).replace(',', '')
            num = re.search(r'(\d{4,9})', raw)
            if not num:
                continue
            n = int(num.group(1))
            y = year_of(box.get(f'stat{i}-year', '')) or sy
            if 10_000 <= n <= 200_000_000 and y:
                got['pax'] = f'约 {n / 10000:.0f} 万人次（{y}）'
                break
        if 'pax' in got:
            break
    return got


def norm_title(s):
    s = re.sub(r'\s*\([^)]*\)', '', s or '').strip()
    return s


def build_report():
    import storage
    profiles = storage.country_profiles()
    todo, titles = [], []
    for p in profiles:
        for i, a in enumerate(p.get('major_airports') or []):
            miss = [k for k in FIELDS if not a.get(k) or '待核实' in str(a.get(k) or '')]
            t = norm_title(a.get('name_en'))
            if miss and t:
                todo.append((p, i, a, miss, t))
                titles.append(t)
    texts = wiki_text(sorted(set(titles)))
    rows = []
    for p, i, a, miss, title in todo:
        text = texts.get(title, '')
        got = parse(text) if text else {}
        for f in miss:
            after, kind, src = got.get(f, ''), 'wiki', f'https://en.wikipedia.org/wiki/{title.replace(" ", "_")}'
            if not after:
                after, kind, src = UNKNOWN, 'unknown', ''
            rows.append({'iso': p['iso'], 'country': p.get('name_zh'), 'airport_idx': i,
                         'airport': a.get('name_zh'), 'field': f, 'before': a.get(f) or '',
                         'after': after, 'kind': kind, 'source': src})
        for j, t in enumerate(a.get('terminals') or []):
            for f in ('opened', 'pax'):
                if not t.get(f) or '待核实' in str(t.get(f) or ''):
                    rows.append({'iso': p['iso'], 'country': p.get('name_zh'), 'airport_idx': i,
                                 'airport': a.get('name_zh'), 'terminal_idx': j, 'terminal': t.get('name'),
                                 'field': f, 'before': t.get(f) or '', 'after': UNKNOWN,
                                 'kind': 'unknown', 'source': ''})
    return rows


def apply_report(path):
    import storage
    rows = json.loads(Path(path).read_text(encoding='utf-8'))
    by_iso = {}
    for r in rows:
        by_iso.setdefault(r['iso'], []).append(r)
    stats = {'filled': 0, 'unknown': 0}
    for iso, items in by_iso.items():
        p = next(x for x in storage.country_profiles() if x['iso'] == iso)
        aps = p.get('major_airports') or []
        for r in items:
            a = aps[r['airport_idx']]
            if 'terminal_idx' in r:
                t = (a.get('terminals') or [])[r['terminal_idx']]
                if t.get(r['field']) and '待核实' not in str(t.get(r['field'])):
                    continue
                t[r['field']] = r['after']
            else:
                cur = a.get(r['field'])
                if cur and '待核实' not in str(cur):
                    continue
                a[r['field']] = r['after']
                if r['kind'] == 'wiki' and r['source']:
                    srcs = a.setdefault('sources', [])
                    if not any(s.get('url') == r['source'] for s in srcs if isinstance(s, dict)):
                        srcs.append({'title': 'Wikipedia（英文）', 'url': r['source']})
            stats['filled' if r['kind'] == 'wiki' else 'unknown'] += 1
        p['airports_updated_at'] = TODAY
        storage.upsert_country(p)
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--report', help='生成核对报告 JSON')
    ap.add_argument('--apply', help='按报告写回数据库')
    args = ap.parse_args()
    if args.report:
        rows = build_report()
        Path(args.report).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding='utf-8')
        print('rows', len(rows), 'wiki', sum(1 for r in rows if r['kind'] == 'wiki'))
    if args.apply:
        print(apply_report(args.apply))


if __name__ == '__main__':
    main()
