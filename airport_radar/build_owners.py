# -*- coding: utf-8 -*-
"""从中东 12 国机场业主官网抓 logo 与公开联系方式，生成 data/owners.json。

用法：python airport_radar/build_owners.py [--probe]
"""
import json, re, sys, time, argparse
from pathlib import Path
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding='utf-8')
requests.packages.urllib3.disable_warnings()
ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
OUT_LOGO = ROOT / 'assets' / 'owners'
OUT_LOGO.mkdir(parents=True, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36',
      'Accept-Language': 'en-US,en;q=0.9,ar;q=0.8'}
BAD_HOST = ('facebook', 'twitter', 'linkedin', 'instagram', 'youtube', 'google', 'gstatic', 'doubleclick', 'adobe')


def fetch(url, timeout=25):
    try:
        r = requests.get(url, headers=UA, timeout=timeout, verify=False, allow_redirects=True)
        return r
    except Exception:
        return None


def candidates(soup, base):
    """按可信度列出 logo 图候选。"""
    out = []
    for tag, attr in (('meta', 'content'), ('link', 'href')):
        for m in soup.find_all(tag):
            key = ' '.join(filter(None, [m.get('property', ''), m.get('name', ''), m.get('rel') and ' '.join(m['rel']) or ''])).lower()
            href = m.get(attr)
            if href and ('logo' in key or 'icon' in key) and 'mask-icon' not in key:
                out.append((3 if 'logo' in key else 1, urljoin(base, href)))
    for img in soup.find_all('img'):
        src = img.get('src') or img.get('data-src') or ''
        hint = ' '.join([img.get('class') and ' '.join(img['class']) or '', img.get('id', ''), img.get('alt', '')]).lower()
        if not src:
            continue
        score = 0
        if 'logo' in hint: score += 4
        if 'logo' in src.lower(): score += 2
        if src.lower().endswith(('.svg', '.png')):
            score += 1
        if score >= 3:
            out.append((score, urljoin(base, src)))
    seen, uniq = set(), []
    for score, url in sorted(out, key=lambda x: -x[0]):
        if url in seen or any(b in urlparse(url).netloc for b in BAD_HOST):
            continue
        seen.add(url)
        uniq.append((score, url))
    return uniq


def contact(soup, text):
    mails = set()
    for a in soup.find_all('a', href=True):
        h = a['href']
        if h.lower().startswith('mailto:'):
            m = h[7:].split('?')[0].strip().strip(',;')
            if '@' in m and len(m) < 80: mails.add(m.lower())
        if h.lower().startswith('tel:'):
            pass
    for m in re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+', text):
        if not any(x in m.lower() for x in ('example', 'sentry', 'wixpress', 'domain.com')) and len(m) < 60:
            mails.add(m.lower())
    phones = set()
    for a in soup.find_all('a', href=True):
        h = a['href']
        if h.lower().startswith('tel:'):
            p = re.sub(r'[^\d+]', '', h[4:])
            if 7 <= len(p) <= 16: phones.add(p)
    return sorted(mails)[:4], sorted(phones)[:3]


def build():
    exec((ROOT.parent / '.scratch_owners.py').read_text(encoding='utf-8'), globals()) if (ROOT.parent / '.scratch_owners.py').exists() else None
    exec((ROOT.parent / '.scratch_map.py').read_text(encoding='utf-8'), globals())
    aps = json.loads((ROOT.parent / '.scratch_airports.json').read_text(encoding='utf-8'))
    for o in OWNERS:
        codes = [a['code'] for a in aps if MAP.get(a['code']) == o['slug']]
        o['airports'] = codes
        o['airport_names'] = [f"{a['code']}={a['name']}" for a in aps if MAP.get(a['code']) == o['slug']]
    # 集团行：Matarat 不直接持机场，但列出子公司机场便于对账
    for o in OWNERS:
        if o['slug'] == 'matarat':
            o['airports'] = []
            o['airport_names'] = []

    for o in OWNERS:
        rec = {'slug': o['slug'], 'name_en': o['name_en'], 'name_zh': o['name_zh'],
               'country': o['country'], 'iso': o['iso'], 'type': o['type'],
               'site': o['site'], 'procurement': o['procurement'],
               'airports': o['airports'], 'airport_count': len(o['airports']),
               'note': o['note'], 'emails': [], 'phones': [], 'logo': '', 'status': ''}
        r = fetch(o['site'])
        if r is not None and r.status_code == 200:
            rec['status'] = 'ok'
            soup = BeautifulSoup(r.text, 'html.parser')
            for t in soup(['script', 'style']): t.decompose()
            text = soup.get_text(' ', strip=True)
            mails, phones = contact(soup, text)
            rec['emails'], rec['phones'] = mails, phones
            got = False
            for score, url in candidates(soup, r.url)[:6]:
                lr = fetch(url, timeout=25)
                if lr is None or lr.status_code != 200 or len(lr.content) < 1200:
                    continue
                ext = '.svg' if url.lower().endswith('.svg') or 'svg' in lr.headers.get('Content-Type', '') else '.png'
                path = OUT_LOGO / (o['slug'] + ext)
                path.write_bytes(lr.content)
                rec['logo'] = f"assets/owners/{o['slug']}{ext}"
                got = True
                break
            rec['logo_found'] = got
        else:
            rec['status'] = f"blocked:{getattr(r,'status_code','ERR')}" if r is not None else 'blocked:ERR'
        print(f"{o['slug']:<14}{rec['status']:<12}{len(rec['airports']):>3} aprt  logo={rec['logo'] or '-':<28} mail={rec['emails'][:2]}")
        rec['note'] = o['note']; rec['name_layout'] = ''
        yield rec


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--probe', action='store_true')
    ap.parse_args()
    recs = list(build())
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / 'owners.json').write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding='utf-8')
    print('saved', len(recs), 'owners ->', DATA / 'owners.json')
