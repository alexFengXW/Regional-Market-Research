"""Recheck user-reported links, retire the dead ones, and repair or drop the lead.

Run daily right after the sweep:
    python link_health.py            # report only
    python link_health.py --apply    # retire links / swap evidence / delete leads
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time

import daily_sweep as ds
import storage

BLOCK_MARKERS = ('access denied', 'forbidden', 'captcha', 'cf-browser-verification',
                 'just a moment', 'attention required', '请求过于频繁')
MIN_CHARS = 400


def check_http(url):
    for attempt in range(2):
        try:
            status, final, ctype, raw = ds.fetch(url)
            text = ds.clean_text(raw.decode('utf-8', 'ignore')) if 'html' in ctype else ''
            if 200 <= status < 300 and len(text) >= MIN_CHARS:
                low = text.lower()
                if not any(m in low for m in BLOCK_MARKERS):
                    return True, '', final
            return False, f'HTTP {status} / 正文 {len(text)} 字', final
        except Exception as exc:  # noqa: BLE001
            err = f'{type(exc).__name__}: {exc}'[:200]
            if attempt == 0:
                time.sleep(2)
    return False, err, url


def check_browser(urls, headed=False):
    """Second chance through Chromium: some sites only answer a real browser."""
    if ds.browser_fetch is None:
        return {}
    try:
        pages = ds.browser_fetch.render_urls(urls, workers=3, timeout=30,
                                             headed=headed, wait_ms=4000)
    except Exception:  # noqa: BLE001
        return {}
    return {u: (len(p.get('text') or ''), p.get('error', '')) for u, p in pages.items()}


def pick_replacement(item, dead_url):
    for cand in storage.replacement_candidates(item['country'], dead_url):
        if not cand['url'] or cand['url'] == dead_url:
            continue
        return cand
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true', help='真正执行移除/替换，默认只报告')
    ap.add_argument('--headed', action='store_true')
    ap.add_argument('--limit', type=int, default=40)
    args = ap.parse_args()

    reports = storage.open_reports()
    urls = []
    for r in reports:
        if r['url'] not in urls:
            urls.append(r['url'])
    urls = urls[:args.limit]
    if not urls:
        print(json.dumps({'checked': 0, 'note': '没有待处理的链接反馈'}, ensure_ascii=False))
        return

    dead = []
    for url in urls:
        ok, err, final = check_http(url)
        if not ok:
            dead.append([url, err])
    if dead:
        rendered = check_browser([u for u, _ in dead], headed=args.headed)
        alive = {u for u, (chars, err) in rendered.items() if chars >= MIN_CHARS and not err}
        for url in alive:
            for r in reports:
                if r['url'] == url:
                    storage.close_report(r['id'], 'resolved', resolution='浏览器复查可访问')
        dead = [[u, e] for u, e in dead if u not in alive]

    summary = {'checked': len(urls), 'alive': len(urls) - len(dead), 'dead': dead,
               'actions': []}
    for url, err in dead:
        rows = [r for r in reports if r['url'] == url]
        for r in rows:
            storage.close_report(r['id'], 'retry_failed', err)
        item = None
        for cur in storage.curated_by_url(url):
            item = cur
            break
        rid = storage.resource_by_url(url)
        if rid:
            summary['actions'].append({'url': url, 'action': 'deactivate_resource', 'error': err})
            if args.apply:
                storage.deactivate_resource(rid, err)
        if item is None:
            storage.record_removal(url, rows[0]['target'] if rows else '', err,
                                   note='非线索直接引用，仅记录')
            continue
        repl = pick_replacement(item, url)
        if repl:
            summary['actions'].append({'item': item['item_key'], 'action': 'swap_evidence',
                                       'replacement': repl['url'], 'title': repl['title']})
            if args.apply:
                storage.append_evidence(item['item_key'], repl['url'],
                                        '原证据链接失效（%s），改挂同国仍可访问的监测来源。' % err)
                storage.record_removal(url, item['item_key'], err, repl['url'], '已挂替代来源')
        else:
            summary['actions'].append({'item': item['item_key'], 'action': 'delete_lead',
                                       'title': item['title'], 'error': err})
            if args.apply:
                storage.remove_curated(item['item_key'], '证据链接失效且无替代：%s' % err)
                storage.record_removal(url, item['item_key'], err, '', '无替代来源，线索已删除')

    if args.apply and dead:
        try:
            import app
            app.build_static()
        except Exception:  # noqa: BLE001
            pass
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    sys.exit(main())
