#!/usr/bin/env python3
"""把「需要人点一下」的站点挑出来，排成一张当天可执行的清单。

日更里被判 `blocked` 的站点不是一类东西，混在一起处理只会白费力气：

- **Cloudflare / 图形验证码**：人可以点过去，点完就能读，值得弹窗。
- **登录墙**：要账号，人点也没用，得先有供应商账号。
- **IP 级硬拦截**：换谁点都拦，只能换网络或走官方渠道。
- **连接失败 / 超时**：可能只是本地网络，值得用有头浏览器再看一眼。
- **404 / 站点改版**：死链，该换链接。

本脚本按这几类拆开，产出两个文件：

1. `challenges-YYYY-MM-DD.json` —— 只含**人点得过去**的站点，直接喂给
   `captcha_open.py` 串行弹窗；
2. `人工认证清单-YYYY-MM-DD.md` —— 给人看的当日清单，写清每个站点要做什么、
   做完跑哪条命令回扫。

用法：
    python manual_auth.py                      # 生成当天清单，打印统计
    python manual_auth.py --section tender     # 只看招标来源（默认）
    python manual_auth.py --all                # 全站来源
    python manual_auth.py --out-dir .scratch   # 指定输出目录
"""
import argparse
import json
import re
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'radar.sqlite3'

# 能从「人点一下」里获益的类型
HUMAN_KINDS = ('cloudflare', 'captcha', 'network')

# 已被付费通道（ZenRows）日常覆盖的域名：不让它们进弹窗清单，人点也过不去（cf_chl_rc_ni 限流）
PAID_COVERED = ('tendersontime.com',)

# 只能靠「住宅代理落本国」才读得到的招标站：普通代抓（含 js_render）会被 422，人工弹窗也打不开，
# 因此不进人工队列，改由 paid_fetch.py --premium --country <cc> 取。
PAID_PROXY = {'monaqasat.mof.gov.qa': 'qa', 'carc.gov.jo': 'jo', 'gaca.gov.sa': 'sa'}

# 住宅代理也被 WAF 直接拒（422）的站：人工点击无收益，标出来即可
WAF_BLOCKED = ('joneps.gov.jo',)

KIND_RULES = (
    ('dead', ('404', '死链', '页面不存在', '已下线')),
    ('login', ('401',)),
    ('ip_block', ('ip 级', 'ip级', '硬拦截', 'error 1020', 'access denied')),
    ('cloudflare', ('403', 'cloudflare', 'cf_chl', '挑战', 'just a moment', '验证码', '人机验证', 'captcha')),
    ('network', ('连接失败', 'urlerror', 'timeout', 'timed out', '连接被重置', 'dns')),
    ('js_dynamic', ('js 壳', 'js壳', '疑似 js', '读不到成规模条目', '动态组件', '动态 0 占')),
    ('login', ('登录', '登陆', '账户', '账号', 'supplier portal', 'esop', 'single sign')),
)

KIND_LABEL = {
    'cloudflare': 'Cloudflare / 人机验证',
    'captcha': '图形验证码',
    'network': '连接失败（可能只是本地网络）',
    'login': '登录墙（需账号）',
    'ip_block': 'IP 级硬拦截（点也没用）',
    'dead': '死链 / 站点改版',
    'js_dynamic': '页面能开但内容是动态渲染的',
    'paid_covered': '已由付费通道覆盖（不用人工点）',
    'paid_proxy': '需本国住宅代理才能读（付费代抓）',
    'waf_blocked': '站点 WAF 拒服务（人工点无收益）',
    'unknown': '未分类',
}

WHAT_TO_DO = {
    'cloudflare': '弹出浏览器，点完验证；脚本检测到正文回来即自动保存。同一域名一次只开一个标签。',
    'network': '先用有头浏览器打开看一眼：能出内容就说明是间歇性网络问题，出不来再判死。',
    'login': '先确认有没有供应商账号。有账号在弹窗里登录，登录态会留在 profile 里；没账号就别浪费时间。',
    'ip_block': '不弹窗。只能换网络出口，或改走官方公开说明页/电话渠道。',
    'dead': '不用弹窗。找新的公告路径替换，找不到就停用并记进 removed_logs。',
    'js_dynamic': '不用弹窗。找它背后的接口或子页；确要渲染就走付费通道 --render 抓一次看值不值。',
    'paid_covered': '不弹窗。该域名由 paid_fetch.py（ZenRows）每日代抓，本机出口被 CF 限流，人工点也停在「请稍候」。',
    'paid_proxy': '不弹窗。用 paid_fetch.py --provider zenrows --premium --country <cc> 代抓；出口必须落在本国，否则 422。',
    'waf_blocked': '不弹窗。本机浏览器打不开、住宅代理也 422，只能等站点改版，或改走聚合站发现 + 官方电话/邮件。',
    'unknown': '有头打开看一眼分类：是验证码就弹窗，是登录墙就先找账号。',
}


def classify(note, status=''):
    text = (note or '').lower()
    for kind, keys in KIND_RULES:
        if any(k in text for k in keys):
            return kind
    return 'unknown'


