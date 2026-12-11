"""【已证实无效，仅留档】TendersOnTime 的 /{keyword}-tenders/ 是 SEO 壳页：
任何 slug（baggage-handling-system、airport-security...）都返回同一批「最新条目」，
不做关键词过滤，也不能当检索用。真正的 12 国抓取请用 tto_scan.py。

用已登录的 TendersOnTime 会话按关键词抓招标列表（只读，不改库）。

前置：tto_session.py 登录成功，profile 在 .browsers/tto-profile2。
用法：
    python tto_harvest.py --max-pages 5 --out ../.scratch/tto-2026-12-11.json
"""
import argparse
import json
import re
import time
from pathlib import Path
from urllib.parse import quote

PROFILE = Path(__file__).resolve().parent.parent / '.browsers' / 'tto-profile2'

# 12 国在站内用的国家名（列表项里出现的英文写法）
ME12 = {
    'syria': '叙利亚', 'lebanon': '黎巴嫩', 'cyprus': '塞浦路斯', 'iraq': '伊拉克',
    'jordan': '约旦', 'kuwait': '科威特', 'saudi arabia': '沙特阿拉伯', 'bahrain': '巴林',
    'qatar': '卡塔尔', 'united arab emirates': '阿联酋', 'uae': '阿联酋', 'oman': '阿曼',
    'yemen': '也门',
}

KEYWORDS = [
    'baggage handling system', 'baggage handling', 'baggage conveyor', 'baggage carousel',
    'baggage reclaim', 'hold baggage screening', 'check-in system',
    'security scanner', 'x-ray scanner', 'explosive detection', 'ct scanner',
    'passenger screening', 'security screening equipment',
]

# 命中判据：标题里出现这些词才算 BHS / 旅检相关
HIT_WORDS = (
    'baggage', 'bhs', 'hbs', 'conveyor', 'carousel', 'reclaim', 'check-in', 'check in',
    'screening', 'scanner', 'x-ray', 'xray', 'explosive', 'detection', 'ct scan',
    'security equipment', 'metal detector', 'body scanner', 'hold baggage',
)
# 反向词：这些标题即使带 baggage/airport 也不是我们要的
DROP_WORDS = ('lost baggage', 'baggage claim counter', 'luggage tag', 'trolley', 'cart rental')


def slug(kw):
    return re.sub(r'[^a-z0-9]+', '-', kw.lower()).strip('-')


def parse_item(text):
    """把 .listingbox 的整段文字拆成 title / deadline / country / ref。"""
    t = re.sub(r'\s+', ' ', text).strip()
    ref = ''
    m = re.search(r'TOT Reference No\.?:\s*(\d+)', t)
    if m:
        ref = m.group(1)
    dl = ''
    m = re.search(r'Deadline:\s*([0-9]{1,2} [A-Za-z]{3} [0-9]{4})', t)
    if m:
        dl = m.group(1)
    country = ''
    low = t.lower()
    for en, zh in ME12.items():
        if en in low:
            country = zh
            break
    title = re.split(r'\s*Deadline:', t)[0]
    title = re.sub(r'\s*TOT Reference No\..*$', '', title).strip()
    return {'title': title, 'deadline': dl, 'country': country, 'ref': ref}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='../.scratch/tto-harvest.json')
    ap.add_argument('--max-pages', type=int, default=5)
    ap.add_argument('--pause', type=float, default=2.5)
    ap.add_argument('--keywords', default='', help='逗号分隔，覆盖默认词表')
    ap.add_argument('--headless', action='store_true')
    args = ap.parse_args()

    kws = [k.strip() for k in args.keywords.split(',') if k.strip()] or KEYWORDS

    from playwright.sync_api import sync_playwright

    seen, kept, allrows = {}, [], []
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(PROFILE), headless=args.headless, channel='chrome',
            ignore_default_args=['--enable-automation'],
            args=['--disable-blink-features=AutomationControlled'],
            viewport={'width': 1400, 'height': 900})
        ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined});")
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        JS = ("els=>els.map(e=>{const a=e.querySelector('a[href]');"
              "return {text:e.innerText.replace(/\\s+/g,' ').slice(0,400),"
              "href:a?a.getAttribute('href'):''}})")

        for kw in kws:
            url = f'https://www.tendersontime.com/{slug(kw)}-tenders/'
            for page_no in range(1, args.max_pages + 1):
                try:
                    pg.goto(url, wait_until='domcontentloaded', timeout=45000)
                except Exception as e:
                    print(f'! {kw} p{page_no} 打不开 {type(e).__name__}')
                    break
                pg.wait_for_timeout(int(args.pause * 1000))
                if 'Just a moment' in (pg.title() or '') or '请稍候' in (pg.title() or ''):
                    print(f'! {kw} p{page_no} 被 CF 拦住，跳过')
                    break
                rows = pg.eval_on_selector_all('.listingbox', JS)
                if not rows:
                    print(f'  {kw} p{page_no} 无条目（到底）')
                    break
                for r in rows:
                    it = parse_item(r['text'])
                    if not it['ref'] or it['ref'] in seen:
                        continue
                    it['keyword'] = kw
                    it['href'] = r['href']
                    seen[it['ref']] = it
                    allrows.append(it)
                    low = it['title'].lower()
                    if any(w in low for w in HIT_WORDS) and not any(w in low for w in DROP_WORDS):
                        kept.append(it)
                print(f'  {kw} p{page_no}: {len(rows)} 条，累计 {len(allrows)}，命中 {len(kept)}')
                # 翻页
                nxt = pg.query_selector('a:has-text("Next")')
                if not nxt:
                    break
                try:
                    with pg.expect_navigation(timeout=30000):
                        nxt.click()
                    pg.wait_for_timeout(int(args.pause * 1000))
                except Exception:
                    print(f'  {kw} p{page_no} 翻页失败，停')
                    break
                if page_no == args.max_pages:
                    break
        ctx.close()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({'keywords': kws, 'rows': allrows, 'hits': kept},
                              ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'\n共 {len(allrows)} 条去重条目，BHS/旅检命中 {len(kept)} 条 -> {out}')
    for it in kept:
        flag = it['country'] or '非12国'
        print(f"  [{flag}] {it['title'][:70]} | {it['deadline']} | {it['ref']}")


if __name__ == '__main__':
    raise SystemExit(main())
