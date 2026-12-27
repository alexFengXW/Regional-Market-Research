# -*- coding: utf-8 -*-
"""刷新业主 logo 与公开联系方式。

数据主文件是 data/owners.json（人工核过口径，随仓库提交）。本脚本只做「刷新」：
- 有 logo 就不动，缺 logo 才去官网找；
- 已有邮箱/电话不覆盖，缺的才去联系页补。
不会改机场归属、备注与类型。

用法：python airport_radar/build_owners.py [--slug cluster2] [--dry]
"""
import argparse, json, re, sys
from pathlib import Path
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding='utf-8')
requests.packages.urllib3.disable_warnings()
ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data' / 'owners.json'
LOGO_DIR = ROOT / 'assets' / 'owners'
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36',
      'Accept-Language': 'en-US,en;q=0.9,ar;q=0.8'}
BAD_HOST = ('facebook', 'twitter', 'linkedin', 'instagram', 'youtube', 'google', 'gstatic', 'doubleclick')
BAD_MAIL = ('bootstrap', 'jquery', 'sentry', 'example', 'wixpress', 'sdk@', '.png', '.jpg', '.webp', '.js')
CONTACT_PATHS = ('/contact', '/contact-us', '/en/contact', '/en/contact-us', '/contactus', '/ar/contact')


def get(url, timeout=25):
    try:
        r = requests.get(url, headers=UA, timeout=timeout, verify=False, allow_redirects=True)
        return r if r.status_code == 200 else None
    except Exception:
        return None


def pick_logo(soup, base):
    cand = []
    for tag, attr in (('meta', 'content'), ('link', 'href')):
        for m in soup.find_all(tag):
            key = ' '.join(filter(None, [m.get('property', ''), m.get('name', ''), ' '.join(m.get('rel') or [])])).lower()
            v = m.get(attr)
            if v and ('logo' in key or 'icon' in key):
                cand.append((3 if 'logo' in key else 1, urljoin(base, v)))
    for img in soup.find_all('img'):
        src = img.get('src') or ''
        hint = ' '.join(filter(None, [img.get('alt', ''), ' '.join(img.get('class') or []), img.get('id', '')])).lower()
        if not src:
            continue
        score = 4 if 'logo' in hint else (2 if 'logo' in src.lower() else 0)
        if score:
            cand.append((score, urljoin(base, src)))
    seen = set()
    for score, u in sorted(cand, key=lambda x: -x[0]):
        if u in seen or any(b in urlparse(u).netloc for b in BAD_HOST):
            continue
        seen.add(u)
        yield u


def save_logo(slug, url):
    r = get(url, timeout=30)
    if r is None or len(r.content) < 1200:
        return ''
    ct = r.headers.get('Content-Type', '')
    ext = '.svg' if ('svg' in ct or url.lower().endswith('.svg')) else '.png'
    path = LOGO_DIR / f'{slug}{ext}'
    LOGO_DIR.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    return f'assets/owners/{slug}{ext}'


def good_mail(m):
    m = m.lower().strip('.,;:')
    return bool('@' in m and len(m) <= 60 and not any(b in m for b in BAD_MAIL)
                and re.match(r'^[\w.+-]+@[\w-]+\.[\w.-]{2,}$', m))


def scan_contact(base):
    mails, tels = set(), set()
    for p in CONTACT_PATHS:
        r = get(urljoin(base, p), timeout=18)
        if r is None or len(r.text) < 800:
            continue
        soup = BeautifulSoup(r.text, 'html.parser')
        for a in soup.find_all('a', href=True):
            h = a['href'].lower()
            if h.startswith('mailto:'):
                m = a['href'][7:].split('?')[0]
                if good_mail(m):
                    mails.add(m.lower())
            elif h.startswith('tel:'):
                t = re.sub(r'[^\d+]', '', a['href'][4:])
                if 7 <= len(t) <= 16:
                    tels.add(t)
        for m in re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+', r.text):
            if good_mail(m):
                mails.add(m.lower())
        if mails or tels:
            break
    return sorted(mails)[:3], sorted(tels)[:2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--slug'); ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    rows = json.loads(DATA.read_text(encoding='utf-8'))
    changed = 0
    for o in rows:
        if a.slug and o['slug'] != a.slug:
            continue
        touched = False
        if not o.get('logo'):
            page = get(o['site'])
            if page is not None:
                soup = BeautifulSoup(page.text, 'html.parser')
                for url in pick_logo(soup, page.url):
                    got = save_logo(o['slug'], url)
                    if got:
                        o['logo'] = got
                        o['logo_source'] = 'official'
                        touched = True
                        break
        if not o.get('emails') and not o.get('phones'):
            mails, tels = scan_contact(o['site'])
            if mails or tels:
                o['emails'], o['phones'] = mails, tels
                o['contact_gap'] = ''
                touched = True
        print(f"{o['slug']:<14} logo={o.get('logo') or '-':<34} mail={o.get('emails')} tel={o.get('phones')}")
        changed += touched
    if not a.dry:
        DATA.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding='utf-8')
        print('updated', changed, 'owner(s) ->', DATA)


if __name__ == '__main__':
    main()
