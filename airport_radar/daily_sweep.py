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

try:  # optional: Chromium rendering + PDF text, used only where HTTP fails
    import browser_fetch
except Exception:  # noqa: BLE001
    browser_fetch = None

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
# 这些标记意味着「人工过一下就还能读」，与登录墙、死链、内容页区分开。
CHALLENGE_MARKERS = (
    'just a moment', 'cf-challenge', 'cf_chl', 'challenge-platform', 'checking your browser',
    'verify you are human', 'verify you are a human', 'unusual traffic', 'captcha',
    'recaptcha', 'hcaptcha', 'ddos protection', '请稍候', '正在进行安全验证', '人机验证',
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
# HTTP codes worth a second attempt in a real browser (a bare urllib request is often
# refused while the same URL opens normally in Chromium).
RETRY_HTTP = {403, 406, 429, 500, 502, 503, 520, 521, 522, 523}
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


def pdf_text_of(raw: bytes) -> str:
    """Extract text from a PDF body; empty string when the library is unavailable."""
    if browser_fetch is not None:
        return browser_fetch.pdf_text(raw)
    return ''


def fetch(url):
    req = urllib.request.Request(url, headers={
        'User-Agent': UA,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en,ar;q=0.8,zh-CN;q=0.6',
    })
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            ctype = (resp.headers.get('Content-Type') or '').lower()
            raw = resp.read(MAX_BYTES)
            return resp.status, resp.geturl(), ctype, raw
    except urllib.error.HTTPError as exc:
        # 403/503 往往是 Cloudflare 挑战页：状态码是失败，正文里却是「请稍候」，
        # 只有把正文读回来才能判断这是「要人过验证」而不是「站点没了」。
        try:
            raw = exc.read(MAX_BYTES)
        except Exception:  # noqa: BLE001
            raw = b''
        ctype = (exc.headers.get('Content-Type') or '').lower() if exc.headers else ''
        return exc.code, url, ctype, raw


def annotate(item, body, text, source=''):
    """Fill readability, page title, fingerprint and keyword evidence from page text."""
    item['chars'] = len(text)
    mt = re.search(r'(?is)<title[^>]*>(.*?)</title>', body or '')
    if mt:
        item['page_title'] = re.sub(r'\s+', ' ', mt.group(1)).strip()[:160]
    lowered = text.lower()
    # Blocked detection mirrors browser_fetch's refined logic: only use visible text,
    # not raw HTML (which carries stray markers in &lt;noscript&gt;). Pages with real
    # body text over 1500 chars are not captcha pages regardless of form labels.
    if len(text) < 400:
        item['status'] = 'blocked'
        item['note'] = f'可读正文过短({len(text)}字)，疑为动态渲染或空壳页'
        if item.get('http') in (403, 429, 503):
            item['challenge'] = True
            item['note'] = f'HTTP {item["http"]} 且正文过短，疑为人机验证拦截'
    elif len(text) < 1500 and any(marker in lowered for marker in BLOCK_MARKERS):
        item['status'] = 'blocked'
        item['challenge'] = any(marker in lowered for marker in CHALLENGE_MARKERS)
        item['note'] = ('页面含人机验证 / Cloudflare 挑战，需人工过验证'
                        if item['challenge'] else '页面含登录墙或访问限制')
    else:
        item['status'] = 'readable'
        item['fingerprint'] = fingerprint(text)
        item['note'] = source
    counts = {}
    for term, comp in TERMS.items():
        if len(term) < 3 and term not in SHORT_OK:
            continue
        n = len(PATTERNS[term].findall(lowered))
        if n:
            counts[term] = {'n': n, 'component': comp}
    item['hits'] = counts
    item['snippets'] = []
    for term, _ in sorted(counts.items(), key=lambda kv: -kv[1]['n'])[:4]:
        found = PATTERNS[term].search(lowered)
        if found:
            pos = found.start()
            item['snippets'].append({'term': term,
                                     'text': text[max(0, pos - 110): pos + 170]})
    return item


def challenges_pending(results):
    """还有站点停在挑战页上（要人点一下），而不是登录墙或死链。"""
    return [it for it in results if it.get('challenge')]

def needs_browser(item):
    """Only sources that failed for a reason a real browser can plausibly fix."""
    if item['status'] != 'blocked':
        return False
    note = item.get('note') or ''
    if '正文过短' in note or '验证码' in note:
        return True
    if item.get('http') in RETRY_HTTP:
        return True
    # A bare urllib request is also refused by TLS/connection resets that a real
    # browser handles; those surface as exception names in the note.
    return any(k in note for k in ('Timeout', 'URLError', 'ConnectionReset',
                                   'SSLError', 'RemoteDisconnected', 'ConnectionError'))


def apply_rendered(item, res):
    """Merge a Chromium-rendered result into an existing blocked record."""
    item['via'] = 'browser'
    if res.get('http'):
        item['http'] = res['http']
    if res.get('final_url'):
        item['final_url'] = res['final_url']
    if res.get('pdf') is not None:
        item['page_title'] = item['url'].rsplit('/', 1)[-1][:120]
        annotate(item, '', res.get('text') or '', source='浏览器读取PDF')
        return item
    html = res.get('html') or ''
    text = clean_text(html) if html else (res.get('text') or '')
    annotate(item, html, text, source='浏览器渲染')
    item['html'] = html
    return item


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
        if 'pdf' in ctype:
            # Many notices are published as a PDF only: read its text rather than
            # recording the URL as an unreadable source.
            out['page_title'] = url.rsplit('/', 1)[-1][:120]
            annotate(out, '', pdf_text_of(raw), source='PDF')
            return out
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
        annotate(out, body, clean_text(body))
        out['html'] = body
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
        placeholder = ('可读取，正文', '本次访问受阻')
        if existing and not existing.startswith(placeholder):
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
    ap.add_argument('--browser', dest='browser', action='store_true', default=None,
                    help='retry HTTP-blocked sources in Chromium (default: auto)')
    ap.add_argument('--no-browser', dest='browser', action='store_false',
                    help='skip the Chromium fallback pass')
    ap.add_argument('--browser-workers', type=int, default=4)
    ap.add_argument('--browser-timeout', type=int, default=30)
    ap.add_argument('--ids', default='', help='comma-separated resource ids to scan')
    ap.add_argument('--depth', type=int, default=1,
                    help='follow tender links one level deep (0 disables)')
    ap.add_argument('--captcha-interactive', action='store_true',
                    help='after the headless pass, pop up a browser to let '
                         'the user solve captchas for sources still blocked')
    ap.add_argument('--headed', action='store_true',
                    help='show the Chromium window (manual CAPTCHA retry)')
    ap.add_argument('--wait', type=int, default=0,
                    help='seconds to leave each page open for manual verification')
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
    if args.ids:
        wanted = {int(x) for x in args.ids.split(',') if x.strip().isdigit()}
        rows = [r for r in rows if r['id'] in wanted]
        print(f'!! ID FILTER: {len(rows)} of {total_active} active sources', flush=True)
    if args.limit:
        rows = rows[:args.limit]
        print(f'!! PARTIAL RUN: {len(rows)} of {total_active} active sources', flush=True)
    print(f'active sources: {total_active}; this run: {len(rows)}', flush=True)
    prev = previous(con)
    started = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(scan_one, rows))

    # Second pass: only the sources plain HTTP cannot read (JS shells, bot walls,
    # 403/429/503). One real Chromium reads what the crawler would have read.
    use_browser = args.browser
    if use_browser is None:
        use_browser = browser_fetch is not None
    todo = [it for it in results if needs_browser(it)]
    if use_browser and todo and browser_fetch is not None:
        ready, detail = browser_fetch.available()
        if ready:
            print(f'\nbrowser fallback: {len(todo)} blocked sources -> Chromium', flush=True)
            done = [0]

            def _progress(res):
                done[0] += 1
                flag = 'ok  ' if res['ok'] else 'fail'
                print(f"  [{done[0]}/{len(todo)}] {flag} {res['http']} "
                      f"{len(res.get('text') or '')} {res['url'][:88]}", flush=True)

            try:
                rendered = browser_fetch.render_urls(
                    [it['url'] for it in todo],
                    concurrency=1 if args.headed else args.browser_workers,
                    timeout=args.browser_timeout,
                    headed=args.headed,
                    wait_ms=args.wait * 1000,
                    on_result=_progress)
            except Exception as exc:  # noqa: BLE001
                print(f'browser fallback failed: {type(exc).__name__}: {exc}', flush=True)
                rendered = {}
            recovered = 0
            for it in todo:
                res = rendered.get(it['url'])
                if res and res.get('ok'):
                    apply_rendered(it, res)
                    recovered += it['status'] == 'readable'
            print(f'browser fallback recovered {recovered}/{len(todo)}', flush=True)
        else:
            print(f'browser fallback unavailable: {detail}', flush=True)
    elif use_browser and todo:
        print('browser fallback skipped: module not importable', flush=True)

    deep = None
    if args.depth >= 1:
        try:
            import depth_probe
            deep = depth_probe.probe(con, results, stamp)
            (ROOT / f'deep-{date_str}.json').write_text(
                json.dumps({'date': date_str, 'generated_at': stamp, **deep},
                           ensure_ascii=False, indent=1), encoding='utf-8')
            print(f"depth-1: probed {deep['probed']} linked pages, "
                  f"{len(deep['findings'])} with BHS/旅检 命中, skipped {deep['skipped']}",
                  flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f'depth pass failed: {type(exc).__name__}: {exc}', flush=True)

    # 人工验证不再在扫描进程里逐个等 90 秒：那种写法在无人值守时会一直挂着
    # （今天早上就卡了 49 分钟），而且用户根本看不到提示。这里只把队列落盘，
    # 由 captcha_open.py 统一弹窗、统一检测，过完再用 --ids 回扫。
    if args.captcha_interactive and challenges_pending(results):
        print(f'\n人工验证队列已写入 challenges-{date_str}.json，'
              f'请用 captcha_open.py 过验证后用 --ids 回扫', flush=True)

    for item in results:
        item.pop('html', None)
        save_snapshot(con, item, stamp)

    daily, cand = build_outputs(results, prev, stamp, date_str, total_active,
                                {r['id']: r['summary'] for r in rows})

    # 回扫（--ids / --limit）不能把当天的全量结果覆盖掉：把新结果并回当天文件。
    daily_path = ROOT / f'daily-{date_str}.json'
    cand_path = ROOT / f'candidates-{date_str}.json'
    if (args.ids or args.limit) and daily_path.exists():
        try:
            old_daily = json.loads(daily_path.read_text(encoding='utf-8'))
            merged = {c['resource_id']: c for c in old_daily.get('checks', [])}
            for c in daily.get('checks', []):
                merged[c['resource_id']] = c
            daily = dict(old_daily)
            daily['checks'] = sorted(merged.values(), key=lambda c: c['resource_id'])
            daily['note'] = (f"{date_str} 每日覆盖扫描：启用来源 {total_active} 条，"
                             f"全部尝试访问（含人工验证后的回扫）")
            if cand_path.exists():
                old_cand = json.loads(cand_path.read_text(encoding='utf-8'))
                keys = {(c.get('resource_id'), c.get('url', '')) for c in old_cand.get('candidates', [])}
                for c in cand.get('candidates', []):
                    if (c.get('resource_id'), c.get('url', '')) not in keys:
                        old_cand.setdefault('candidates', []).append(c)
                old_cand['readable'] = max(old_cand.get('readable', 0), cand.get('readable', 0))
                old_cand['blocked'] = max(old_cand.get('blocked', 0), cand.get('blocked', 0))
                cand = old_cand
            print('回扫结果已并入当天文件', flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f'  (并入当天文件失败: {type(exc).__name__}: {exc})', flush=True)

    daily_path.write_text(json.dumps(daily, ensure_ascii=False, indent=1), encoding='utf-8')
    cand_path.write_text(json.dumps(cand, ensure_ascii=False, indent=1), encoding='utf-8')

    # 排序：招标与线索来源优先——这些站点被拦住，直接影响「有没有新公告」。
    sec_rank = {'tender': 0, 'lead': 1, 'economy': 2, 'hidden': 3}
    def _rank(it):
        rid = it.get('resource_id')
        sec = ''
        try:
            row = con.execute('SELECT section FROM resources WHERE id=?', (rid,)).fetchone()
            sec = (row['section'] if row else '') or ''
        except Exception:  # noqa: BLE001
            sec = ''
        return (sec_rank.get(sec, 9), it.get('country') or '', it.get('title') or '')

    challenges = sorted([it for it in results if it.get('challenge')], key=_rank)
    ch_path = ROOT / f'challenges-{date_str}.json'
    ch_path.write_text(json.dumps({
        'date': date_str, 'generated_at': stamp, 'count': len(challenges),
        'note': '人机验证队列：这些站点本轮被挑战页拦住，不是死链、不是无更新。'
                '跑 captcha_open.py 弹窗人工过验证后再用 --ids 重扫。',
        'items': [{'resource_id': it['resource_id'], 'country': it.get('country'),
                   'title': it.get('title'), 'url': it['url'], 'http': it.get('http'),
                   'note': it.get('note')} for it in challenges],
    }, ensure_ascii=False, indent=1), encoding='utf-8')

    # 回传用户：队列既落盘也入库，平台顶部会出现「待你过验证」提醒，
    # 同时生成一段可直接粘给用户的话，避免任务只留下一个文件名。
    if challenges:
        try:
            import storage as _st
            _st.record_challenges([{
                'resource_id': it['resource_id'], 'url': it['url'], 'title': it.get('title'),
                'country': it.get('country'), 'http': it.get('http'), 'note': it.get('note'),
            } for it in challenges])
        except Exception as exc:  # noqa: BLE001
            print(f'  (挑战队列入库失败: {type(exc).__name__}: {exc})', flush=True)
        ids_all = ','.join(str(it['resource_id']) for it in challenges)
        head = challenges[:12]
        lines = [f'有 {len(challenges)} 个来源被 Cloudflare / 验证码拦住，需要你点一下验证：', '']
        for it in head:
            lines.append(f"- [{it.get('country') or '—'}] {it.get('title') or ''} → {it['url']}"
                         + (f"（HTTP {it.get('http')}）" if it.get('http') else ''))
        if len(challenges) > len(head):
            lines.append(f'…另有 {len(challenges) - len(head)} 条见 challenges-{date_str}.json')
        lines += ['', '过验证（浏览器会弹出来）：',
                  f'python captcha_open.py --file challenges-{date_str}.json --limit 6',
                  '过完之后重扫这些来源：',
                  f'python daily_sweep.py --ids {ids_all} --no-browser']
        (ROOT / f'challenges-notice-{date_str}.txt').write_text('\n'.join(lines), encoding='utf-8')

    readable = cand['readable']
    blocked = cand['blocked']
    print(f"\nreadable {readable} / blocked {blocked} / elapsed {time.time() - started:.0f}s")
    print(f"candidates for review: {len(cand['candidates'])}")
    print(f"written: daily-{date_str}.json, candidates-{date_str}.json")
    if challenges:
        ids = ','.join(str(it['resource_id']) for it in challenges)
        print(f"人工验证待办 {len(challenges)} 条 -> challenges-{date_str}.json")
        print(f"  过验证: python captcha_open.py --file challenges-{date_str}.json")
        print(f"  重扫:   python daily_sweep.py --ids {ids} --no-browser")
    if args.limit or args.ids:
        print('PARTIAL RUN -- do not import as full-day coverage')
        return 1
    if readable + blocked != total_active:
        print('!! coverage mismatch, review before import')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
