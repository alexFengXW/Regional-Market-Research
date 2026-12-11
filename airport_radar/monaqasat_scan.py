#!/usr/bin/env python3
"""卡塔尔 Monaqasat（国家统一采购门户）招标采集。

站点 `monaqasat.mof.gov.qa` 对境外机房 IP 直接超时/422（本机与浏览器都打不开），
ZenRows 的 js_render 也仍是 422；**只有 premium_proxy 且出口落在卡塔尔（proxy_country=qa）
才返回 200**。该站列表是服务端渲染，因此不需要 js_render，10 额度/页即可。

每页固定 20 条，路径 `/TendersOnlineServices/AvailableMinistriesTenders/<n>`，
n 从 1 递增，越界返回空列表。

用法：
    python airport_radar/monaqasat_scan.py --out .scratch/mona-2026-12-11.json
    python airport_radar/monaqasat_scan.py --pages 6 --no-remote
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

from bs4 import BeautifulSoup

BASE = 'https://monaqasat.mof.gov.qa/TendersOnlineServices/AvailableMinistriesTenders/%d'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
KEY_FILE = os.path.expanduser('~/.wpscomate/agent/secrets/zenrows_key.txt')

EN = ['baggage', 'luggage', 'bhs', 'conveyor', 'sorter', 'sortation', 'screening',
      'x-ray', 'xray', 'scanner', 'carousel', 'check-in', 'hold bag', 'security equipment',
      'metal detector', 'explosive', 'ct scan', 'airport', 'terminal building', 'apron',
      'aviation', 'airline', 'civil aviation', 'airport security']
AR = ['أمتعة', 'حقائب', 'حقيبة', 'سيور', 'ناقل', 'فرز', 'أشعة', 'سكانر', 'ماسح',
      'مطار', 'صالة', 'أمن', 'تفتيش', 'متفجرات', 'كشف', 'الطيران', 'طيران']


def fetch(url, timeout=120):
    key = open(KEY_FILE).read().strip()
    q = ('https://api.zenrows.com/v1/?apikey=%s&url=%s&premium_proxy=true&proxy_country=qa'
         % (key, urllib.parse.quote(url, safe='')))
    req = urllib.request.Request(q, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(4000000).decode('utf-8', 'replace')


def clean(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s or '')).strip()


def parse(html, page):
    """每张卡片是 div.custom-cards：col-header 里是招标号与标题，其余 cards-row 为字段对。"""
    soup = BeautifulSoup(html, 'html.parser')
    out = []
    for card in soup.find_all('div', class_='custom-cards'):
        a = card.select_one('.col-header .card-title a') or card.find('a', href=re.compile(r'TenderDetails'))
        if not a:
            continue
        ref_el = card.select_one('.col-header .card-label')
        fields = {}
        for row in card.select('.cards-row'):
            lab, val = row.select_one('.card-label'), row.select_one('.card-title')
            if lab and val:
                fields.setdefault(clean(lab.get_text()), clean(val.get_text()))
        # 招标部门在第二组 col-header 里（col-md-3），不在 cards-row 内
        for head in card.select('.col-header'):
            lab, val = head.select_one('.card-label'), head.select_one('.card-title')
            if lab and val and clean(lab.get_text()) == 'Ministry':
                fields.setdefault('Ministry', clean(val.get_text()))
        # 截止日挂在右侧倒计时圆环下的 card-label：'Close date 11/01/2027'
        circ = card.select_one('.circle-container .card-label')
        if circ:
            txt = [x.strip() for x in circ.get_text('\n').split('\n') if x.strip()]
            if txt:
                fields.setdefault('Close date', txt[-1])
        title = clean(a.get_text())
        low = (title + ' ' + fields.get('Ministry', '')).lower()
        hits = [k for k in EN if k in low] + [k for k in AR if k in (title + fields.get('Ministry', ''))]
        out.append(dict(page=page, ref=clean(ref_el.get_text()) if ref_el else '', title=title,
                        ministry=fields.get('Ministry', ''),
                        sector=fields.get('Requested Sector Type', ''),
                        type=fields.get('Type', ''), publish=fields.get('Publish date', ''),
                        close=fields.get('Close date', ''), bond=fields.get('Tender Bond (QAR)', ''),
                        docs_value=fields.get('Documents value (QR)', ''),
                        url='https://monaqasat.mof.gov.qa' + a['href'], hit=hits))
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--pages', type=int, default=12, help='最多翻到第 n 页（越界自然停）')
    ap.add_argument('--no-remote', action='store_true', help='只跑本机直连（会失败，用于对照）')
    args = ap.parse_args()

    rows, empty_pages, fails = [], [], []
    for page in range(1, args.pages + 1):
        url = BASE % page
        try:
            if args.no_remote:
                req = urllib.request.Request(url, headers={'User-Agent': UA})
                html = urllib.request.urlopen(req, timeout=45).read().decode('utf-8', 'replace')
            else:
                html = fetch(url)
        except Exception as e:  # noqa: BLE001
            fails.append(dict(page=page, error=f'{type(e).__name__}: {e}'[:120]))
            print(f'第 {page:2d} 页失败 {type(e).__name__}', flush=True)
            continue
        got = parse(html, page)
        if not got:
            empty_pages.append(page)
            print(f'第 {page:2d} 页无条目，停止翻页', flush=True)
            break
        rows += got
        print(f'第 {page:2d} 页 {len(got):2d} 条，累计 {len(rows)}，命中 {sum(1 for r in rows if r["hit"])}',
              flush=True)
        time.sleep(0.6)

    json.dump(dict(scanned_at=time.strftime('%Y-%m-%dT%H:%M:%S%z'), rows=rows,
                   empty_pages=empty_pages, fails=fails),
              open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'\n合计 {len(rows)} 条 -> {args.out}')
    for r in rows:
        if r['hit']:
            print(f"  {r['ref']:>12} | 截止 {r['close']:10} | {r['ministry'][:28]:28} | {r['title'][:70]}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
