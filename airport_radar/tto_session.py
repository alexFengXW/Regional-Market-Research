"""TendersOnTime 登录会话：打开有头浏览器，由人登录，登录态留在独立 profile 里。

用法：
    python tto_session.py --wait 900            # 弹窗，等人登录（默认 15 分钟）
    python tto_session.py --check               # 只检查 profile 里是否已登录
登录成功后写 .browsers/tto-state.json（storage_state），供 tto_harvest.py 复用。
"""
import argparse
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROFILE = ROOT.parent / '.browsers' / 'tto-profile'
STATE = ROOT.parent / '.browsers' / 'tto-state.json'
HOME = 'https://www.tendersontime.com/'

LOGIN_HINTS = ('logout', 'log out', 'sign out', 'my account', 'dashboard', '成员', '退出')


def is_logged_in(page):
    try:
        text = (page.inner_text('body') or '').lower()
    except Exception:
        return False
    return any(h in text for h in LOGIN_HINTS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--wait', type=int, default=900, help='等人登录的最长秒数')
    ap.add_argument('--check', action='store_true', help='只检查已保存的登录态')
    ap.add_argument('--channel', default='chrome')
    ap.add_argument('--keep-open', action='store_true')
    ap.add_argument('--profile-dir', default='', help='换一个干净的 profile 目录')
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    profile = Path(args.profile_dir) if args.profile_dir else PROFILE
    profile.mkdir(parents=True, exist_ok=True)
    STATE.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        kwargs = {'headless': False, 'viewport': {'width': 1400, 'height': 900},
                  'ignore_default_args': ['--enable-automation'],
                  'args': ['--disable-blink-features=AutomationControlled', '--start-maximized']}
        if args.channel:
            kwargs['channel'] = args.channel
        ctx = p.chromium.launch_persistent_context(str(profile), **kwargs)
        ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined});")
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(HOME, wait_until='domcontentloaded', timeout=60000)

        if args.check:
            ok = is_logged_in(page)
            print(json.dumps({'logged_in': ok, 'url': page.url}, ensure_ascii=False))
            ctx.close()
            return 0 if ok else 1

        print(f'浏览器已打开 TendersOnTime。请在窗口里登录，最长等 {args.wait} 秒。', flush=True)
        deadline = time.time() + args.wait
        ok = False
        while time.time() < deadline:
            page.wait_for_timeout(4000)
            try:
                pages = [x for x in ctx.pages if 'tendersontime' in x.url]
            except Exception:
                pages = []
            for x in pages:
                if is_logged_in(x):
                    page = x
                    ok = True
                    break
            if ok:
                break
            left = int(deadline - time.time())
            try:
                title = (page.title() or '')[:40]
            except Exception:
                title = '?'
            print(f'  等待登录… 剩余 {left}s | 标题 {title} | {page.url[:60]}', flush=True)

        if not ok:
            print('未检测到登录态，profile 已保留，可稍后重跑。', flush=True)
            if not args.keep_open:
                ctx.close()
            return 1

        ctx.storage_state(path=str(STATE))
        print(f'✅ 已登录：{page.url}', flush=True)
        print(f'登录态已保存 -> {STATE}', flush=True)
        if not args.keep_open:
            ctx.close()
        else:
            print('浏览器保持打开，按 Ctrl+C 结束。', flush=True)
            while True:
                time.sleep(30)
        return 0


if __name__ == '__main__':
    raise SystemExit(main())
