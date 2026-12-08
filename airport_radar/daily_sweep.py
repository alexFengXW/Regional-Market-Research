"""Daily coverage sweep for the 12-country BHS / passenger-screening radar.

Mechanical stage only: fetch every active resource, record readability, keep a
content fingerprint per source, and surface the pages whose content moved or whose
BHS / screening keywords appeared. It never invents a "changed" event -- material
findings are reviewed and imported separately (python app.py import / curate).

Usage:
    python daily_sweep.py                 # sweep + write daily/candidates JSON
    python daily_sweep.py --limit 20      # quick partial run (explicitly partial)
    python daily_sweep.py --date 2026-12-08

Outputs (project root):
    daily-YYYY-MM-DD.json       checks for every active resource
    candidates-YYYY-MM-DD.json  review queue with keyword evidence
"""
import argparse
import hashlib
import json
import re
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import bhs_taxonomy as tx

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'radar.sqlite3'
TZ = ZoneInfo('Asia/Shanghai')
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
MAX_BYTES = 800_000
BLOCK_MARKERS = (
    'captcha', 'recaptcha', 'hcaptcha', 'cf-challenge', 'just a moment',
    'access denied', 'enable javascript', 'verify you are human',
    'unusual traffic', 'request blocked', 'incapsula', 'perimeterx', 'datadome',
    '请开启javascript', '访问受限',
)
SCREEN_TERMS = (
    'passenger screening', 'security screening', 'security scanner', 'x-ray',
    'ct scanner', 'ctix', 'explosive detection', 'etd', 'wtmd', 'body scanner',
    'security lane', 'security checkpoint', 'carry-on', 'EDS', '旅检', '安检通道',
    '随身行李', 'فحص المسافرين', 'أمن المسافرين',
)

TERMS = {}
for comp, words in tx.SEARCH_TERMS.items():
    for w in words:
        TERMS.setdefault(w.lower(), comp)
for w in tx.GENERAL_BHS:
    TERMS.setdefault(w.lower(), '通用')
for w in SCREEN_TERMS:
    TERMS.setdefault(w.lower(), '旅检')

SHORT_OK = {'bhs', 'eds', 'etd', 'sbd', 'ics', 'ebs', 'brs', 'plc'}
print_lock = threading.Lock()
_ASCII_WORD = re.compile(r'[a-z0-9][a-z0-9 &/\-]{0,24}')


def term_pattern(term):
    """Acronyms must match as whole words: ics must not fire inside statistics."""
    if _ASCII_WORD.fullmatch(term):
        return re.compile(r'(?<![a-z0-9])' + re.escape(term) + r'(?![a-z0-9])')
    return re.compile(re.escape(term))


PATTERNS = {term: term_pattern(term) for term in TERMS}


def today_str():
    return datetime.now(TZ).date().isoformat()


def clean_text(html):
    html = re.sub(r'(?is)<(script|style|noscript|svg|head)[^>]*>.*?</\1>', ' ', html)
    text = re.sub(r'(?s)<[^>]+>', ' ', html)
    text = (text.replace('&nbsp;', ' ').replace('&amp;', '&')
                .replace('&quot;', '"').replace('&#39;', "'"))
    return re.sub(r'\s+', ' ', text).strip()


def fingerprint(text):
    """Fingerprint the readable body, ignoring whitespace and pure digit noise."""
    body = re.sub(r'\d+', '#', text.lower())
    return hashlib.sha256(body.encode('utf-8', 'ignore')).hexdigest()[:32]


def fetch(url):
    req = urllib.request.Request(url, headers={
        'User-Agent': UA,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en,ar;q=0.8,zh-CN;q=0.6',
    })
    with urllib.request.urlopen(req, timeout=25) as resp:
        ctype = (resp.headers.get('Content-Type') or '').lower()
        raw = resp.read(MAX_BYTES)
        return resp.status, resp.geturl(), ctype, raw


