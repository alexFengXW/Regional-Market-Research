#!/usr/bin/env python3
"""付费抓取通道适配器：把 TendersOnTime 这类 Cloudflare 站点交给商业 API 代抓。

为什么需要它：本地网络（机房 ASN / 移动热点）已被目标站限流（cf_chl_rc_ni），
免费中转（AllOrigins / CodeTabs / CorsProxy）实测 500/521/403 全部失败。
商业 API 自带住宅 IP 池 + 验证码解算，我们只发一个 HTTP 请求收 HTML。

用法：
    # 1) 先花 1 个请求验证通道能不能过（便宜档，不渲染）
    python airport_radar/paid_fetch.py --provider scraperapi --url https://www.tendersontime.com/saudi-arabia-tenders/ --out .scratch/sa.html

    # 2) 不通过就加渲染（贵一点）
    python airport_radar/paid_fetch.py --provider scraperapi --render --url ... --out sa.html

    # 3) 通了之后批量抓 12 国
    python airport_radar/paid_fetch.py --provider scraperapi --render --all --outdir .scratch/to-2026-12-10

Key 读取顺序：--key-file > 环境变量 > ~/.wpscomate/agent/secrets/<provider>_key
密钥永远不要写进仓库。
"""
import argparse
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36')

COUNTRIES = ['saudi-arabia', 'uae', 'qatar', 'oman', 'bahrain', 'kuwait',
             'jordan', 'iraq', 'lebanon', 'yemen', 'syria', 'cyprus']

SECRETS = os.path.join(os.path.expanduser('~'), '.wpscomate', 'agent', 'secrets')

PROVIDERS = {
    'scraperapi': {
        'endpoint': 'https://api.scraperapi.com/',
        'key_file': 'scraperapi_key',
        'env': 'SCRAPERAPI_KEY',
    },
    'zenrows': {
        'endpoint': 'https://api.zenrows.com/v1/',
        'key_file': 'zenrows_key',
        'env': 'ZENROWS_KEY',
    },
    # Bright Data Unlocker：POST JSON，需要 zone 名
    'brightdata': {
        'endpoint': 'https://api.brightdata.com/request',
        'key_file': 'brightdata_token',
        'env': 'BRIGHTDATA_TOKEN',
    },
}


def load_key(provider, key_file=None):
    if key_file and os.path.exists(key_file):
        return open(key_file, encoding='utf-8-sig').read().strip().strip('"\'')
    env = PROVIDERS[provider]['env']
    if os.environ.get(env):
        return os.environ[env].strip()
    base = os.path.join(SECRETS, PROVIDERS[provider]['key_file'])
    for p in (base, base + '.txt'):
        if os.path.exists(p):
            return open(p, encoding='utf-8-sig').read().strip().strip('"\'')
    return None


def brightdata_request(key, zone, target, timeout=180):
    import json as _json
    payload = _json.dumps({'zone': zone, 'url': target, 'format': 'raw'}).encode()
    req = urllib.request.Request(
        PROVIDERS['brightdata']['endpoint'], data=payload,
        headers={'Authorization': f'Bearer {key}', 'Content-Type': 'application/json',
                 'User-Agent': UA})
    t0 = time.time()
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return r.status, r.read(3000000).decode('utf-8', 'replace'), round(time.time() - t0, 1), None
    except urllib.error.HTTPError as e:
        try:
            body = e.read(200000).decode('utf-8', 'replace')
        except Exception:  # noqa: BLE001
            body = ''
        return e.code, body, round(time.time() - t0, 1), f'HTTP {e.code}'
    except Exception as e:  # noqa: BLE001
        return None, '', round(time.time() - t0, 1), f'{type(e).__name__}: {e}'


def build_url(provider, key, target, render, premium=False, ultra=False, country=None):
    enc = urllib.parse.quote(target, safe='')
    if provider == 'scraperapi':
        q = f'?api_key={key}&url={enc}&country_code=us'
        if render:
            q += '&render=true'
        if ultra:
            q += '&ultra_premium=true'
        elif premium:
            q += '&premium=true'
        return PROVIDERS[provider]['endpoint'] + q
    # zenrows：实测 js_render 单独就够过 Cloudflare；premium_proxy 按需再开（贵 5 倍）
    q = f'?apikey={key}&url={enc}'
    if render:
        q += '&js_render=true&wait=3000'
    if ultra or premium:
        # 实测：约旦/沙特/卡塔尔政府站封境外机房 IP，普通/JS 渲染都 422，
        # 必须开住宅代理并把出口落到本国（proxy_country=jo/sa/qa）才有内容。
        q += '&premium_proxy=true&proxy_country=%s' % (country or 'us')
    return PROVIDERS[provider]['endpoint'] + q


def fetch(url, timeout=180):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    t0 = time.time()
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        body = r.read(3000000).decode('utf-8', 'replace')
        return r.status, body, round(time.time() - t0, 1), None
    except urllib.error.HTTPError as e:
        try:
            body = e.read(200000).decode('utf-8', 'replace')
        except Exception:  # noqa: BLE001
            body = ''
        return e.code, body, round(time.time() - t0, 1), f'HTTP {e.code}'
    except Exception as e:  # noqa: BLE001
        return None, '', round(time.time() - t0, 1), f'{type(e).__name__}: {e}'


