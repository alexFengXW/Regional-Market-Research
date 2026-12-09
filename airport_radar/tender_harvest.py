"""Harvest tender detail pages already seen by the daily sweep.

The sweep records every outbound link it reads (link_seen).  Procurement
portals put each notice on its own detail page, so those rows are the cheapest
honest way to grow the tender track: fetch the page, keep only airport / baggage
relevant notices, read the closing date and decide open vs closed from it.
Nothing is invented: an item without a readable page is reported as such.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path

import daily_sweep
import tender_scope

ROOT = Path(__file__).resolve().parent
UA = daily_sweep.UA

TENDER_HINT = re.compile(r'(tender|bid|rfp|itb|eoi|rfq|procure|quotation|مناقص|عطاء|招标|采购|'
                         r'προσφορ|διαγωνισμ)', re.I)
# 只有公告写明行李处理 / 旅客与行李安检设备才算在范围内；
# “机场 / 航站楼”是场景，不是设备（见 tender_scope 的判定说明）。
AIRPORT_HINT = re.compile(r'(airport|terminal|مطار|صالة|αεροδρ)', re.I)
AGGREGATOR = re.compile(r'(tendersinfo|globaltenders|tendersontime|instantmarkets|tendersarabia|'
                        r'protenders|bidsinfo)', re.I)

DATE_PATTERNS = [
    r'(?:deadline|closing date|closing|submission deadline|due date|tender closing|'
    r'bid closing|last date|آخر موعد|تاريخ الإغلاق|الموعد النهائي|إغلاق|'
    r'καταληκτικ\w* ημερομην\w*|προθεσμ\w*)[^\d]{0,40}(\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}-\d{2}-\d{2}|'
    r'\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+\d{4})',
]
MONTHS = {m: i for i, m in enumerate(
    ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'], 1)}


def parse_date(raw: str):
    raw = raw.strip().rstrip('.')
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', raw)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.match(r'(\d{1,2})\s+([A-Za-z]+)\.?,?\s+(\d{4})', raw)
        if m:
            d, mo, y = int(m.group(1)), MONTHS.get(m.group(2)[:3].lower()), int(m.group(3))
        else:
            m = re.match(r'(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})', raw)
            if not m:
                return None
            a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            y = y + 2000 if y < 100 else y
            d, mo = (a, b) if a > 12 else (b, a)
        if not mo:
            return None
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def find_deadline(text: str):
    for pat in DATE_PATTERNS:
        for m in re.finditer(pat, text, re.I):
            got = parse_date(m.group(1))
            if got:
                return got
    return None


def find_ref(text: str):
    m = re.search(r'(?:tender|bid|rfp|itb|eoi|rfq)\s*(?:no\.?|number|ref(?:erence)?\.?)\s*[:#]?\s*'
                  r'([A-Za-z0-9/\-.]{3,32})', text, re.I)
    return m.group(1) if m else ''


def find_buyer(text: str, host: str):
    m = re.search(r'(?:buyer|purchaser|client|employer|issuer|الجهة الطالبة|الجهة|'
                  r'αναθέτουσα αρχή)\s*[:\-]\s*([^\n]{3,90})', text, re.I)
    if m:
        return re.sub(r'\s+', ' ', m.group(1)).strip()
    return ''


def candidates(con, only_official: bool, per_country: int):
    rows = con.execute("""SELECT l.url, l.status, r.country, r.title AS rtitle, r.section
                          FROM link_seen l JOIN resources r ON r.id=l.resource_id""").fetchall()
    out = {}
    for url, status, country, rtitle, section in rows:
        if not url or url.lower().endswith('.pdf'):
            pass
        if AGGREGATOR.search(url):
            continue
        if not (TENDER_HINT.search(url) or TENDER_HINT.search(rtitle or '')):
            continue
        if only_official and 'tendersinfo' in url:
            continue
        bucket = out.setdefault(country, [])
        if any(u == url for u, _ in bucket):
            continue
        bucket.append((url, status))
    for country, lst in out.items():
        out[country] = lst[:per_country]
    return out


def harvest(country, url, status):
    item = {'country': country, 'url': url, 'link_status': status, 'http': None,
            'readable': False, 'title': '', 'deadline': '', 'ref': '', 'buyer': '',
            'airport_hits': 0, 'note': ''}
    try:
        code, final, ctype, raw = daily_sweep.fetch(url)
    except Exception as exc:  # noqa: BLE001
        item['note'] = f'抓取失败: {type(exc).__name__}'
        return item
    item['http'] = code
    if 'pdf' in (ctype or ''):
        try:
            text = daily_sweep.pdf_text_of(raw)
        except Exception:  # noqa: BLE001
            text = ''
    else:
        text = daily_sweep.clean_text(raw.decode('utf-8', 'ignore')) if raw else ''
    item['chars'] = len(text)
    if code >= 400 or len(text) < 300:
        item['note'] = f'HTTP {code} / 正文 {len(text)} 字，判为不可读'
        return item
    item['readable'] = True
    mt = re.search(r'(?is)<title[^>]*>(.*?)</title>', raw.decode('utf-8', 'ignore'))
    item['title'] = re.sub(r'\s+', ' ', mt.group(1)).strip()[:180] if mt else text[:90]
    dl = find_deadline(text)
    item['deadline'] = dl.isoformat() if dl else ''
    item['ref'] = find_ref(text)
    item['buyer'] = find_buyer(text, url)
    item['airport_hits'] = len(AIRPORT_HINT.findall(text))
    got = tender_scope.classify(item['title'], text[:8000])
    item['scope_grade'] = got['grade']
    item['scope_terms'] = got['strong']
    item['scope_reason'] = got['reason']
    if got['grade'] != 'explicit':
        item['note'] = got['reason']
    return item


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, default=ROOT / 'tender-pool.json')
    ap.add_argument('--per-country', type=int, default=14)
    ap.add_argument('--workers', type=int, default=6)
    args = ap.parse_args()
    con = storage_db()
    try:
        pool = candidates(con, only_official=True, per_country=args.per_country)
    finally:
        con.close()
    jobs = [(c, u, s) for c, lst in pool.items() for u, s in lst]
    print(f'候选 {len(jobs)} 个详情页，覆盖 {len(pool)} 个国家', flush=True)
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for got in ex.map(lambda j: harvest(*j), jobs):
            results.append(got)
            print(f"  {got['country']:6s} HTTP {str(got['http']):4s} "
                  f"{'可读' if got['readable'] else '不可读'} "
                  f"deadline={got['deadline'] or '-':10s} hits={got['airport_hits']:2d} "
                  f"{got['url'][:70]}", flush=True)
    args.out.write_text(json.dumps({'harvested_at': datetime.now().isoformat(timespec='seconds'),
                                    'items': results}, ensure_ascii=False, indent=1), encoding='utf-8')
    ok = [r for r in results if r['readable'] and r.get('scope_grade') == 'explicit']
    print(f'\n可读且公告写明行李/安检设备范围：{len(ok)} / {len(results)} → {args.out}', flush=True)
    for r in ok:
        print(f"  ✓ {r['country']:6s} deadline={r['deadline'] or '-':10s} {r['scope_terms'][:3]} {r['url'][:70]}", flush=True)


def storage_db():
    sys.path.insert(0, str(ROOT))
    import storage
    storage.init()
    return sqlite3.connect(ROOT / 'radar.sqlite3')


if __name__ == '__main__':
    main()