def scan_one(row):
    rid, url, title = row['id'], row['url'], row['title']
    out = {'resource_id': rid, 'country': row['country'], 'section': row['section'],
           'title': title, 'url': url, 'http': None, 'status': 'error',
           'chars': 0, 'page_title': '', 'fingerprint': '', 'hits': {},
           'snippets': [], 'note': ''}
    html = b''
    try:
        status, final, ctype, raw = fetch(url)
        out['http'] = status
        out['final_url'] = final
        if 'html' not in ctype and 'xml' not in ctype and 'text' not in ctype:
            out['status'] = 'blocked'
            out['note'] = f'非HTML内容({ctype.split(";")[0] or "unknown"})'
            return out
        html = raw
        charset = 'utf-8'
        m = re.search(rb'charset=["\']?([\w-]+)', raw[:4000], re.I)
        if m:
            charset = m.group(1).decode('ascii', 'ignore')
        try:
            body = raw.decode(charset, 'ignore')
        except LookupError:
            body = raw.decode('utf-8', 'ignore')
        text = clean_text(body)
        out['chars'] = len(text)
        mt = re.search(r'(?is)<title[^>]*>(.*?)</title>', body)
        if mt:
            out['page_title'] = re.sub(r'\s+', ' ', mt.group(1)).strip()[:160]
        lowered = text.lower()
        lowered_html = body.lower()
        if any(marker in lowered_html for marker in BLOCK_MARKERS):
            out['status'] = 'blocked'
            out['note'] = '页面含验证码/反爬/登录提示'
        elif len(text) < 400:
            out['status'] = 'blocked'
            out['note'] = f'可读正文过短({len(text)}字)，疑为动态渲染或空壳页'
        else:
            out['status'] = 'readable'
            out['fingerprint'] = fingerprint(text)
        counts = {}
        for term, comp in TERMS.items():
            if len(term) < 3 and term not in SHORT_OK:
                continue
            n = len(PATTERNS[term].findall(lowered))
            if n:
                counts[term] = {'n': n, 'component': comp}
        out['hits'] = counts
        for term, _ in sorted(counts.items(), key=lambda kv: -kv[1]['n'])[:4]:
            pos = PATTERNS[term].search(lowered).start() if PATTERNS[term].search(lowered) else -1
            if pos >= 0:
                out['snippets'].append({'term': term,
                                        'text': text[max(0, pos - 110): pos + 170]})
    except urllib.error.HTTPError as exc:
        out['http'] = exc.code
        out['status'] = 'blocked'
        out['note'] = f'HTTP {exc.code}'
    except Exception as exc:  # noqa: BLE001 - any network failure is a blocked check
        out['status'] = 'blocked'
        out['note'] = f'{type(exc).__name__}: {str(exc)[:90]}'
    with print_lock:
        print(f"{rid:>4} {out['status']:<8} {str(out['http']):<4} {out['chars']:>7} "
              f"bhs={sum(v['n'] for v in out['hits'].values()):<3} {title[:26]}", flush=True)
    return out


def ensure_schema(con):
    con.execute('''CREATE TABLE IF NOT EXISTS page_snapshots(
        resource_id INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL, chars INTEGER NOT NULL,
        status TEXT NOT NULL, http INTEGER, page_title TEXT, observed_at TEXT NOT NULL)''')
    con.commit()


def previous(con):
    return {r['resource_id']: dict(r) for r in con.execute('SELECT * FROM page_snapshots')}


def save_snapshot(con, item, stamp):
    if item['status'] != 'readable' or not item['fingerprint']:
        return
    con.execute('''INSERT INTO page_snapshots(resource_id,fingerprint,chars,status,http,page_title,observed_at)
                   VALUES (?,?,?,?,?,?,?) ON CONFLICT(resource_id) DO UPDATE SET
                   fingerprint=excluded.fingerprint,chars=excluded.chars,status=excluded.status,
                   http=excluded.http,page_title=excluded.page_title,observed_at=excluded.observed_at''',
                (item['resource_id'], item['fingerprint'], item['chars'], item['status'],
                 item['http'], item['page_title'], stamp))
    con.commit()


