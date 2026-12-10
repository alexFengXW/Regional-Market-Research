#!/usr/bin/env python3
"""把被 Cloudflare / 验证码拦住的来源交给人工过验证，过了就当场抓内容。

日更里 403 不等于「没更新」，也不等于死链——多数是 Cloudflare 挑战页。这个
脚本用**一个标签页串行**打开队列里的站点：一次只挑战一个域名，避免同域多个
标签并发把 Cloudflare 的速率限制打满（那会导致「点完验证又弹一次」的循环）。
你在页面里点完验证，脚本检测到正文回来就立即把文本和 HTML 存下来，之后再
喂给 daily_sweep.py --ids 回扫。

用法：
    python captcha_open.py --file challenges-2026-12-10.json
    python captcha_open.py --file challenges-2026-12-10.json --wait 240
    python captcha_open.py --urls https://a.example,https://b.example
    python captcha_open.py --ids 139,140 --channel chrome

为什么要串行 + 立即抓取：
1. 同域多个标签同时挑战，会触发 Cloudflare 的 rate control（cf_chl_rc_ni），
   表现就是「点过验证，刷新后又弹」；
2. cf_clearance 按 IP + UA 绑定，拿到后必须用同一个上下文立即请求，隔太久或
   换 headless 再请求都会被重新挑战；
3. 所以这里一次只开一个页面，通过后立刻落盘，再导航到下一个 URL（同标签复用
   cookie）。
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
                  'verify you are not a bot', '正在验证', 'enable javascript and cookies',
                  'cf-challenge', 'challenge-platform', '请完成安全验证', '人机验证',
                  'unusual traffic', 'needs to review the security of your connection',
                  '正在进行安全验证', '验证您不是自动程序', '本网站使用安全服务')
HARD_BLOCK_BODY = ('you have been blocked', 'sorry, you have been blocked',
                   'why have i been blocked', 'error 1020', 'access denied')


def page_state(page):
    """返回 (state, detail)：challenge / blocked / ok / closed。"""
    try:
        title = (page.title() or '')
    except Exception:  # noqa: BLE001
        # 挑战页 JS 抢占渲染线程时 title() 会超时抛错，这**不等于**页面被关掉；
        # 以前一律当 closed，导致明明还活着却判「未通过」。
        return ('closed', 'page closed') if page.is_closed() else ('busy', 'title 超时')
    low_title = title.lower()
    try:
        body = page.inner_text('body')[:6000]
    except Exception:  # noqa: BLE001
        return ('closed', 'page closed') if page.is_closed() else ('busy', 'body 读不到')
    low_body = body.lower()
    if any(k in low_body for k in HARD_BLOCK_BODY):
        return 'blocked', 'IP 级拦截（%s）' % body[:120].replace('\n', ' ')
    if any(k in low_title for k in CHALLENGE_TITLE) or any(k in low_body for k in CHALLENGE_BODY):
        return 'challenge', title[:60]
    if len(body.strip()) < 200:
        return 'challenge', '正文过短'
    return 'ok', title[:60]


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
    ap = argparse.ArgumentParser(description='人工过 Cloudflare / 验证码后回扫（单标签串行）')
    ap.add_argument('--file', default='', help='challenges-YYYY-MM-DD.json')
    ap.add_argument('--urls', default='', help='逗号分隔的临时 URL 列表')
    ap.add_argument('--ids', default='', help='只处理指定 resource id')
    ap.add_argument('--wait', type=int, default=300, help='每条最长等待秒数（默认300）')
    ap.add_argument('--pause', type=int, default=10, help='同域两次请求的最小间隔秒数')
    ap.add_argument('--profile', default=str(ROOT / '.browsers' / 'captcha-profile'))
    ap.add_argument('--channel', default='', help='留空用 Playwright 自带 Chromium；填 chrome 用系统 Chrome')
    ap.add_argument('--keep-open', action='store_true', help='结束后不关闭浏览器')
    ap.add_argument('--no-dump', action='store_true', help='只标记通过，不落盘页面正文')
    ap.add_argument('--no-reload', action='store_true', help='不自动重载挑战页（排障用）')
    ap.add_argument('--dom-poll', action='store_true', help='非 Cloudflare 站点（图形验证码/登录后跳转）：通过读正文判断是否放行，而不是等 cf_clearance')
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
    print(f'待过验证 {len(items)} 条，单标签串行。浏览器即将弹出，请在当前页面完成验证；'
          f'每条最多等 {args.wait}s。', flush=True)

    resolved, failed, dumped = [], [], {}
    with sync_playwright() as p:
        kwargs = {'headless': False, 'viewport': {'width': 1280, 'height': 900},
                  # --test-type 只是屏蔽「不受支持的命令行标记」提示条：
                  # 那条提示本身也是自动化指纹，留着更容易被 Cloudflare 判死。
                  'args': ['--disable-blink-features=AutomationControlled',
                           '--test-type',
                           '--window-position=80,40', '--window-size=1280,900'],
                  'locale': 'zh-CN'}
        if args.channel:
            kwargs['channel'] = args.channel
        ctx = p.chromium.launch_persistent_context(args.profile, **kwargs)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        def fresh():
            """浏览器被关掉（用户误关 / 崩溃）时重新拉起，别让剩下的站点全废。"""
            nonlocal ctx, page
            try:
                if page and not page.is_closed():
                    return
            except Exception:  # noqa: BLE001
                pass
            try:
                ctx.close()
            except Exception:  # noqa: BLE001
                pass
            ctx = p.chromium.launch_persistent_context(args.profile, **kwargs)
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            print('  ⚠ 浏览器已关闭，重新拉起一个窗口', flush=True)

        last_host, last_at = '', 0.0
        for idx, it in enumerate(items, 1):
            url = it['url']
            host = url.split('/')[2] if '://' in url else url
            if host == last_host and args.pause:
                gap = args.pause - (time.time() - last_at)
                if gap > 0:
                    time.sleep(gap)
            fresh()
            try:
                page.goto(url, wait_until='domcontentloaded', timeout=45000)
            except Exception as exc:  # noqa: BLE001
                if 'TargetClosed' in type(exc).__name__:
                    fresh()
                    try:
                        page.goto(url, wait_until='domcontentloaded', timeout=45000)
                    except Exception as exc2:  # noqa: BLE001
                        print(f"[{idx}/{len(items)}] 打不开 {url[:70]}：{type(exc2).__name__}", flush=True)
                        failed.append({**it, 'reason': f'打开失败 {type(exc2).__name__}'})
                        last_host, last_at = host, time.time()
                        continue
                else:
                    print(f"[{idx}/{len(items)}] 打不开 {url[:70]}：{type(exc).__name__}", flush=True)
                    failed.append({**it, 'reason': f'打开失败 {type(exc).__name__}'})
                    last_host, last_at = host, time.time()
                    continue
            try:
                page.bring_to_front()
            except Exception:  # noqa: BLE001
                pass
            print(f"[{idx}/{len(items)}] 打开 {url[:80]}", flush=True)

            deadline = time.time() + args.wait
            state, detail = 'challenge', ''
            started = time.time()
            reloads = 0
            # 挑战期间**不要**去读 DOM：在 Cloudflare 挑战页上调 title()/inner_text()
            # 会把 CDP 会话拖死（表现为 is_closed()=True），窗口其实还开着。
            # 这里只被动等 cookie：cf_clearance 出现即视为放行，再做一次正文确认。
            last_state = ''
            state, detail = 'challenge', ''
            while time.time() < deadline:
                time.sleep(3)
                try:
                    if page.is_closed():
                        state, detail = 'closed', 'page closed'
                        break
                    names = {c['name'] for c in ctx.cookies(url)}
                except Exception:  # noqa: BLE001
                    state, detail = 'closed', 'context closed'
                    break
                if 'cf_clearance' in names:
                    state, detail = 'cookie', 'cf_clearance 已下发'
                elif args.dom_poll:
                    # 图形验证码 / 登录后跳转这类站点没有 cf_clearance，只能看正文：
                    # 一旦题干和验证框消失、正文够长，就当人已经点过去了。
                    probe, info = page_state(page)
                    if probe == 'ok':
                        state, detail = 'ok', info
                    elif probe == 'blocked':
                        state, detail = 'blocked', info
                    else:
                        state, detail = 'challenge', '等待人工验证（%s）' % info
                else:
                    state, detail = 'challenge', '等待人工验证'
                if state != last_state:
                    print(f"    · {int(time.time()-started)}s {state} {detail}", flush=True)
                    last_state = state
                if state == 'ok':
                    break
                if state == 'cookie':
                    break
            if state == 'cookie':
                # clearance 下来了，但当前文档还停在挑战页：必须重新导航一次，
                # 新请求才会带上 cookie 直接放行。
                time.sleep(2)
                try:
                    page.goto(url, wait_until='domcontentloaded', timeout=45000)
                    time.sleep(2)
                except Exception:  # noqa: BLE001
                    pass
                state, detail = page_state(page)
                print(f"    · 重放后 {state} {detail}", flush=True)
                # Cloudflare 有时已写入 cf_clearance 但页面停在挑战页，需要一次
                # 新的导航才会带 cookie 重放；只补一次，避免把速率限制打满。
                if (not args.no_reload) and reloads < 1 and time.time() - started > 25:
                    reloads += 1
                    try:
                        page.reload(wait_until='domcontentloaded', timeout=30000)
                        print('  ↻ 挑战页停留较久，已重载一次（带上 clearance 重放）', flush=True)
                    except Exception:  # noqa: BLE001
                        pass
            last_host, last_at = host, time.time()

            if state == 'ok':
                try:
                    text = page.inner_text('body')
                except Exception:  # noqa: BLE001
                    text = ''
                resolved.append({**it, 'final_url': page.url, 'chars': len(text)})
                print(f"  ✅ 通过 {host}（{len(text)} 字）", flush=True)
                if not args.no_dump:
                    try:
                        html = page.content()
                    except Exception:  # noqa: BLE001
                        html = ''
                    dumped[url] = {'resource_id': it.get('resource_id'), 'country': it.get('country'),
                                   'title': (page.title() or '')[:200], 'text': text[:200000],
                                   'html': html[:400000]}
            elif state == 'blocked':
                print(f"  ⛔ 硬拦截 {host}：{detail}", flush=True)
                failed.append({**it, 'reason': f'IP 级拦截：{detail}'})
            else:
                print(f"  ✗ 未通过 {host}（仍在验证页）", flush=True)
                failed.append({**it, 'reason': '超时仍未通过验证'})

        if not args.keep_open:
            try:
                ctx.close()
            except Exception:  # noqa: BLE001
                pass

    day = time.strftime('%Y-%m-%d')
    out = {'resolved': resolved, 'failed': failed,
           'resolved_ids': [x['resource_id'] for x in resolved if x.get('resource_id')]}
    path = ROOT / f"captcha-resolved-{day}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')

    if dumped:
        dpath = ROOT / f"captcha-dump-{day}.json"
        dpath.write_text(json.dumps(dumped, ensure_ascii=False), encoding='utf-8')
        print(f"已保存 {len(dumped)} 个页面的正文 -> {dpath.name}")

    print(f"\n通过 {len(resolved)} 条，未通过 {len(failed)} 条 -> {path.name}")
    if out['resolved_ids']:
        ids = ','.join(str(i) for i in out['resolved_ids'])
        print(f'回扫通过验证的来源：python daily_sweep.py --ids {ids} --no-browser')
    if failed:
        print('未通过的站点保持「受限」状态；若提示 IP 级拦截，别再点验证，换网络或走官方渠道。')
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())