def credit_cost(provider, render, premium, ultra, country=None):
    """单次请求估算额度（实测标定：ZenRows js_render=5，premium=10，premium+js=25；ScraperAPI 普通=1，premium=10，ultra=25）"""
    if provider == 'zenrows':
        if ultra or premium:
            return 25 if render else 10
        return 5 if render else 1
    if provider == 'scraperapi':
        if ultra:
            return 25
        if premium:
            return 10
        return 5 if render else 1
    return 1


def is_challenge(body):
    return ('Just a moment' in body) or ('cf_chl' in body) or ('Verifying you are human' in body)


def main():
    ap = argparse.ArgumentParser(description='付费抓取通道：代抓 Cloudflare 保护的招标站')
    ap.add_argument('--provider', choices=list(PROVIDERS), default='scraperapi')
    ap.add_argument('--key-file')
    ap.add_argument('--url')
    ap.add_argument('--out')
    ap.add_argument('--render', action='store_true', help='让服务端执行 JS（更贵，但能过 Turnstile）')
    ap.add_argument('--zone', help='Bright Data 的 zone 名称（unlocker）')
    ap.add_argument('--premium', action='store_true', help='ScraperAPI 住宅代理（10 额度/次）')
    ap.add_argument('--ultra', action='store_true', help='ScraperAPI 高级住宅代理（更贵，兜底用）')
    ap.add_argument('--country', help='住宅代理出口国（两位代码，如 jo/sa/qa；ZenRows 的 --premium 使用）')
    ap.add_argument('--all', action='store_true', help='抓全部 12 国列表页')
    ap.add_argument('--sectors', help='按行业抓取，逗号分隔（airport-tenders,material-handling-equipment-tenders,security-equipment-tenders,aviation-tenders）')
    ap.add_argument('--countries', help='限定国家 slug，逗号分隔；默认 12 国')
    ap.add_argument('--outdir', default='.')
    args = ap.parse_args()

    key = load_key(args.provider, args.key_file)
    if args.provider == 'brightdata' and key and not args.zone:
        zp = os.path.join(SECRETS, 'brightdata_zone')
        if os.path.exists(zp):
            args.zone = open(zp, encoding='utf-8').read().strip()
    def do_fetch(target):
        if args.provider == 'brightdata':
            if not args.zone:
                print('Bright Data 需要 --zone（Unlocker 区域名）')
                return None, '', 0, 'missing zone'
            return brightdata_request(key, args.zone, target)
        return fetch(build_url(args.provider, key, target, args.render, args.premium, args.ultra, args.country))
    if not key:
        print(f'缺少密钥：把 Key 存到 {os.path.join(SECRETS, PROVIDERS[args.provider]["key_file"])}')
        return 2

    if args.sectors:
        os.makedirs(args.outdir, exist_ok=True)
        clist = [c.strip() for c in (args.countries or ','.join(COUNTRIES)).split(',') if c.strip()]
        okl = 0
        for slug in clist:
            for sec in [x.strip() for x in args.sectors.split(',') if x.strip()]:
                target = f'https://www.tendersontime.com/{slug}-tenders/{sec}/'
                code, body, secs, err = do_fetch(target)
                if err or is_challenge(body):
                    print(f'{slug:14s} {sec[:26]:26s} 失败 {err or "挑战"}', flush=True)
                    continue
                path = os.path.join(args.outdir, f'{slug[:3]}-{sec.split("-")[0]}.html')
                open(path, 'w', encoding='utf-8').write(body)
                okl += 1
                print(f'{slug:14s} {sec[:26]:26s} OK {len(body)}B {secs}s', flush=True)
                time.sleep(1.2)
        total_req = len(clist) * len([x for x in args.sectors.split(',') if x.strip()])
        unit = credit_cost(args.provider, args.render, args.premium, args.ultra, args.country)
        print(f'\n成功 {okl} 页，共发 {total_req} 次请求，预计消耗 {total_req * unit} credits（单价 {unit}）')
        return 0 if okl else 1

    if args.all:
        os.makedirs(args.outdir, exist_ok=True)
        ok = 0
        for i, slug in enumerate(COUNTRIES, 1):
            target = f'https://www.tendersontime.com/{slug}-tenders/'
            code, body, secs, err = do_fetch(target)
            if err:
                print(f'[{i:2d}/12] {slug:14s} 失败 {err} ({secs}s)')
                continue
            if is_challenge(body):
                print(f'[{i:2d}/12] {slug:14s} 仍被挑战 ({len(body)}B, {secs}s)')
                continue
            path = os.path.join(args.outdir, f'{slug}.html')
            open(path, 'w', encoding='utf-8').write(body)
            ok += 1
            print(f'[{i:2d}/12] {slug:14s} OK {len(body)}B {secs}s -> {path}')
            time.sleep(1.5)
        unit = credit_cost(args.provider, args.render, args.premium, args.ultra, args.country)
        print(f'\n成功 {ok}/12，共发 12 次请求，预计消耗 {12 * unit} credits（单价 {unit}）')
        print(f'输出目录 {args.outdir}')
        return 0 if ok else 1

    if not args.url:
        print('需要 --url 或 --all')
        return 2
    code, body, secs, err = do_fetch(args.url)
    if err:
        print(f'请求失败：{err} ({secs}s)')
        print(body[:300])
        return 1
    challenge = is_challenge(body)
    print(f'HTTP {code} {len(body)}B {secs}s challenge={challenge}')
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)) or '.', exist_ok=True)
        open(args.out, 'w', encoding='utf-8').write(body)
        print('已保存', args.out)
    if challenge:
        print('提示：加 --render 再试一次（会多消耗额度）。')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
