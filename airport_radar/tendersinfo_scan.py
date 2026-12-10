#!/usr/bin/env python3
"""TendersInfo 国别页采集（免费、无验证码）。

原理：TendersInfo 的国别页 `global-<country>-tenders.php` 会把首屏结果以 JSON 塞进
`id="listing-initial-payload"` 的 <script> 里（DataTables 首屏负载），因此不需要跑 JS、
不需要登录，也不需要付费代抓。

用法：
    python airport_radar/tendersinfo_scan.py --out .scratch/ti-2026-12-10.json
    python airport_radar/tendersinfo_scan.py --countries saudi-arabia,uae --out x.json
"""
import argparse
import json
import re
import sys
import time
import urllib.request

from bs4 import BeautifulSoup

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36')

COUNTRIES = {
    'saudi-arabia': 'sa', 'uae': 'ae', 'qatar': 'qa', 'oman': 'om', 'bahrain': 'bh',
    'kuwait': 'kw', 'jordan': 'jo', 'iraq': 'iq', 'lebanon': 'lb', 'yemen': 'ye',
    'syria': 'sy', 'cyprus': 'cy',
}

KEYWORDS = ['baggage', 'luggage', 'bhs', 'conveyor', 'sorter', 'sortation', 'screening',
            'x-ray', 'xray', 'scanner', 'carousel', 'check-in', 'check in', 'hold bag']


def fetch(url, timeout=45):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(2000000).decode('utf-8', 'replace')


def payload_rows(html):
    soup = BeautifulSoup(html, 'html.parser')
    el = soup.find(id='listing-initial-payload')
    if not el:
        return 0, []
    try:
        data = json.loads(el.get_text())
    except Exception:  # noqa: BLE001
        return 0, []
    return data.get('recordsTotal', 0), data.get('data', []) or []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--countries')
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    slugs = [s.strip() for s in (args.countries or ','.join(COUNTRIES)).split(',') if s.strip()]

    allrows, summary = [], []
    for slug in slugs:
        url = f'https://www.tendersinfo.com/global-{slug}-tenders.php'
        try:
            total, rows = payload_rows(fetch(url))
        except Exception as e:  # noqa: BLE001
            print(f'{slug:14s} 失败 {type(e).__name__}')
            continue
        for r in rows:
            r['iso'] = COUNTRIES.get(slug, '--')
            r['slug'] = slug
            low = str(r.get('short_desc') or '').lower()
            r['hit'] = [k for k in KEYWORDS if k in low]
        allrows += rows
        hits = sum(1 for r in rows if r['hit'])
        summary.append((slug, total, len(rows), hits))
        print(f'{slug:14s} 站点显示 {total:5d} 条，首屏可取 {len(rows):3d} 条，命中 {hits}', flush=True)
        time.sleep(1.0)

    json.dump(allrows, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\n合计 {len(allrows)} 条 -> {args.out}')
    for r in allrows:
        if r['hit']:
            print(f"  [{r['iso']}] {r.get('date_c')} → {r.get('doc_last')} | {str(r.get('short_desc'))[:88]}")
            print(f"      {r.get('url')}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
