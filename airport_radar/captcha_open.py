#!/usr/bin/env python3
"""把被 Cloudflare / 验证码拦住的来源交给人工过验证，过了再回扫。

日更里 403 不等于「没更新」，也不等于死链——多数是 Cloudflare 挑战页。这个
脚本会把队列里的站点逐个在有头 Chromium 里打开，等你点完验证，检测到页面
恢复正文后自动记下，最后输出可直接喂给 daily_sweep.py --ids 的 ID 列表。

用法：
    python captcha_open.py --file challenges-2026-12-09.json
    python captcha_open.py --file challenges-2026-12-09.json --wait 600
    python captcha_open.py --urls https://a.example,https://b.example

过完验证务必用同一个 profile（默认 .browsers/captcha-profile）再扫，
否则 cf_clearance 这类 cookie 带不过去。
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent

CHALLENGE_TITLE = ('just a moment', 'attention required', '请稍候', '正在进行安全验证',
                   'checking your browser', 'verify you are human', '安全验证')
CHALLENGE_BODY = ('checking your browser', 'verify you are human', 'verify you are a human',
                  'enable javascript and cookies', 'cf-challenge', 'challenge-platform',
                  '请完成安全验证', '人机验证', 'unusual traffic')
# 这些不是挑战页，但同样读不到内容：过了验证却还是这些页面，不能算「通过」。
DENIED_BODY = ('access denied', "you don't have permission", 'you do not have permission',
               'request unsuccessful', 'reference #', 'error 1020', 'forbidden')


def looks_blocked(page):
    """还在挑战页上吗？

    只认挑战页标记（Just a moment / Checking your browser / 人机验证…）。
    早先还用「正文不足 400 字」当判据，结果 JS 渲染的正常页也被算成没通过，
    用户明明点完了还被记成失败。现在页面只要不是挑战页，就算通过。
    """
    try:
        title = (page.title() or '').lower()
    except Exception:  # noqa: BLE001
        return True
    if any(k in title for k in CHALLENGE_TITLE):
        return True
    try:
        body = page.inner_text('body')[:4000].lower()
    except Exception:  # noqa: BLE001
        return True
    if any(k in body for k in DENIED_BODY):
        return True
    return any(k in body for k in CHALLENGE_BODY)


def load_from_db(limit=0):
    """从库里取被拦住的来源（平台标记 blocked 且疑似挑战页），省得手工拼 URL。"""
    import storage
    storage.init()
    with storage.db() as con:
        rows = storage.records(con, """SELECT id,country,title,url,summary FROM resources
                                     WHERE is_active=1 AND last_check_outcome='blocked'
                                     ORDER BY CASE section WHEN 'tender' THEN 0 WHEN 'lead' THEN 1 ELSE 2 END, id""")
    items = []
    for r in rows:
        blob = (r.get('summary') or '')
        if not any(k in blob for k in ('403', '429', '验证', 'captcha', 'Cloudflare', '反爬', '受限')):
            continue
        items.append({'resource_id': r['id'], 'url': r['url'], 'title': r['title'],
                      'country': r['country'], 'note': blob[:120]})
    if limit:
        items = items[:limit]
    return items


def load_queue(args):
    if args.from_db:
        return load_from_db(args.limit or 0)
    if args.urls:
        return [{'resource_id': None, 'url': u.strip(), 'title': u.strip()}
                for u in args.urls.split(',') if u.strip()]
    path = Path(args.file)
    if not path.is_absolute():
        path = ROOT / path
    data = json.loads(path.read_text(encoding='utf-8'))
    items = data.get('items') or []
    if args.ids:
        want = {int(x) for x in args.ids.split(',') if x.strip().isdigit()}
        items = [x for x in items if x.get('resource_id') in want]
    return items



def dump_cookies(ctx, profile):
    """把过验证拿到的 cookie 取出来；浏览器被关掉时就用同一 profile 无头再开一次。"""
    try:
        cookies = ctx.cookies()
        if cookies:
            return cookies
    except Exception:  # noqa: BLE001
        pass
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p2:
            c2 = p2.chromium.launch_persistent_context(
                profile, headless=True,
                args=['--disable-blink-features=AutomationControlled'])
            cookies = c2.cookies()
            try:
                c2.close()
            except Exception:  # noqa: BLE001
                pass
            return cookies
    except Exception as exc:  # noqa: BLE001
        print(f'  (重开 profile 取 cookie 失败: {type(exc).__name__}: {exc})', flush=True)
        return []



CAPTURED = []

def capture_content(it, html, text):
    """把验证通过后的正文变成可复核的证据（指纹 + 关键词命中 + 片段）。"""
    try:
        import daily_sweep as _ds
    except Exception:  # noqa: BLE001
        return None
    item = {'resource_id': it.get('resource_id'), 'url': it.get('url'),
            'title': it.get('title'), 'country': it.get('country'),
            'status': 'readable', 'http': 200}
    _ds.annotate(item, html, text, source='人工验证通过后抓取')
    if item.get('status') != 'readable':
        return None
    CAPTURED.append(item)
    return item


def main():
    ap = argparse.ArgumentParser(description='人工过 Cloudflare / 验证码后回扫')
    ap.add_argument('--file', default='', help='challenges-YYYY-MM-DD.json')
    ap.add_argument('--export-cookies-only', action='store_true',
                    help='只把 profile 里的验证 cookie 导出来，不打开任何页面')
    ap.add_argument('--urls', default='', help='逗号分隔的临时 URL 列表')
    ap.add_argument('--ids', default='', help='只处理指定 resource id')
    ap.add_argument('--wait', type=int, default=600, help='每条最长等待秒数（默认600）')
    ap.add_argument('--profile', default=str(ROOT / '.browsers' / 'captcha-profile'))
    ap.add_argument('--keep-open', action='store_true', help='结束后不关闭浏览器')
    ap.add_argument('--limit', type=int, default=0, help='一次最多弹几个标签页（0=全部）')
    ap.add_argument('--from-db', action='store_true', help='从库里取被拦住的来源')
    args = ap.parse_args()

    if args.export_cookies_only:
        cookies = dump_cookies(None, args.profile)
        (ROOT / 'captcha-cookies.json').write_text(
            json.dumps(cookies, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'导出 {len(cookies)} 条 cookie -> captcha-cookies.json')
        return 0

    items = load_queue(args)
    if args.limit and not args.from_db:
        items = items[:args.limit]
    if not items:
        print('队列为空：没有需要人工过验证的站点。')
        return 0

    # 定时任务里环境变量常常没带上 PLAYWRIGHT_BROWSERS_PATH，这里兜底找仓库自带的
    # Chromium，否则一启动就报「playwright install」。
    import os
    if not os.environ.get('PLAYWRIGHT_BROWSERS_PATH'):
        for cand in (ROOT.parent / '.browsers', ROOT / '.browsers'):
            if cand.is_dir():
                os.environ['PLAYWRIGHT_BROWSERS_PATH'] = str(cand)
                print(f'使用本地浏览器: {cand}')
                break
    try:
        from playwright.sync_api import sync_playwright
    except Exception:  # noqa: BLE001
        print('需要 Playwright：pip install playwright && playwright install chromium')
        return 2

    Path(args.profile).mkdir(parents=True, exist_ok=True)
    print(f'待过验证 {len(items)} 条。浏览器即将弹出，请在页面里完成验证；'
          f'脚本会自动检测并继续。最长等待 {args.wait}s/条。', flush=True)

    resolved, failed, denied = [], [], []
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            args.profile, headless=False, viewport={'width': 1280, 'height': 900},
            args=['--disable-blink-features=AutomationControlled'],
            locale='zh-CN')
        pages = {}
        for it in items:
            if args.limit and len(pages) >= args.limit:
                print(f'  (本批只开 {args.limit} 个标签页，其余留在队列文件里)', flush=True)
                break
            try:
                pg = ctx.new_page()
                pg.goto(it['url'], wait_until='domcontentloaded', timeout=45000)
                pages[it['url']] = (it, pg, time.time())
                print(f"  打开 [{it.get('resource_id')}] {it['url'][:80]}", flush=True)
            except Exception as exc:  # noqa: BLE001
                print(f"  打开失败 {it['url'][:70]}: {type(exc).__name__}", flush=True)
                failed.append({**it, 'reason': f'打开失败 {type(exc).__name__}'})

        deadline = time.time() + args.wait
        while pages and time.time() < deadline:
            time.sleep(4)
            for url in list(pages):
                it, pg, _ = pages[url]
                try:
                    blocked = looks_blocked(pg)
                except Exception:  # noqa: BLE001
                    blocked = True
                if not blocked:
                    # 验证通过的这一刻就把正文留下来：不然明天又要重新过一次验证。
                    try:
                        html = pg.content()
                        text = pg.evaluate("() => document.body ? document.body.innerText : ''") or ''
                        captured = capture_content(it, html, text)
                        if not captured:
                            denied.append({**it, 'reason': '验证页已过，但正文仍是访问拒绝页或空壳页，不算通过'})
                            print(f"  ✗ [{it.get('resource_id')}] 仍是拒绝页，不算通过 {url[:60]}", flush=True)
                            try:
                                pg.close()
                            except Exception:  # noqa: BLE001
                                pass
                            pages.pop(url, None)
                            continue
                        if captured:
                            resolved.append({**it, 'final_url': pg.url,
                                             'chars': captured.get('chars'),
                                             'bhs_hits': sum(v['n'] for v in captured.get('hits', {}).values())})
                            print(f"  ✅ 已通过 [{it.get('resource_id')}] {url[:70]}"
                                  f"（正文 {captured.get('chars')} 字）", flush=True)
                            try:
                                pg.close()
                            except Exception:  # noqa: BLE001
                                pass
                            pages.pop(url, None)
                            continue
                    except Exception as exc:  # noqa: BLE001
                        print(f'  (留存正文失败: {type(exc).__name__}: {exc})', flush=True)
                    resolved.append({**it, 'final_url': pg.url})
                    print(f"  ✅ 已通过 [{it.get('resource_id')}] {url[:70]}", flush=True)
                    try:
                        pg.close()
                    except Exception:  # noqa: BLE001
                        pass
                    pages.pop(url, None)
            if pages:
                left = int(deadline - time.time())
                print(f'  等待中：剩 {len(pages)} 条，{max(left, 0)}s 后超时', flush=True)

        for url, (it, pg, _) in pages.items():
            failed.append({**it, 'reason': '超时仍未通过验证'})
            print(f"  ✗ 未通过 {url[:70]}", flush=True)
        # 把浏览器里过验证拿到的 cookie 落盘，后续无头扫描可以直接复用，
        # 不必让人每天重复点同一个验证。
        try:
            cookies = dump_cookies(ctx, args.profile)
            if cookies:
                (ROOT / 'captcha-cookies.json').write_text(
                    json.dumps(cookies, ensure_ascii=False, indent=1), encoding='utf-8')
                print(f'  已导出 {len(cookies)} 条验证 cookie -> captcha-cookies.json', flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f'  (导出验证 cookie 失败: {type(exc).__name__}: {exc})', flush=True)
        if not args.keep_open:
            try:
                ctx.close()
            except Exception:  # noqa: BLE001
                pass

    failed.extend(denied)
    out = {'resolved': resolved, 'failed': failed,
           'resolved_ids': [x['resource_id'] for x in resolved if x.get('resource_id')]}

    # 过验证的来源在平台顶部不再提示「待你过验证」
    try:
        import storage as _st
        _st.resolve_challenges([x['url'] for x in resolved if x.get('url')])
    except Exception as exc:  # noqa: BLE001
        print(f'  (回写平台状态失败: {type(exc).__name__}: {exc})')

    stamp = time.strftime('%Y-%m-%d')
    # 验证通过的页面直接进当天的 candidates，并写下内容指纹：
    # 这样它们算「今天读到了内容」，不是「无更新」。
    if CAPTURED:
        try:
            import daily_sweep as _ds
            import storage as _st
            _st.init()
            with _st.db() as con:
                for it in CAPTURED:
                    _ds.save_snapshot(con, it, stamp)
            cand_path = ROOT / f'candidates-{stamp}.json'
            payload = {'date': stamp, 'generated_at': stamp, 'scanned': 0,
                       'readable': len(CAPTURED), 'blocked': 0, 'candidates': []}
            if cand_path.exists():
                old = json.loads(cand_path.read_text(encoding='utf-8'))
                payload = old
                payload.setdefault('candidates', [])
            have = {(c.get('resource_id'), c.get('url', '')) for c in payload['candidates']}
            for it in CAPTURED:
                if (it.get('resource_id'), it.get('url', '')) in have:
                    continue
                payload['candidates'].append({
                    **it, 'fingerprint_moved': True, 'first_seen': False,
                    'reasons': [f"人工验证通过后读到正文 {it.get('chars')} 字",
                                f"BHS/旅检关键词命中 {sum(v['n'] for v in it.get('hits', {}).values())} 处"]})
            cand_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
            (ROOT / f'captcha-content-{stamp}.json').write_text(
                json.dumps({'date': stamp, 'items': CAPTURED}, ensure_ascii=False, indent=1),
                encoding='utf-8')
            print(f'  已把 {len(CAPTURED)} 条验证后正文并入 candidates-{stamp}.json', flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f'  (并入 candidates 失败: {type(exc).__name__}: {exc})', flush=True)

    note = [f'人工验证结果 {stamp}：通过 {len(resolved)} 条，未通过 {len(failed)} 条。']
    for x in resolved:
        note.append(f"  ✅ [{x.get('country') or '—'}] {x.get('title') or x['url']}")
    for x in failed:
        note.append(f"  ✗ [{x.get('country') or '—'}] {x.get('title') or x['url']} — {x.get('reason')}")
    (ROOT / f'captcha-notice-{stamp}.txt').write_text('\n'.join(note), encoding='utf-8')
    path = ROOT / f"captcha-resolved-{time.strftime('%Y-%m-%d')}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')

    print(f"\n通过 {len(resolved)} 条，未通过 {len(failed)} 条 -> {path.name}")
    if out['resolved_ids']:
        ids = ','.join(str(i) for i in out['resolved_ids'])
        print(f'回扫通过验证的来源：python daily_sweep.py --ids {ids} --no-browser')
    if failed:
        print('未通过的站点保持「受限」状态，明日重试；不要当作无更新，也不要直接删。')
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())
