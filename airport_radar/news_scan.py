"""Daily country news for the 经济 rail.

Pulls Google News RSS per country (economy / politics / aviation / security),
keeps items that actually mention the country, and stores them as
``country_news`` so the economy page has a "今日更新" rail of its own.

    python news_scan.py [--days 2] [--per-country 3]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import macro_scan as m
import storage

COUNTRIES = [
    ('叙利亚', 'Syria', 'sy'), ('黎巴嫩', 'Lebanon', 'lb'), ('塞浦路斯', 'Cyprus', 'cy'),
    ('伊拉克', 'Iraq', 'iq'), ('约旦', 'Jordan', 'jo'), ('科威特', 'Kuwait', 'kw'),
    ('沙特阿拉伯', 'Saudi Arabia', 'sa'), ('巴林', 'Bahrain', 'bh'), ('卡塔尔', 'Qatar', 'qa'),
    ('阿联酋', 'UAE', 'ae'), ('阿曼', 'Oman', 'om'), ('也门', 'Yemen', 'ye'),
]
TOPICS = ['{c} economy', '{c} election OR cabinet OR government', '{c} airport OR aviation', '{c} security OR conflict']

# How each country is spelled in headlines, for the cross-border test.
ALIASES = {iso: [en.lower()] + [w.lower() for w in m.COUNTRIES.get(zh, [])]
           for zh, en, iso in COUNTRIES}


def fetch(country_en, topic, days):
    q = topic.format(c=country_en)
    url = ('https://news.google.com/rss/search?q=' + urllib.parse.quote(q)
           + '&hl=en-US&gl=US&ceid=US:en')
    try:
        root = ET.fromstring(m.get(url))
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
        if not title or not link or (when and when < cutoff):
            continue
        src = (item.findtext('source') or '').strip()
        if src and title.endswith(' - ' + src):
            title = title[: -(len(src) + 3)].strip()
        out.append({'title': title, 'url': link, 'source': (item.findtext('source') or '').strip(),
                    'published_at': when.astimezone().strftime('%Y-%m-%d') if when else '',
                    'snippet': re.sub(r'<[^>]+>', '', item.findtext('description') or '')[:300]})
    return out


def cross_border(text, own_iso):
    low = text.lower()
    hits = [iso for iso, words in ALIASES.items() if iso != own_iso and any(w in low for w in words)]
    return len(hits) >= 1 and len(hits) <= 6


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--days', type=int, default=2)
    ap.add_argument('--per-country', type=int, default=3)
    args = ap.parse_args()
    storage.init()
    added = 0
    per = {}
    for zh, en, iso in COUNTRIES:
        seen, rows = set(), []
        for topic in TOPICS:
            for row in fetch(en, topic, args.days):
                blob = (row['title'] + ' ' + row['snippet']).lower()
                if not any(w in blob for w in ALIASES[iso]):
                    continue
                if row['url'] in seen:
                    continue
                seen.add(row['url'])
                row['cross_border'] = cross_border(row['title'] + ' ' + row['snippet'], iso)
                rows.append(row)
        rows.sort(key=lambda r: r['published_at'], reverse=True)
        rows = rows[:args.per_country]
        per[iso] = len(rows)
        for row in rows:
            key = 'news-' + iso + '-' + hashlib.sha1(row['url'].encode()).hexdigest()[:10]
            note = row['snippet'] or ''
            if note.startswith(row['title'][:20]):
                note = note[len(row['title']):].strip(' -–—:')
            details = {
                'note': note or row['source'] or '',
                'publisher': row['source'],
                'cross_border': row['cross_border'],
                'evidence_urls': [row['url']],
                'topic': 'country_news',
            }
            with storage.db() as con:
                con.execute(
                    'INSERT INTO curated_items(kind,item_key,country,track,subtype,title,status,source_url,'
                    'published_at,observed_at,details_json,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?) '
                    'ON CONFLICT(item_key) DO UPDATE SET title=excluded.title,details_json=excluded.details_json,'
                    'updated_at=excluded.updated_at',
                    ('country_news', key, zh, 'general', '国别要闻', row['title'], 'published',
                     row['url'], row['published_at'], storage.now(),
                     json.dumps(details, ensure_ascii=False), storage.now()))
            added += 1
    print(json.dumps({'countries': per, 'written': added}, ensure_ascii=False))


if __name__ == '__main__':
    main()
