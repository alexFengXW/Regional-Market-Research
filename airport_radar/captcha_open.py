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
                   'you have been blocked', 'ray id', 'access denied', 'sorry, you have been blocked',
                  'enable javascript and cookies', 'cf-challenge', 'challenge-platform',
                  '请完成安全验证', '人机验证', 'unusual traffic')


def looks_blocked(page):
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
    if len(body) < 400:
        return True
    return any(k in body for k in CHALLENGE_BODY)


def load_queue(args):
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


def main():
    ap = argparse.ArgumentParser(description='人工过 Cloudflare / 验证码后回扫')
    ap.add_argument('--file', default='', help='challenges-YYYY-MM-DD.json')
    ap.add_argument('--urls', default='', help='逗号分隔的临时 URL 列表')
    ap.add_argument('--ids', default='', help='只处理指定 resource id')
    ap.add_argument('--wait', type=int, default=600, help='每条最长等待秒数（默认600）')
    ap.add_argument('--profile', default=str(ROOT / '.browsers' / 'captcha-profile'))
    ap.add_argument('--keep-open', action='store_true', help='结束后不关闭浏览器')
    args = ap.parse_args()

    items = load_queue(args)
    if not items:
        print('队列为空：没有需要人工过验证的站点。')
        return 0

    try:
        from playwright.sync_api import sync_playwright
    except Exception:  # noqa: BLE001
        print('需要 Playwright：pip install playwright && playwright install chromium')
        return 2

    Path(args.profile).mkdir(parents=True, exist_ok=True)
    print(f'待过验证 {len(items)} 条。浏览器即将弹出，请在页面里完成验证；'
          f'脚本会自动检测并继续。最长等待 {args.wait}s/条。', flush=True)

    resolved, failed = [], []
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            args.profile, headless=False, viewport={'width': 1280, 'height': 900},
            args=['--disable-blink-features=AutomationControlled'],
            locale='zh-CN')
        pages = {}
        for it in items:
            try:
                pg = ctx.new_page()
                try:
                    pg.bring_to_front()
                except Exception:  # noqa: BLE001
                    pass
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
        if not args.keep_open:
            try:
                ctx.close()
            except Exception:  # noqa: BLE001
                pass

    out = {'resolved': resolved, 'failed': failed,
           'resolved_ids': [x['resource_id'] for x in resolved if x.get('resource_id')]}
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
