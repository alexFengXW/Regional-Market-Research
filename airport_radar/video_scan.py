#!/usr/bin/env python3
"""旅检（旅客安检）视频线索：今日该搜什么、收进来的怎么验、怎么入库。

日更里视频线索不是「有就收」，而是有下限、有出处、有去重：
YouTube / LinkedIn / 厂商官网都算来源，但同一条视频在库里的 key 只有一个，
且必须落 track=passenger、kind=video。

用法：
    python video_scan.py --plan              # 今天该搜的国家、厂商与关键词
    python video_scan.py --stats             # 已入库视频按首次发现日统计
    python video_scan.py --check videos.json # 只校验，不入库
    python video_scan.py --import videos.json
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = json.loads((ROOT / 'video_sources.json').read_text(encoding='utf-8'))
DAILY_MIN = 5


def rot(seq, n):
    if not seq:
        return seq
    k = n % len(seq)
    return seq[k:] + seq[:k]


def plan(day=None):
    day = day or date.today()
    n = day.toordinal()
    vendors = rot(SOURCES['vendors'], n)[:4]
    countries = rot(SOURCES['countries'], n)[:3]
    queries = []
    for c in countries:
        for tpl in SOURCES['query_templates'][:3]:
            queries.append(tpl.replace('{country}', c))
    for v in vendors[:2]:
        queries.append(SOURCES['query_templates'][4].replace('{country}', countries[0]))
        queries.append(SOURCES['query_templates'][5].replace('{vendor}', v['name']))
    out = {'date': day.isoformat(), 'daily_min': DAILY_MIN,
           'vendors': [{'name': v['name'], 'site': v['site'], 'youtube': v['youtube'], 'focus': v['focus']}
                       for v in vendors],
           'countries': countries,
           'queries': queries[:14],
           'accept_domains': SOURCES['accept_domains'],
           'rule': SOURCES['relevance_rule']}
    return out


def video_key(url):
    """同一条视频只认一个 key：YouTube 取 v=，其余按域名+路径归一。"""
    u = (url or '').strip()
    m = re.search(r'(?:v=|youtu\.be/)([A-Za-z0-9_-]{6,})', u)
    if 'youtu' in u and m:
        return 'video:youtube:' + m.group(1)
    norm = re.sub(r'[?#].*$', '', u).rstrip('/').lower()
    norm = re.sub(r'^https?://(www\.)?', '', norm)
    return 'video:' + re.sub(r'[^a-z0-9]+', '-', norm)[:80]


def validate(items):
    """把候选视频整理成 import_curated 认识的条目，并挑出不合格的。"""
    ok, bad = [], []
    for raw in items:
        url = (raw.get('video_url') or raw.get('url') or '').strip()
        problems = []
        if not re.match(r'^https?://', url):
            problems.append('缺少视频地址')
        # 平台视频（YouTube/LinkedIn/Vimeo）与厂商官网视频都收：
        # 关键是能点开、能看见旅检场景，而不是限定在某个域名。
        country = raw.get('country')
        if country not in SOURCES['countries'] and country != '跨区域':
            problems.append('国家不在中东 12 国内')
        title = (raw.get('title') or '').strip()
        if len(title) < 6:
            problems.append('标题过短，无法判断内容')
        if not raw.get('publisher'):
            problems.append('缺少发布方（厂商/机场/媒体）')
        if not (raw.get('published_at') or raw.get('observed_at')):
            problems.append('缺少发布日期')
        if problems:
            bad.append({'title': title or url, 'url': url, 'problems': problems})
            continue
        details = {
            'video_url': url,
            'publisher': raw['publisher'],
            'note': raw.get('note') or '',
            'relevance_type': raw.get('relevance_type') or '旅检视频',
            'thumbnail_url': raw.get('thumbnail_url') or '',
            'project_url': raw.get('project_url') or '',
            'evidence_urls': raw.get('evidence_urls') or [url],
            'components': raw.get('components') or [],
            'scope_grade': 'explicit',
        }
        ok.append({
            'kind': 'video',
            'item_key': video_key(url),
            'country': country,
            'track': 'passenger',
            'subtype': raw.get('subtype') or '旅检视频',
            'title': title,
            'status': raw.get('status') or 'project_showcase',
            'source_url': url,
            'published_at': (raw.get('published_at') or raw.get('observed_at'))[:10],
            'first_seen': (raw.get('first_seen') or date.today().isoformat())[:10],
            'details': details,
        })
    return ok, bad


def main():
    ap = argparse.ArgumentParser(description='旅检视频线索：计划、校验、入库')
    ap.add_argument('--plan', action='store_true')
    ap.add_argument('--stats', action='store_true')
    ap.add_argument('--check', default='')
    ap.add_argument('--import', dest='do_import', default='')
    args = ap.parse_args()

    if args.plan or (not args.check and not args.do_import and not args.stats):
        print(json.dumps(plan(), ensure_ascii=False, indent=1))
        return 0

    import storage
    storage.init()

    if args.stats:
        with storage.db() as con:
            rows = storage.records(con, "SELECT first_seen, COUNT(*) c FROM curated_items "
                                        "WHERE kind='video' GROUP BY first_seen ORDER BY first_seen DESC LIMIT 14")
            today_n = con.execute("SELECT COUNT(*) FROM curated_items WHERE kind='video' AND first_seen=?",
                                  (storage.today(),)).fetchone()[0]
        print(f'今日新增旅检视频 {today_n} 条（下限 {DAILY_MIN} 条）')
        for r in rows:
            print(f"  {r['first_seen']}  {r['c']} 条")
        return 0

    path = Path(args.check or args.do_import)
    if not path.is_absolute():
        path = ROOT / path
    payload = json.loads(path.read_text(encoding='utf-8'))
    items = payload.get('items') if isinstance(payload, dict) else payload
    ok, bad = validate(items or [])
    print(f'可入库 {len(ok)} 条 / 不合格 {len(bad)} 条')
    for b in bad:
        print(f"  ✗ {b['title'][:50]} -> {'；'.join(b['problems'])}")
    for o in ok:
        print(f"  ✓ [{o['country']}] {o['title'][:56]}  ({o['details']['publisher']})")
    if args.do_import and ok:
        res = storage.import_curated({'items': ok})
        print(f"已入库 {res['updated']} 条")
        if res['updated'] < DAILY_MIN:
            print(f'注意：今日视频 {res["updated"]} 条，低于每日下限 {DAILY_MIN} 条，继续补搜。')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
