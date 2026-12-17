#!/usr/bin/env python3
"""TendersArabia 采集器（免费、无需代理）。

为什么用它：实测 12 家招标聚合站里，只有 TendersOnTime 和 TendersArabia 真正给出中东的
可读条目；TendersArabia 与 TendersOnTime 的条目标题、截止日、参考号高度重合（同一批上游数据），
但它不像 TendersOnTime 那样对本机 IP 施加 Cloudflare 限流，也不需要付费额度。

用法：
    python airport_radar/tendersarabia_scan.py --out .scratch/arabia-2026-12-10.json
    python airport_radar/tendersarabia_scan.py --countries saudi-arabia,uae --pages 3 --out x.json

输出：JSON 数组，字段 iso/slug/title/deadline/ref/url/hit（命中关键词）。
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from bs4 import BeautifulSoup

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36')

COUNTRIES = {
    'saudi-arabia': 'sa', 'uae': 'ae', 'qatar': 'qa', 'oman': 'om', 'bahrain': 'bh',
    'kuwait': 'kw', 'jordan': 'jo', 'iraq': 'iq', 'lebanon': 'lb', 'yemen': 'ye',
    'syria': 'sy', 'cyprus': 'cy',
}

from bhs_keywords import match as bhs_match

KEYWORDS = None  # 词表统一在 bhs_keywords.py

# 聚合站按公告逐条检索；标题命中 BHS/旅检即入库为 candidate。
SEARCH_TERMS = [
    'baggage', 'baggage handling', 'baggage processing', 'baggage system',
    'baggage conveyor', 'baggage carousel', 'baggage claim', 'baggage reclaim',
    'baggage screening', 'hold baggage', 'checked baggage', 'sortation',
    'sorter', 'early baggage', 'self bag drop', 'bag drop', 'check-in',
    'conveyor', 'carousel', 'screening', 'security screening',
    'passenger screening', 'x-ray', 'xray', 'EDS', 'ETD', 'CT scanner',
    'scanner', 'metal detector', 'security checkpoint', 'explosive detection',
    'body scanner', 'tray return', 'automated tray',
    'الأمتعة', 'فحص الأمتعة', 'مناولة الأمتعة', 'سيور الأمتعة',
]


def fetch(url, timeout=35):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en-US,en;q=0.9'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(900000).decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return ''
    except Exception:  # noqa: BLE001
        return ''


def parse_items(html, slug):
    soup = BeautifulSoup(html, 'html.parser')
    out = []
    for box in soup.select('div.geodir-category-listing'):
        a = box.find('a', href=True)
        if not a or f'/tenders/{slug}/' not in a['href']:
            continue
        title = re.sub(r'\s+', ' ', a.get_text(' ', strip=True))
        if len(title) < 10:
            continue
        txt = re.sub(r'\s+', ' ', box.get_text(' ', strip=True))
        dm = re.search(r'(\d{1,2} [A-Za-z]{3} \d{4})\s*Deadline', txt)
        rf = re.search(r'(\d{6,})\s*TA Ref\. No\.', txt)
        out.append({
            'slug': slug,
            'title': title,
            'url': a['href'],
            'deadline': dm.group(1) if dm else None,
            'ref': rf.group(1) if rf else None,
        })
    return out


def parse_search(html, slug):
    """Search-result card -> one tender lead (title, URL, deadline, TA Ref)."""
    soup = BeautifulSoup(html, 'html.parser')
    out = []
    for card in soup.select('.geodir-category-listing'):
        a = card.select_one('h3.clamp-title a[href]') or card.select_one('a[href*="/tenders/"]')
        if not a:
            continue
        href = a['href']
        if href.startswith('/'):
            href = 'https://www.tendersarabia.com' + href
        title = re.sub(r'\s+', ' ', a.get_text(' ', strip=True)).strip()
        txt = re.sub(r'\s+', ' ', card.get_text(' ', strip=True))
        dm = re.search(r'(\d{1,2} [A-Za-z]{3} \d{4})\s+Deadline', txt)
        ref_node = card.select_one('[data-totid]')
        out.append({
            'slug': slug,
            'title': title,
            'url': href,
            'deadline': dm.group(1) if dm else None,
            'ref': ref_node.get('data-totid') if ref_node else None,
        })
    return out

def search(term, pages):
    rows = []
    for p in range(1, pages + 1):
        url = 'https://www.tendersarabia.com/tenders/search?q=' + urllib.parse.quote(term)
        if p > 1:
            url += f'&page={p}'
        html = fetch(url)
        if not html:
            break
        got = parse_search(html, '')
        if not got:
            break
        rows += got
        if len(got) < 10:
            break
        time.sleep(0.6)
    return rows

def scan(slug, pages):
    rows = []
    for p in range(1, pages + 1):
        url = f'https://www.tendersarabia.com/tenders/{slug}/' + (f'?page={p}' if p > 1 else '')
        html = fetch(url)
        if not html:
            break
        got = parse_items(html, slug)
        if not got:
            break
        rows += got
        if len(got) < 10:
            break
        time.sleep(0.8)
    # 去重
    seen, uniq = set(), []
    for r in rows:
        if r['url'] in seen:
            continue
        seen.add(r['url'])
        uniq.append(r)
    return uniq


def main():
    ap = argparse.ArgumentParser(description='TendersArabia 免费采集（中东 12 国）')
    ap.add_argument('--countries', help='逗号分隔 slug，默认 12 国')
    ap.add_argument('--pages', type=int, default=2, help='每国抓几页（每页约 10～30 条）')
    ap.add_argument('--out', required=True)
    ap.add_argument('--search', action='store_true', help='按 BHS/旅检关键词检索，而不是逐国翻列表')
    ap.add_argument('--terms', help='逗号分隔检索词，默认 SEARCH_TERMS')
    args = ap.parse_args()

    if args.search:
        terms = [t.strip() for t in (args.terms or ','.join(SEARCH_TERMS)).split(',') if t.strip()]
        rows, seen = [], set()
        for term in terms:
            got = search(term, args.pages)
            for r in got:
                key = r.get('ref') or r.get('url')
                if not key or key in seen:
                    continue
                seen.add(key)
                r['hit'] = bhs_match(r.get('title') or '', r.get('ref') or '')
                # country slug comes from /tenders/{country}/...
                m = re.search(r'/tenders/([^/]+)/', r.get('url') or '')
                r['iso'] = COUNTRIES.get(m.group(1).lower(), '--') if m else '--'
                rows.append(r)
            print(f'{term:22s} {len(got):3d} 条，累计 {len(rows)}', flush=True)
        with open(args.out, 'w', encoding='utf-8') as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
        hits = [r for r in rows if r['hit'] and r['iso'] != '--']
        print(f'\n合计 {len(rows)} 条，命中 {len(hits)} 条 -> {args.out}', flush=True)
        for r in hits:
            print(f"  [{r['iso']}] {r['deadline']} {r['title'][:90]} <{','.join(r['hit'][:2])}>", flush=True)
        return 0

    slugs = [s.strip() for s in (args.countries or ','.join(COUNTRIES)).split(',') if s.strip()]
    allrows = []
    for slug in slugs:
        rows = scan(slug, args.pages)
        for r in rows:
            low = r['title'].lower()
            r['hit'] = bhs_match(r.get('title') or '', r.get('ref') or '')
            r['iso'] = COUNTRIES.get(slug, '--')
        allrows += rows
        hitn = sum(1 for r in rows if r['hit'])
        print(f'{slug:14s} {len(rows):3d} 条，关键词命中 {hitn}', flush=True)

    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(allrows, f, ensure_ascii=False, indent=1)
    print(f'\n合计 {len(allrows)} 条，命中 {sum(1 for r in allrows if r["hit"])} 条 -> {args.out}')
    for r in allrows:
        if r['hit']:
            print(f"  [{r['iso']}] {r['deadline']} {r['title'][:90]} <{','.join(r['hit'][:2])}>")
    return 0


if __name__ == '__main__':
    sys.exit(main())
