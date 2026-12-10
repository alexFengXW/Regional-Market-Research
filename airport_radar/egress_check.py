#!/usr/bin/env python3
"""出口通道自检：判断招标站打不开是「网络出口被判」还是「站点本身挂了」。

用法：
    python egress_check.py            # 查 tendersontime 12 国 + 对照组
    python egress_check.py --verbose  # 打印每一页的状态

判读：
    招标站 403/挑战 + 对照组 200  -> 出口 IP 被 Cloudflare 判高风险（换节点/直连）
    招标站 403/挑战 + 对照组 403  -> 整体网络异常
    招标站 200                   -> 通道正常，可以跑 daily_sweep

为什么需要它：本机长期挂着代理（fake-IP 198.18.x + 127.0.0.1:7892），
所有请求都从代理节点出去。节点 IP 被 Cloudflare 标记时，日志里看起来像
「站点改版 / 没更新」，实际是出口被拦。这条检查把两者分开。

依赖：只用 Python 标准库（urllib），不需要装 requests，任何 venv 都能跑。
"""
import argparse
import sys
import time
import urllib.error
import urllib.request

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36')

COUNTRIES = {
    'sa': 'saudi-arabia', 'ae': 'uae', 'qa': 'qatar', 'om': 'oman',
    'bh': 'bahrain', 'kw': 'kuwait', 'jo': 'jordan', 'iq': 'iraq',
    'lb': 'lebanon', 'ye': 'yemen', 'sy': 'syria', 'cy': 'cyprus',
}

# 对照组：同为 Cloudflare 防护、但不针对我们行业的站点
CONTROLS = ['https://nowsecure.nl/', 'https://discord.com/']


def _fetch(url, timeout):
    req = urllib.request.Request(url, headers={
        'User-Agent': UA,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(300000).decode('utf-8', 'replace'), resp.geturl()
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read(300000).decode('utf-8', 'replace')
        except Exception:  # noqa: BLE001
            body = ''
        return exc.code, body, url
    except Exception as exc:  # noqa: BLE001
        return None, f'{type(exc).__name__}: {str(exc)[:60]}', url


def probe(url, timeout=15):
    code, body, final = _fetch(url, timeout)
    if code is None:
        return None, 0, False, body
    challenge = ('Just a moment' in body) or ('__cf_chl' in final) or ('正在进行安全验证' in body)
    return code, len(body), challenge, final


def main():
    ap = argparse.ArgumentParser(description='招标站出口通道自检')
    ap.add_argument('--verbose', action='store_true')
    ap.add_argument('--all', action='store_true', help='探全部 12 国（默认只探 1 页，避免触发挑战限流）')
    ap.add_argument('--timeout', type=int, default=15)
    args = ap.parse_args()

    print('对照组：')
    ctrl_ok = 0
    for u in CONTROLS:
        code, size, chal, _ = probe(u, args.timeout)
        print(f'  {u:32s} {code} {size:7d} {"挑战" if chal else ""}')
        if code == 200 and not chal:
            ctrl_ok += 1

    targets = list(COUNTRIES.items()) if args.all else [('sa', COUNTRIES['sa'])]
    print(f"\n招标站（TendersOnTime{' 12 国' if args.all else ' 抽样 1 页'}）：")
    blocked, ok = [], []
    for iso, slug in targets:
        u = f'https://www.tendersontime.com/{slug}-tenders/'
        code, size, chal, extra = probe(u, args.timeout)
        if code == 200 and not chal:
            ok.append(iso)
            mark = 'OK'
        elif chal:
            blocked.append(iso)
            mark = '挑战'
        else:
            blocked.append(iso)
            mark = f'{code} {extra[:40]}'
        if args.verbose:
            print(f'  {iso} {u:58s} {mark}')
        time.sleep(5 if args.all else 0.3)

    print(f'  可读 {len(ok)}：{",".join(ok) or "无"}')
    print(f'  受阻 {len(blocked)}：{",".join(blocked) or "无"}')

    print('\n结论：')
    if ok and not blocked:
        print('  通道正常，直接跑 daily_sweep 即可。')
        return 0
    if blocked and ctrl_ok:
        print('  出口 IP 被 Cloudflare 判高风险：对照组正常、招标站全被挑战。')
        print('  处理：1) 先停 30 分钟别再访问该站（连续挑战会触发 cf_chl_rc_ni 限流）；')
        print('        2) 换住宅/家宽网络或手机热点、对该域名走直连；')
        print('        3) 只开一页人工确认，别再用脚本连刷 12 国。')
        return 2
    if blocked and not ctrl_ok:
        print('  整体网络异常：对照组也不通，先检查代理/断网。')
        return 3
    print('  部分可读：见上面的国别清单。')
    return 1 if blocked else 0


if __name__ == '__main__':
    sys.exit(main())
