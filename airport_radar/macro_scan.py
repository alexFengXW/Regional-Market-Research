"""Daily macro lead harvest: Google News RSS -> candidate leads for the 12 countries.

The script only *collects* candidates; every item must still be opened and
confirmed against the original source before it goes into the database.

    python macro_scan.py [--days 3] [--out macro-YYYY-MM-DD.json]
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'radar.sqlite3'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36'

COUNTRIES = {
    '叙利亚': ['syria', 'damascus', 'aleppo', 'latakia'],
    '黎巴嫩': ['lebanon', 'beirut', 'rafic hariri'],
    '塞浦路斯': ['cyprus', 'nicosia', 'larnaca', 'paphos'],
    '伊拉克': ['iraq', 'baghdad', 'erbil', 'basra', 'karbala', 'najaf', 'mosul'],
    '约旦': ['jordan', 'amman', 'aqaba', 'queen alia'],
    '科威特': ['kuwait'],
    '沙特阿拉伯': ['saudi', 'riyadh', 'jeddah', 'dammam', 'medina', 'neom', 'red sea airport'],
    '巴林': ['bahrain', 'manama'],
    '卡塔尔': ['qatar', 'doha', 'hamad'],
    '阿联酋': ['uae', 'united arab emirates', 'dubai', 'abu dhabi', 'sharjah', 'maktoum', 'al maktoum'],
    '阿曼': ['oman', 'muscat', 'salalah', 'duqm'],
    '也门': ['yemen', 'aden', 'sanaa'],
}

BHS_TERMS = ['baggage handling', 'baggage system', 'bhs', 'hbs', 'cbis', 'eds',
             'hold baggage', 'in-line baggage', 'baggage screening', 'baggage conveyor',
             'baggage sortation', 'baggage reclaim', 'baggage carousel', 'carousel',
             'reclaim carousel', 'make-up carousel', 'early baggage', 'ebs',
             'tilt-tray', 'tray sorter', 'cross-belt', 'belt conveyor', 'roller conveyor',
             'check-in counter', 'check-in conveyor', 'bag drop',
             'security scanner', 'security screening equipment', 'x-ray', 'ct scanner',
             'explosive detection', 'conveyor']
PROCURE = ['tender', 'bid', 'rfp', 'rfq', 'eoi', 'prequalification', 'contract', 'award',
           'procurement', 'epc', 'expansion', 'upgrade', 'renovation', 'refurbish',
           'new terminal', 'terminal 2', 'master plan', 'consultancy']
AIRPORT = ['airport', 'terminal', 'aviation', '民航', '机场']

REGION_QUERIES = [
    'Middle East airport baggage handling contract',
    'Gulf airport terminal expansion tender',
    'airport security screening tender Middle East',
]
# Per-country angles: news desks rarely tag "BHS", so widen to terminal works.
COUNTRY_QUERIES = ['{c} airport terminal expansion',
                   '{c} airport baggage OR scanner OR screening tender',
                   '{c} airport contract awarded']


def build_queries():
    out = list(REGION_QUERIES)
    for names in COUNTRIES.values():
        base = names[0].title() if names[0] != 'uae' else 'UAE'
        for tpl in COUNTRY_QUERIES:
            out.append(tpl.format(c=base))
    return out


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en,ar;q=0.8'})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def news(query, days):
    url = ('https://news.google.com/rss/search?q=' + urllib.parse.quote(query)
           + '&hl=en-US&gl=US&ceid=US:en')
    try:
        root = ET.fromstring(get(url))
    except Exception:  # noqa: BLE001
        return []
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    out = []
    for item in root.iter('item'):
        title = (item.findtext('title') or '').strip()
        link = (item.findtext('link') or '').strip()
        pub = item.findtext('pubDate')
        try:
            when = parsedate_to_datetime(pub) if pub else None
        except (TypeError, ValueError):
            when = None
        if not link or (when and when < cutoff):
            continue
        out.append({'title': title, 'url': link,
                    'published_at': when.astimezone().strftime('%Y-%m-%d') if when else '',
                    'source': (item.findtext('source') or '').strip(),
                    'snippet': re.sub(r'<[^>]+>', '', item.findtext('description') or '')[:400]})
    return out


FEEDS = [
    ('MEED', 'https://www.meed.com/rss'),
    ('Zawya', 'https://www.zawya.com/rss'),
    ('Airport Technology', 'https://www.airport-technology.com/feed/'),
    ('Global Construction Review', 'https://www.globalconstructionreview.com/feed/'),
]


def feed_items(name, url, days):
    """Trade press carries the awards and EPC packages that news search buries."""
    try:
        root = ET.fromstring(get(url, timeout=20))
    except Exception:  # noqa: BLE001
        return []
    cutoff = datetime.now(timezone.utc) - timedelta(days=max(days, 21))
    out = []
    for item in root.iter():
        tag = item.tag.split('}')[-1]
        if tag not in ('item', 'entry'):
            continue
        def pick(*names):
            for child in item:
                if child.tag.split('}')[-1] in names and (child.text or child.get('href')):
                    return (child.text or child.get('href') or '').strip()
            return ''
        title, link = pick('title'), pick('link')
        pub = pick('pubDate', 'published', 'updated', 'date')
        when = None
        if pub:
            try:
                when = parsedate_to_datetime(pub)
            except (TypeError, ValueError):
                try:
                    when = datetime.fromisoformat(pub.replace('Z', '+00:00'))
                except ValueError:
                    when = None
        if not title or not link or (when and when < cutoff):
            continue
        out.append({'title': title, 'url': link, 'source': name,
                    'published_at': when.astimezone().strftime('%Y-%m-%d') if when else '',
                    'snippet': re.sub(r'<[^>]+>', '', pick('description', 'summary', 'content'))[:400]})
    return out


def classify(text):
    low = text.lower()
    for country, words in COUNTRIES.items():
        if any(w in low for w in words):
            return country
    return ''


def existing_urls():
    if not DB.exists():
        return set()
    con = sqlite3.connect(str(DB))
    urls = {r[0] for r in con.execute('SELECT url FROM resources')}
    try:
        urls |= {r[0] for r in con.execute('SELECT source_url FROM curated_items')}
    except sqlite3.Error:
        pass
    con.close()
    return urls


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--days', type=int, default=4)
    ap.add_argument('--out', type=Path, default=None)
    args = ap.parse_args()
    date = datetime.now().strftime('%Y-%m-%d')
    seen = existing_urls()
    found, dropped = {}, 0
    queries = build_queries()
    pool = []
    for q in queries:
        pool.extend(news(q, args.days))
    for name, url in FEEDS:
        pool.extend(feed_items(name, url, args.days))
    for row in pool:
        blob = f"{row['title']} {row['snippet']}".lower()
        if not any(t in blob for t in AIRPORT):
            dropped += 1; continue
        if not any(t in blob for t in PROCURE + BHS_TERMS):
            dropped += 1; continue
        country = classify(blob)
        if not country:
            dropped += 1; continue
        if row['url'] in seen or row['url'] in found:
            continue
        hits = [t for t in BHS_TERMS if t in blob]
        row['country'] = country
        row['bhs_hits'] = hits
        row['tier'] = 'bhs' if hits else 'airport_works'
        found[row['url']] = row
    rows = sorted(found.values(), key=lambda r: (r['tier'] != 'bhs', r['published_at']), reverse=False)
    payload = {'date': date, 'generated_at': datetime.now().isoformat(timespec='seconds'),
               'queries': queries, 'dropped': dropped, 'candidates': rows}
    out = args.out or ROOT / f'macro-{date}.json'
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({'candidates': len(rows), 'bhs': sum(1 for r in rows if r['tier'] == 'bhs'),
                      'dropped': dropped, 'file': out.name}, ensure_ascii=False))
    for r in rows[:12]:
        print(f"  [{r['tier']}] {r['country']} {r['published_at']} {r['title'][:80]}")


if __name__ == '__main__':
    main()
