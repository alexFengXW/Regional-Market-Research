#!/usr/bin/env python3
"""招标入口连通性批探测：把 77 个启用招标入口逐个跑一遍，产出可用 audits JSON。

用途：平台「招标网站目录」显示的「本轮访问结果」来自 tender_access 表；
本脚本负责把这一列刷新成真实探测结果（可读列表 / 部分可读 / 受限）。

用法：
    python airport_radar/probe_tender_entries.py --out .scratch/tender-audit-2026-12-10.json
    python airport_radar/probe_tender_entries.py --out x.json --apply     # 写库
    python airport_radar/probe_tender_entries.py --out x.json --paid      # 受限入口改用 ZenRows 复测

判定口径（与 runbook 一致）：
    list    —— 200 且页面里能读到成规模的公告条目
    partial —— 200 但只是入口/JS 壳/需要登录，读不到条目
    blocked —— 403/401/挑战页/DNS/超时，一律记「受限」，不删源
"""
import argparse
import datetime
import json
import re
import sqlite3
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, __file__.rsplit('/', 1)[0].rsplit('\\', 1)[0])

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36')
DB = 'airport_radar/radar.sqlite3'
KW = re.compile(r'(?i)(tender|bid\b|procurement|rfp|rfq|مناقصة|عطاء)')
CHALLENGE = ('Just a moment', 'cf_chl', 'Verifying you are human', 'Attention Required')


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={
        'User-Agent': UA,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(600000).decode('utf-8', 'replace'), None
    except urllib.error.HTTPError as e:
        try:
            body = e.read(80000).decode('utf-8', 'replace')
        except Exception:  # noqa: BLE001
            body = ''
        return e.code, body, f'HTTP {e.code}'
    except Exception as e:  # noqa: BLE001
        return None, '', type(e).__name__


def classify(code, body, err):
    if err and code is None:
        return 'blocked', f'连接失败（{err}）'
    if code in (401, 403, 406, 429):
        return 'blocked', f'HTTP {code} 拒绝访问'
    if code and code >= 400:
        return 'blocked', f'HTTP {code}'
    if any(m in body for m in CHALLENGE):
        return 'blocked', 'Cloudflare / 人机验证挑战，自动访问读不到正文'
    hits = len(KW.findall(body))
    if len(body) > 20000 and hits >= 20:
        return 'list', f'可读到公告列表（页面 {len(body)//1000}KB，命中 {hits} 处招标词）'
    if len(body) < 8000:
        return 'partial', f'200 但页面仅 {len(body)}B，疑似 JS 壳或跳转页'
    return 'partial', f'200（{len(body)//1000}KB，招标词仅 {hits} 处），入口可开但读不到成规模条目'


def rows():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con.execute("SELECT id,title,url,country FROM resources "
                       "WHERE section='tender' AND is_active=1 ORDER BY id").fetchall()


def probe_one(r, paid=False):
    code, body, err = fetch(r['url'])
    status, note = classify(code, body, err)
    method = '直连探测'
    if paid and status == 'blocked':
        try:
            import paid_fetch as pf
            key = pf.load_key('zenrows')
            if key:
                c2, b2, _, e2 = pf.fetch(pf.build_url('zenrows', key, r['url'], True))
                if not e2 and not pf.is_challenge(b2):
                    status, note = classify(c2, b2, None)
                    method = 'ZenRows 代抓探测'
                    note = '付费通道可读；' + note
                else:
                    note += '；ZenRows 复测仍不可读'
                    method = '直连 + ZenRows 复测'
        except Exception as e:  # noqa: BLE001
            note += f'；付费复测异常 {type(e).__name__}'
    return {'resource_id': r['id'], 'status': status, 'method': method,
            'note': note[:520], 'evidence_url': r['url'],
            'observed_at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
            'title': r['title'], 'country': r['country']}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--paid', action='store_true')
    ap.add_argument('--workers', type=int, default=6)
    args = ap.parse_args()

    targets = rows()
    print(f'待探测 {len(targets)} 个入口', flush=True)
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for i, res in enumerate(ex.map(lambda r: probe_one(r, args.paid), targets), 1):
            results.append(res)
            print(f"[{i:2d}/{len(targets)}] {res['status']:8s} {res['title'][:34]:34s} {res['note'][:44]}", flush=True)

    json.dump({'audits': results}, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    agg = {}
    for r in results:
        agg[r['status']] = agg.get(r['status'], 0) + 1
    print('\n汇总:', agg, '->', args.out)

    if args.apply:
        import storage
        print('写库结果:', storage.import_tender_access({'audits': results}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