def build_outputs(results, prev, stamp, date_str, total_active, summaries=None):
    checks, candidates = [], []
    summaries = summaries or {}
    for item in results:
        rid = item['resource_id']
        hits = sum(v['n'] for v in item['hits'].values())
        if item['status'] == 'blocked' or item['status'] == 'error':
            checks.append({'resource_id': rid, 'outcome': 'blocked',
                           'summary': f"本次访问受阻：{item['note'] or '无法读取'}。保留上次成功核查时间，不据此推断无更新。"})
            continue
        old = prev.get(rid)
        moved = bool(old and old['fingerprint'] != item['fingerprint'])
        hits_prev = None
        if old:
            hits_prev = old.get('chars')
        reason = []
        if old is None:
            reason.append('首次建立内容指纹')
        elif moved:
            reason.append('正文指纹变化')
        if hits:
            reason.append(f'BHS/旅检关键词命中 {hits} 处')
        if moved or hits:
            candidates.append({**item, 'fingerprint_moved': moved,
                               'first_seen': old is None, 'reasons': reason})
        # Never overwrite a curated summary with boilerplate: keep the editorial
        # text and only fall back to a mechanical note for empty/placeholder rows.
        existing = (summaries.get(rid) or '').strip()
        if existing and not existing.startswith('可读取，正文'):
            summary = existing
        else:
            summary = (f"可读取，正文 {item['chars']} 字；本次未确认新的 BHS/旅检公告。"
                       f"关键词命中 {hits} 处，仅作候选，未计为实质进展。")
        checks.append({'resource_id': rid, 'outcome': 'unchanged', 'summary': summary})
    daily = {'note': f'{date_str} 每日覆盖扫描：启用来源 {total_active} 条，全部尝试访问',
             'checks': checks, 'new_resources': []}
    cand = {'date': date_str, 'generated_at': stamp,
            'scanned': total_active,
            'readable': sum(1 for r in results if r['status'] == 'readable'),
            'blocked': sum(1 for r in results if r['status'] != 'readable'),
            'candidates': sorted(candidates, key=lambda c: -sum(v['n'] for v in c['hits'].values()))}
    return daily, cand


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--date', default='')
    ap.add_argument('--workers', type=int, default=8)
    args = ap.parse_args()
    date_str = args.date or today_str()
    stamp = datetime.now(TZ).isoformat(timespec='seconds')

    import storage
    storage.init()
    con = sqlite3.connect(DB, timeout=30)
    con.row_factory = sqlite3.Row
    ensure_schema(con)
    rows = [dict(r) for r in con.execute(
        'SELECT id,country,section,bhs_scope,priority,title,url,summary FROM resources '
        'WHERE is_active=1 ORDER BY id')]
    total_active = len(rows)
    if args.limit:
        rows = rows[:args.limit]
        print(f'!! PARTIAL RUN: {len(rows)} of {total_active} active sources', flush=True)
    print(f'active sources: {total_active}; this run: {len(rows)}', flush=True)
    prev = previous(con)
    started = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(scan_one, rows))
    for item in results:
        save_snapshot(con, item, stamp)

    daily, cand = build_outputs(results, prev, stamp, date_str, total_active,
                                {r['id']: r['summary'] for r in rows})
    (ROOT / f'daily-{date_str}.json').write_text(
        json.dumps(daily, ensure_ascii=False, indent=1), encoding='utf-8')
    (ROOT / f'candidates-{date_str}.json').write_text(
        json.dumps(cand, ensure_ascii=False, indent=1), encoding='utf-8')

    readable = cand['readable']
    blocked = cand['blocked']
    print(f"\nreadable {readable} / blocked {blocked} / elapsed {time.time() - started:.0f}s")
    print(f"candidates for review: {len(cand['candidates'])}")
    print(f"written: daily-{date_str}.json, candidates-{date_str}.json")
    if args.limit:
        print('PARTIAL RUN -- do not import as full-day coverage')
        return 1
    if readable + blocked != total_active:
        print('!! coverage mismatch, review before import')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