def collect(section='tender', include_partial=True):
    if not DB.exists():
        raise SystemExit(f'找不到数据库：{DB}')
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    sql = """select r.id, r.country, r.title, r.url, r.section, r.last_check_outcome,
                    t.status as access_status, t.note as access_note
             from resources r left join tender_access t on t.resource_id = r.id
             where r.is_active = 1 and r.section = ?
               and (t.status in ('blocked','partial') or r.last_check_outcome = 'blocked')"""
    if section == 'all':
        sql = sql.replace('r.section = ?', "r.section in ('tender','project','industry','strategy','context','economy')")
    rows = con.execute(sql, () if section == 'all' else (section,)).fetchall()
    items, seen = [], set()
    for row in rows:
        if row['id'] in seen:
            continue
        seen.add(row['id'])
        note = ' '.join(x for x in (row['access_note'], row['last_check_outcome']) if x)
        if (row['access_status'] == 'list') and ('可读到公告列表' in (row['access_note'] or '')):
            continue  # 已经能读全表，别混进受限清单
        kind = classify(note)
        host = urlparse(row['url']).netloc.lower()
        if any(host == h or host.endswith('.' + h) for h in PAID_COVERED):
            kind = 'paid_covered'
            note = '由 paid_fetch.py 付费通道日常代抓；本机直连停在 CF 挑战，人工点无收益'
        for h, cc in PAID_PROXY.items():
            if host == h or host.endswith('.' + h):
                kind = 'paid_proxy'
                note = f'需 paid_fetch.py --provider zenrows --premium --country {cc} 代抓（出口须落在本国，否则 422）'
        if any(host == h or host.endswith('.' + h) for h in WAF_BLOCKED):
            kind = 'waf_blocked'
            note = '站点 WAF 拒绝：本机浏览器打不开，住宅代理亦 422，人工点击无收益'
        items.append({
            'resource_id': row['id'], 'country': row['country'], 'title': row['title'],
            'url': row['url'], 'section': row['section'], 'kind': kind,
            'status': row['access_status'] or row['last_check_outcome'] or '',
            'note': (row['access_note'] or '')[:160],
        })
    items.sort(key=lambda x: (x['kind'] != 'cloudflare', x['kind'], x['resource_id']))
    return items


def write_outputs(items, out_dir):
    day = time.strftime('%Y-%m-%d')
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    human = [x for x in items if x['kind'] in HUMAN_KINDS]
    queue = {'date': day, 'items': [{'resource_id': x['resource_id'], 'url': x['url'],
                                     'title': x['title'], 'country': x['country'],
                                     'kind': x['kind']} for x in human]}
    qpath = out_dir / f'challenges-{day}.json'
    qpath.write_text(json.dumps(queue, ensure_ascii=False, indent=1), encoding='utf-8')

    groups = {}
    for x in items:
        groups.setdefault(x['kind'], []).append(x)

    lines = [f'# 人工认证清单 {day}', '',
             f'共 {len(items)} 个受限站点，其中**人点得过去**的 {len(human)} 个，其余 {len(items) - len(human)} 个不用弹窗。', '',
             '| 类型 | 数量 | 处理方式 |', '|---|---|---|']
    for kind in ('cloudflare', 'captcha', 'network', 'login', 'ip_block', 'js_dynamic', 'paid_covered', 'paid_proxy', 'waf_blocked', 'dead', 'unknown'):
        if kind in groups:
            lines.append(f"| {KIND_LABEL[kind]} | {len(groups[kind])} | {WHAT_TO_DO[kind]} |")
    lines.append('')

    for kind in ('cloudflare', 'captcha', 'network', 'login', 'ip_block', 'js_dynamic', 'paid_covered', 'paid_proxy', 'waf_blocked', 'dead', 'unknown'):
        if kind not in groups:
            continue
        lines += [f'## {KIND_LABEL[kind]}（{len(groups[kind])}）', '',
                  f'> {WHAT_TO_DO[kind]}', '']
        for x in groups[kind]:
            lines.append(f"- #{x['resource_id']} {x['country']} · {x['title'][:40]} — {x['url']}")
            if x['note']:
                lines.append(f"  - 库内备注：{x['note']}")
        lines.append('')

    if human:
        ids = ','.join(str(x['resource_id']) for x in human if x['kind'] in ('cloudflare', 'captcha'))
        lines += ['## 执行', '', '```bash',
                  f'python captcha_open.py --file {qpath.name} --wait 300',
                  '# 通过后回扫（只补跑这些，不算日更抽样）',
                  f'python daily_sweep.py --ids {ids or "<通过的ID>"} --no-browser',
                  '```', '']

    mpath = out_dir / f'人工认证清单-{day}.md'
    mpath.write_text('\n'.join(lines), encoding='utf-8')
    return qpath, mpath, human


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--section', default='tender', help="tender（默认）或 all")
    ap.add_argument('--out-dir', default='.', help='输出目录（默认当前目录）')
    args = ap.parse_args()

    items = collect(args.section)
    if not items:
        print('没有受限站点，队列为空。')
        return 0
    qpath, mpath, human = write_outputs(items, args.out_dir)

    counts = {}
    for x in items:
        counts[x['kind']] = counts.get(x['kind'], 0) + 1
    print(f'受限站点 {len(items)} 个：')
    for kind, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        flag = '弹窗' if kind in HUMAN_KINDS else '不弹窗'
        print(f'  - {KIND_LABEL.get(kind, kind):24s} {n:3d}  {flag}')
    print(f'\n队列：{qpath}')
    print(f'清单：{mpath}')
    if human:
        print(f'\n可人工过验证 {len(human)} 个，建议：python captcha_open.py --file "{qpath}" --wait 300')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
