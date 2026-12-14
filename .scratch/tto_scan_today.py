"""用已登录会话抓 TendersOnTime 12 国 airport / aviation 分类页（只读）。

    python tto_scan.py --out ../.scratch/tto-scan-1211.json
"""
import argparse, json, re, time
from pathlib import Path

PROFILE = Path(__file__).resolve().parent.parent / '.scratch' / 'tot-chrome-profile'

COUNTRIES = [
    ('syria', '叙利亚'), ('lebanon', '黎巴嫩'), ('cyprus', '塞浦路斯'), ('iraq', '伊拉克'),
    ('jordan', '约旦'), ('kuwait', '科威特'), ('saudi-arabia', '沙特阿拉伯'), ('bahrain', '巴林'),
    ('qatar', '卡塔尔'), ('uae', '阿联酋'), ('oman', '阿曼'), ('yemen', '也门'),
]
CATS = ['airport-tenders', 'aviation-tenders']

HIT_WORDS = ('baggage', 'bhs', 'hbs', 'conveyor', 'carousel', 'reclaim', 'check-in', 'check in',
             'screening', 'scanner', 'x-ray', 'xray', 'explosive', 'detection', 'ct scan',
             'security equipment', 'metal detector', 'body scanner', 'hold baggage',
             'أمتعة', 'حقيبة', 'مناولة', 'فحص', 'أجهزة')
DROP_WORDS = ('lost baggage', 'luggage tag', 'trolley', 'cart rental', 'kiosk', 'food truck',
              'flower', 'flower shop', 'car park', 'parking', 'advertising', 'billboard', 'shop rental')

JS = ("els=>els.map(e=>{const a=e.querySelector('a[href]');"
      "return {text:e.innerText.replace(/\\s+/g,' ').slice(0,400), href:a?a.getAttribute('href'):''}})")


def parse(text):
    t = re.sub(r'\s+', ' ', text).strip()
    ref = (re.search(r'TOT Reference No\.?:\s*(\d+)', t) or [None, ''])[1] if re.search(r'TOT Reference No\.?:\s*(\d+)', t) else ''
    dl = (re.search(r'Deadline:\s*([0-9]{1,2} [A-Za-z]{3} [0-9]{4})', t) or [None, ''])[1] if re.search(r'Deadline:', t) else ''
    title = re.split(r'\s*Deadline:', t)[0]
    title = re.sub(r'\s*TOT Reference No\..*$', '', title).strip()
    return {'title': title, 'deadline': dl, 'ref': ref}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='../.scratch/tto-scan.json')
    ap.add_argument('--pause', type=float, default=2.0)
    args = ap.parse_args()
    from playwright.sync_api import sync_playwright

    rows, errors = [], []
    with sync_playwright() as p:
        def launch():
            ctx = p.chromium.launch_persistent_context(
                str(PROFILE), headless=False, channel='chrome',
                ignore_default_args=['--enable-automation'],
                args=['--disable-blink-features=AutomationControlled'],
                viewport={'width': 1400, 'height': 900})
            ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined});")
            return ctx
        ctx = launch()
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        for slug, zh in COUNTRIES:
            for cat in CATS:
                url = f'https://www.tendersontime.com/{slug}-tenders/{cat}/'
                for attempt in (1, 2):
                    try:
                        pg.goto(url, wait_until='domcontentloaded', timeout=45000)
                        pg.wait_for_timeout(int(args.pause * 1000))
                        break
                    except Exception as e:
                        errors.append({'url': url, 'err': f'{type(e).__name__}'})
                        if attempt == 2:
                            try:
                                ctx.close()
                            except Exception:
                                pass
                            ctx = launch()
                            pg = ctx.pages[0] if ctx.pages else ctx.new_page()
                        else:
                            try:
                                ctx.close()
                            except Exception:
                                pass
                            ctx = launch()
                            pg = ctx.pages[0] if ctx.pages else ctx.new_page()
                title = ''
                try:
                    title = pg.title() or ''
                except Exception:
                    pass
                if '请稍候' in title or 'Just a moment' in title:
                    errors.append({'url': url, 'err': 'cloudflare'})
                    print(f'! {zh} {cat} CF 拦截')
                    continue
                items = []
                try:
                    items = pg.eval_on_selector_all('.listingbox', JS)
                except Exception as e:
                    errors.append({'url': url, 'err': f'read:{type(e).__name__}'})
                for it in items:
                    d = parse(it['text'])
                    if not d['ref']:
                        continue
                    d.update(country=zh, country_slug=slug, cat=cat, href=it['href'], url=url)
                    rows.append(d)
                print(f'  {zh:5} {cat:15} {len(items):2d} 条 累计 {len(rows)}')
        try:
            ctx.close()
        except Exception:
            pass

    uniq, seen = [], set()
    for r in rows:
        if r['ref'] in seen:
            continue
        seen.add(r['ref'])
        low = r['title'].lower()
        r['hit'] = any(w in low for w in HIT_WORDS) and not any(w in low for w in DROP_WORDS)
        uniq.append(r)

    hits = [r for r in uniq if r['hit']]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({'rows': uniq, 'hits': hits, 'errors': errors}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'\n去重 {len(uniq)} 条；标题命中 BHS/旅检 {len(hits)} 条；错误 {len(errors)} -> {out}')
    for h in hits:
        print(f"  [{h['country']}] {h['title'][:78]} | {h['deadline']} | {h['ref']}")


if __name__ == '__main__':
    raise SystemExit(main())
