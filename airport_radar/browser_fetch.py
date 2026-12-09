"""Optional browser-rendering fallback for the daily coverage sweep.

The core sweep is stdlib-only on purpose. Some sources still cannot be read with
a plain HTTP request:

* the page is a JavaScript shell and the body text only appears after scripts run,
* the site answers 403/429/503 to a bare ``urllib`` request but serves a real
  browser normally,
* the URL points straight at a tender PDF.

This module re-reads only those sources with a real Chromium (Playwright), which
is the same mechanism the standalone Pteris scanner uses. It is imported lazily:
if Playwright or the browser runtime is missing, the sweep simply reports the
source as blocked exactly as before.

Interactive (manual) retry: ``render_urls(..., headed=True, wait_ms=...)`` shows a
visible window so a person can pass a CAPTCHA -- equivalent to the scanner's
"Interactive retry", but driven from the command line.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
from pathlib import Path

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')

ROOT = Path(__file__).resolve().parent
LOCAL_BROWSERS = ROOT.parent / '.browsers'

BLOCK_MARKERS = (
    'captcha', 'recaptcha', 'hcaptcha', 'cf-challenge', 'just a moment',
    'access denied', 'enable javascript', 'verify you are human',
    'unusual traffic', 'request blocked', 'incapsula', 'perimeterx', 'datadome',
    '请开启javascript', '访问受限',
)

# Resource types we never need in order to read text.
SKIP_TYPES = {'image', 'media', 'font', 'stylesheet'}


def browsers_path() -> str | None:
    """Where the Chromium build lives. Env var wins, then the repo-local copy."""
    env = os.environ.get('PLAYWRIGHT_BROWSERS_PATH')
    if env and Path(env).exists():
        return env
    if LOCAL_BROWSERS.exists():
        return str(LOCAL_BROWSERS)
    default = Path.home() / 'AppData' / 'Local' / 'ms-playwright'
    if default.exists():
        return str(default)
    return None


def available() -> tuple[bool, str]:
    try:
        import playwright.async_api  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        return False, f'playwright 不可用({type(exc).__name__})'
    path = browsers_path()
    if path is None:
        return False, '未找到 Chromium 运行时'
    return True, path


def clean_text(html: str) -> str:
    """Same normalisation as daily_sweep.clean_text so fingerprints stay comparable."""
    html = re.sub(r'(?is)<(script|style|noscript|svg|head)[^>]*>.*?</\1>', ' ', html)
    text = re.sub(r'(?s)<[^>]+>', ' ', html)
    text = (text.replace('&nbsp;', ' ').replace('&amp;', '&')
                .replace('&quot;', '"').replace('&#39;', "'"))
    return re.sub(r'\s+', ' ', text).strip()


def pdf_text(raw: bytes) -> str:
    try:
        import fitz  # PyMuPDF
    except Exception:  # noqa: BLE001
        return ''
    try:
        with fitz.open(stream=raw, filetype='pdf') as doc:
            return '\n'.join(page.get_text() for page in doc)
    except Exception:  # noqa: BLE001
        return ''


async def _render_all(urls, concurrency=4, timeout_ms=25000, settle_ms=1200,
                      headed=False, wait_ms=0, on_result=None):
    from playwright.async_api import async_playwright

    out: dict[str, dict] = {}
    path = browsers_path()
    if path:
        os.environ['PLAYWRIGHT_BROWSERS_PATH'] = path

    async with async_playwright() as p:
        # 首选人工验证用过的固定 profile：里面存着 cf_clearance，
        # 同一批站点不必每天再让人点一次验证。
        profile = Path(__file__).resolve().parent / '.browsers' / 'captcha-profile'
        browser = None
        if profile.is_dir():
            try:
                context = await p.chromium.launch_persistent_context(
                    str(profile), headless=not headed,
                    args=['--disable-blink-features=AutomationControlled',
                          '--disable-dev-shm-usage'],
                    user_agent=UA, viewport={'width': 1440, 'height': 1000},
                    locale='en-US', ignore_https_errors=True)
                print('  使用人工验证 profile 读取受限来源', flush=True)
            except Exception as exc:  # noqa: BLE001
                print(f'  (固定 profile 不可用，回退到干净会话: {type(exc).__name__}: {exc})', flush=True)
                context = None
        else:
            context = None
        if context is None:
            browser = await p.chromium.launch(
                headless=not headed,
                args=['--disable-blink-features=AutomationControlled',
                      '--disable-dev-shm-usage'])
            context = await browser.new_context(
                user_agent=UA, viewport={'width': 1440, 'height': 1000},
                locale='en-US', ignore_https_errors=True)

        async def _route(route):
            try:
                if route.request.resource_type in SKIP_TYPES:
                    await route.abort()
                else:
                    await route.continue_()
            except Exception:  # noqa: BLE001
                pass

        await context.route('**/*', _route)
        sem = asyncio.Semaphore(1 if headed or wait_ms else concurrency)

        async def one(url: str):
            async with sem:
                page = await context.new_page()
                item = {'url': url, 'ok': False, 'html': '', 'text': '',
                        'http': None, 'final_url': url, 'note': '', 'pdf': None}
                try:
                    resp = await page.goto(url, timeout=timeout_ms,
                                           wait_until='domcontentloaded')
                    if resp is not None:
                        item['http'] = resp.status
                        item['final_url'] = page.url
                        ctype = (resp.headers.get('content-type') or '').lower()
                        if 'pdf' in ctype:
                            doc = await context.request.get(url, timeout=timeout_ms)
                            item['pdf'] = await doc.body()
                            item['text'] = pdf_text(item['pdf'])
                            item['ok'] = bool(item['text'].strip())
                            item['note'] = 'PDF' if item['ok'] else 'PDF无可抽取文本'
                            out[url] = item
                            if on_result:
                                on_result(item)
                            return item
                    if wait_ms:
                        # Manual verification: poll instead of sleeping a fixed time,
                        # so the run moves on as soon as the person finishes.
                        waited = 0
                        while waited < wait_ms:
                            await page.wait_for_timeout(1500)
                            waited += 1500
                            try:
                                probe = await page.evaluate(
                                    "document.body ? document.body.innerText : ''")
                            except Exception:  # noqa: BLE001
                                probe = ''
                            probe = re.sub(r'\s+', ' ', probe or '')
                            if len(probe) > 400 and not any(
                                    m in probe.lower() for m in BLOCK_MARKERS):
                                break
                    else:
                        await page.wait_for_timeout(settle_ms)
                        try:
                            await page.wait_for_load_state('networkidle', timeout=4000)
                        except Exception:  # noqa: BLE001
                            pass
                    html = await page.content()
                    item['html'] = html
                    text = clean_text(html)
                    item['text'] = text
                    # A rendered page that carries real body text is readable even if
                    # it still mentions "captcha" somewhere in a form label.
                    short = len(text) < 400
                    marker = len(text) < 1500 and any(m in text.lower()
                                                      for m in BLOCK_MARKERS)
                    item['ok'] = bool(text) and not short and not marker
                    if short:
                        item['note'] = f'渲染后可读正文仍过短({len(text)}字)'
                    elif marker:
                        item['note'] = '渲染后仍为验证码/反爬页'
                except Exception as exc:  # noqa: BLE001
                    item['note'] = f'{type(exc).__name__}: {str(exc)[:110]}'
                finally:
                    try:
                        await page.close()
                    except Exception:  # noqa: BLE001
                        pass
                out[url] = item
                if on_result:
                    on_result(item)
                return item

        await asyncio.gather(*(one(u) for u in urls))
        try:
            if browser is not None:
                await browser.close()
            else:
                await context.close()
        except Exception:  # noqa: BLE001
            pass
    return out


def render_urls(urls, concurrency=4, timeout=25, settle=1200, headed=False,
                wait_ms=0, on_result=None) -> dict[str, dict]:
    """Render each URL in Chromium. Returns {url: result-dict}."""
    urls = [u for u in dict.fromkeys(urls) if u]
    if not urls:
        return {}
    ok, detail = available()
    if not ok:
        raise RuntimeError(detail)
    return asyncio.run(_render_all(urls, concurrency=concurrency,
                                   timeout_ms=int(timeout * 1000),
                                   settle_ms=settle, headed=headed,
                                   wait_ms=wait_ms, on_result=on_result))


if __name__ == '__main__':
    import sys
    for u in sys.argv[1:]:
        r = render_urls([u])[u]
        print(u, '->', r['ok'], r['http'], len(r['text']), r['note'])
