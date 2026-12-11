#!/usr/bin/env python3
"""付费通道（住宅代理）招标日扫描：卡塔尔 Monaqasat + 约旦 CARC。

这两个站本机与浏览器都打不开，普通代抓与 js_render 也返回 422，只有
ZenRows 的 premium_proxy 且 proxy_country 落在本国才有内容。单页约 10 额度，
因此按「先扫列表、只对命中项取详情」的方式跑，避免把额度烧在无关标上。

用法：
    python airport_radar/paid_tender_scan.py --out ../.scratch/paid-2026-12-11.json
    python airport_radar/paid_tender_scan.py --sources monaqasat --pages 12 --detail
"""
import argparse
import json
import re
import sys
import time
from datetime import date

from monaqasat_scan import BASE as MONA_BASE, fetch, parse as mona_parse
from bhs_keywords import match as bhs_match
from bs4 import BeautifulSoup

CARC_CURRENT = 'https://carc.gov.jo/en/tenders/13'
SOURCES = ('monaqasat', 'carc')
COST_PER_PAGE = 10   # ZenRows premium_proxy 无渲染，实测 10 额度/次


def clean(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s or '')).strip()


def scan_monaqasat(pages=12, log=print):
    rows, credits, fails = [], 0, []
    for page in range(1, pages + 1):
        try:
            html = fetch(MONA_BASE % page, country='qa')
            credits += COST_PER_PAGE
        except Exception as e:  # noqa: BLE001
            fails.append(dict(page=page, error=f'{type(e).__name__}: {e}'[:120]))
            log(f'  Monaqasat 第 {page:2d} 页失败 {type(e).__name__}')
            continue
        got = mona_parse(html, page)
        if not got:
            log(f'  Monaqasat 第 {page:2d} 页无条目，停止翻页')
            break
        rows += got
        log(f'  Monaqasat 第 {page:2d} 页 {len(got):2d} 条，累计 {len(rows)}')
        time.sleep(0.5)
    return rows, credits, fails


def scan_carc(log=print):
    """CARC 当前招标页：内容是卡片/链接，取列表后逐条判断；空列表即当前无在售标。"""
    try:
        html = fetch(CARC_CURRENT, country='jo')
    except Exception as e:  # noqa: BLE001
        log(f'  CARC 打开失败 {type(e).__name__}')
        return [], COST_PER_PAGE, [dict(page=1, error=f'{type(e).__name__}: {e}'[:120])]
    soup = BeautifulSoup(html, 'html.parser')
    rows = []
    for a in soup.find_all('a', href=re.compile(r'^/en/tenders/\d+')):
        href = a['href']
        if re.search(r'/tenders/(12|13)$', href):
            continue  # 12=归档首页、13=当前页本身，都是导航不是公告
        title = clean(a.get_text())
        if not title or title.lower() in ('current tenders', 'tenders archived', 'english', 'arabic'):
            continue
        rows.append(dict(page=1, ref='', title=title, ministry='', close='', publish='',
                         url='https://carc.gov.jo' + href, hit=bhs_match(title)))
    log(f'  CARC 当前招标 {len(rows)} 条')
    return rows, COST_PER_PAGE, []


def detail(url, country):
    """取详情页，抓截止日 / 采购人 / 编号；失败返回空字典，不猜。"""
    try:
        html = fetch(url, country=country)
    except Exception:  # noqa: BLE001
        return {}
    text = clean(html)
    out = {}
    m = re.search(r'(?:Close date|Closing date|Deadline)[^0-9]{0,20}(\d{1,2}/\d{1,2}/\d{4})', text, re.I)
    if m:
        out['deadline'] = m.group(1)
    m = re.search(r'(?:Tender Bond|Bid bond)[^0-9]{0,20}([\d,\.]+)', text, re.I)
    if m:
        out['bond'] = m.group(1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--sources', default=','.join(SOURCES))
    ap.add_argument('--pages', type=int, default=12, help='Monaqasat 最多翻页数')
    ap.add_argument('--detail', action='store_true', help='对命中项再取详情页（+10 额度/条）')
    args = ap.parse_args()
    sources = [s.strip() for s in args.sources.split(',') if s.strip()]

    started = time.strftime('%Y-%m-%dT%H:%M:%S%z')
    allrows, credits, fails, per_source = [], 0, [], {}
    for src in sources:
        print(f'[{src}]', flush=True)
        if src == 'monaqasat':
            rows, c, f = scan_monaqasat(args.pages)
        elif src == 'carc':
            rows, c, f = scan_carc()
        else:
            print(f'  未知来源 {src}'); continue
        credits += c
        fails += [dict(source=src, **x) for x in f]
        per_source[src] = dict(rows=len(rows), hits=sum(1 for r in rows if r['hit']), credits=c)
        allrows += [dict(source=src, **r) for r in rows]

    hits = [r for r in allrows if r['hit']]
    if args.detail:
        for r in hits:
            cc = 'qa' if r['source'] == 'monaqasat' else 'jo'
            extra = detail(r['url'], cc)
            credits += COST_PER_PAGE
            r.update(extra)
            print(f'  详情 {r["ref"] or r["title"][:24]} -> {extra or "未取到"}', flush=True)

    payload = dict(scanned_at=started, day=date.today().isoformat(), sources=per_source,
                   credits_est=credits, fails=fails, hits=hits, rows=allrows)
    open(args.out, 'w', encoding='utf-8').write(json.dumps(payload, ensure_ascii=False, indent=1))

    print(f'\n合计 {len(allrows)} 条在售标，命中 {len(hits)} 条，估算额度 {credits} -> {args.out}')
    for r in hits:
        print(f"  [{r['source']}] {r.get('ref','')} | 截止 {r.get('close') or r.get('deadline') or '待核实'} | "
              f"{r.get('ministry','')[:28]} | {r['title'][:80]}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
