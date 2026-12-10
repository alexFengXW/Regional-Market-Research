"""Recheck user-reported links, then repair or drop them.

Run daily right after the sweep:
    python link_health.py            # 只报告，不动库
    python link_health.py --apply    # 达到条件才停用来源 / 换证据 / 删线索

判定分三态，别把「没读到」当「死链」：

- `ok`      2xx + 正文够长 + 无拦截标记
- `blocked` 401/403/429/503、验证码与 Cloudflare 页、正文过短（多半是动态渲染）
- `dead`    其余失败（404/410、域名不通、连续两次真的打不开）

只有 `dead` 会走到删除逻辑，而且要求**同一链接连续两次失败**（第一次只标记 retry，
第二天再核对一次）；`blocked` 一律转人工验证队列，绝不删线索——这正是 403 与死链
必须分开的原因。
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import daily_sweep as ds
import storage

BLOCK_MARKERS = ('access denied', 'forbidden', 'captcha', 'cf-browser-verification',
                 'just a moment', 'attention required', '请求过于频繁', 'enable javascript',
                 '正在验证', '人机验证')
BLOCK_STATUS = (401, 403, 405, 429, 503)
MIN_CHARS = 400
RETRY_BEFORE_ACTION = 2


def check_http(url):
    """返回 (state, detail, final_url)，state 取 ok / blocked / dead。"""
    err = ''
    for attempt in range(2):
        try:
            status, final, ctype, raw = ds.fetch(url)
            text = ds.clean_text(raw.decode('utf-8', 'ignore')) if 'html' in ctype else ''
            low = text.lower()
            if status in BLOCK_STATUS:
                return 'blocked', f'HTTP {status}（访问受限，非死链）', final
            if 200 <= status < 300:
                if any(m in low for m in BLOCK_MARKERS):
                    return 'blocked', f'HTTP {status} 但命中拦截标记', final
                if len(text) < MIN_CHARS:
                    return 'blocked', f'HTTP {status} 但正文仅 {len(text)} 字（疑似动态渲染）', final
                return 'ok', '', final
            if status in (404, 410):
                return 'dead', f'HTTP {status}', final
            err = f'HTTP {status}'
        except Exception as exc:  # noqa: BLE001
            err = f'{type(exc).__name__}: {exc}'[:200]
        if attempt == 0:
            time.sleep(2)
    return 'dead', err, url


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

    state = {}
    for url in urls:
        kind, detail, final = check_http(url)
        state[url] = (kind, detail)

    unreachable = [u for u, (k, _) in state.items() if k != 'ok']
    if unreachable:
        rendered = check_browser(unreachable, headed=args.headed)
        for url, (chars, err) in rendered.items():
            if chars >= MIN_CHARS and not err:
                state[url] = ('ok', '浏览器复查可访问')
                for r in reports:
                    if r['url'] == url:
                        storage.close_report(r['id'], 'resolved', resolution='浏览器复查可访问')

    summary = {'checked': len(urls), 'ok': 0, 'blocked': [], 'dead': [],
               'retry': [], 'actions': []}
    for url, (kind, detail) in state.items():
        rows = [r for r in reports if r['url'] == url]
        if kind == 'ok':
            summary['ok'] += 1
            continue

        if kind == 'blocked':
            summary['blocked'].append({'url': url, 'detail': detail})
            for r in rows:
                storage.close_report(r['id'], 'needs_manual', detail,
                                     '访问受限，已转入人工验证队列；不删除线索')
            summary['actions'].append({'url': url, 'action': 'queue_manual', 'detail': detail})
            continue

        # kind == 'dead'：第一次失败只记 retry，第二天再核一次才动库
        attempts = max((r.get('attempts') or 0) for r in rows) if rows else 0
        if attempts + 1 < RETRY_BEFORE_ACTION:
            summary['retry'].append({'url': url, 'detail': detail})
            for r in rows:
                storage.close_report(r['id'], 'retry', detail, '首次失败，明日复查')
            continue

        summary['dead'].append({'url': url, 'detail': detail})
        for r in rows:
            storage.close_report(r['id'], 'retry_failed', detail, '连续失败，已按死链处理')

        item = None
        for cur in storage.curated_by_url(url):
            item = cur
            break
        rid = storage.resource_by_url(url)

        if rid:
            summary['actions'].append({'url': url, 'action': 'deactivate_resource', 'error': detail})
            if args.apply:
                storage.deactivate_resource(rid, detail)

        if item is None:
            summary['actions'].append({'url': url, 'action': 'record_removal_only'})
            if args.apply:
                storage.record_removal(url, rows[0]['target'] if rows else '', detail,
                                       note='非线索直接引用，仅记录')
            continue

        repl = pick_replacement(item, url)
        if repl:
            summary['actions'].append({'item': item['item_key'], 'action': 'swap_evidence',
                                       'replacement': repl['url'], 'title': repl['title']})
            if args.apply:
                storage.append_evidence(item['item_key'], repl['url'],
                                        '原证据链接失效（%s），改挂同国仍可访问的监测来源。' % detail)
                storage.record_removal(url, item['item_key'], detail, repl['url'], '已挂替代来源')
        else:
            summary['actions'].append({'item': item['item_key'], 'action': 'delete_lead',
                                       'title': item['title'], 'error': detail})
            if args.apply:
                storage.remove_curated(item['item_key'], '证据链接失效且无替代：%s' % detail)
                storage.record_removal(url, item['item_key'], detail, '', '无替代来源，线索已删除')

    if args.apply and summary['dead']:
        try:
            import app
            app.build_static()
        except Exception:  # noqa: BLE001
            pass
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    sys.exit(main())
