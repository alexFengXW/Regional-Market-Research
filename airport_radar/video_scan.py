#!/usr/bin/env python3
"""旅检（旅客安检）视频线索：今日该搜什么、收进来的怎么验、怎么入库。

日更里视频线索不是「有就收」，而是有下限、有出处、有去重：
YouTube / LinkedIn / 厂商官网都算来源，但同一条视频在库里的 key 只有一个，
且必须落 track=passenger、kind=video。

用法：
    python video_scan.py --plan              # 今天该搜的国家、厂商与关键词
    python video_scan.py --stats             # 已入库视频按首次发现日统计
    python video_scan.py --check videos.json # 只校验，不入库
    python video_scan.py --import videos.json
"""
import argparse
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = json.loads((ROOT / 'video_sources.json').read_text(encoding='utf-8'))
DAILY_MIN = 5


def rot(seq, n):
    if not seq:
        return seq
    k = n % len(seq)
    return seq[k:] + seq[:k]


def plan(day=None):
    day = day or date.today()
    n = day.toordinal()
    vendors = rot(SOURCES['vendors'], n)[:4]
    countries = rot(SOURCES['countries'], n)[:3]
    queries = []
    for c in countries:
        for tpl in SOURCES['query_templates'][:3]:
            queries.append(tpl.replace('{country}', c))
    for v in vendors[:2]:
        queries.append(SOURCES['query_templates'][4].replace('{country}', countries[0]))
        queries.append(SOURCES['query_templates'][5].replace('{vendor}', v['name']))
    # 自动回框（ARS）每条视频都单独检索一次：英文固定 + 其他语种按日轮换，
    # 避免阿拉伯语/法语/土耳其语/希腊语/库尔德语内容被英语词压掉。
    ars = SOURCES.get('ars_query_templates') or []
    en = SOURCES.get('countries_en') or {}
    i18n = SOURCES.get('countries_i18n') or {}
    if ars:
        # 检索词里用该国语言国名（回退英文），中文国名在 YouTube 上几乎召回不到原文视频
        t = 1 + n % (len(ars) - 1)
        lang = ('ar', 'fr', 'tr', 'el', 'ku')[t - 1] if t - 1 < 5 else 'en'
        pick = i18n.get(lang, {})
        queries.append(ars[0].replace('{country}', en.get(countries[0], countries[0])))
        queries.append(ars[t].replace('{country}',
                                      pick.get(countries[1], en.get(countries[1], countries[1]))))
    seen, uniq = set(), []
    for q in queries:
        if q not in seen:
            seen.add(q)
            uniq.append(q)
    queries = uniq
    out = {'date': day.isoformat(), 'daily_min': DAILY_MIN,
           'vendors': [{'name': v['name'], 'site': v['site'], 'youtube': v['youtube'], 'focus': v['focus']}
                       for v in vendors],
           'countries': countries,
           'queries': queries[:16],
           'accept_domains': SOURCES['accept_domains'],
           'rule': SOURCES['relevance_rule']}
    return out


SCREEN_HIT = ('security screening', 'passenger screening', 'screening', 'ct scanner',
              'x-ray', 'xray', 'hold baggage', 'checkpoint', 'body scanner',
              'walk-through', 'walk through metal', 'trace detector', '安检', '旅检',
              'الماسح', 'screening lane', 'security lane', 'ctix', 'hi-scan',
              # 自动回框 / 托盘回收（ARS）：旅检通道内的空托盘回流
              'tray return', 'return system', 'tray handling', 'automatic tray',
              '自动回框', '回框', '回筐', '托盘回收', 'صواني', 'tepsi', 'δίσκ',
              'retour des bacs', 'سینی')
EXPLAINER = ('why ', 'how to ', 'how it works', 'how does', 'how airport', 'how security',
             'what is ', 'explained', 'top 10', 'top 5', 'review of ', ' vs ', 'tutorial',
             'course ', 'webinar', 'podcast', 'reaction to', 'in plain english', 'the truth about',
             'things you should know', 'everything you need to know')
ME_HINTS = {
    '阿联酋': ('dubai', 'dxb', 'dwc', 'al maktoum', 'emirates', 'etihad', 'abu dhabi', 'sharjah'),
    '沙特阿拉伯': ('riyadh', 'jeddah', 'dammam', 'taif', 'medina', 'saudi', 'gaca', 'saudia', 'flynas'),
    '卡塔尔': ('doha', 'hamad', 'qatar', 'qatar airways', 'meydan'),
    '科威特': ('kuwait', 'kuwait airways'),
    '巴林': ('bahrain', 'manama', 'muharraq', 'gulf air'),
    '阿曼': ('muscat', 'salalah', 'oman air', 'sultanate'),
    '伊拉克': ('baghdad', 'basra', 'erbil', 'mosul', 'najaf', 'iraq'),
    '约旦': ('amman', 'aqaba', 'queen alia', 'jordan', 'royal jordanian', 'petra'),
    '黎巴嫩': ('beirut', 'lebanon', 'mideast airlines'),
    '叙利亚': ('damascus', 'syria', 'syrian'),
    '也门': ('sanaa', "sana'a", 'aden', 'yemen', 'yemenia'),
    '塞浦路斯': ('larnaca', 'paphos', 'cyprus', 'hermes airports'),
}
VENDOR_HINTS = ('smiths detection', 'rapiscan', 'leidos', 'analogic', 'nuctech', 'ceia',
                'adani', 'linev', 'voti', 'gilardoni', 'nuctech.com')
AIRPORT_HINT = ('airport', 'terminal', 'apron', 'airside', 'departure hall',
                'security area', 'screening area', 'airline', 'flight')
# 只有机场/航司/官方媒体账号发的，才算「现场线索」；厂商自己的产品宣传片不算。
PUBLISHER_OK = ('airport', 'airports', 'aviation', 'airlines', 'airways', 'air',
                'authority', 'gcaa', 'gaca', 'caa', 'news', 'media', 'tv',
                'government', 'municipality', 'dubai', 'riyadh', 'hamad', 'qatar')

# 只有「设备部署/安检区改造/系统投运/法规变化」这类项目信号才算线索。
PROJECT_SIGNAL = ('deploy', 'install', 'checkpoint', 'ct scanner', 'ct x-ray', 'x-ray', 'xray',
                  'screening lane', 'screening system', 'screening area', 'screening technology',
                  'screening equipment', 'security lane', 'new terminal', 'expansion', 'expands',
                  'expanded', 'upgrade', 'modernis', 'moderniz', 'replacement', 'rules for',
                  'new rule', 'rules', 'regulation', 'regulations', 'fast track', 'lane',
                  'scanner', 'scanners', 'automation', 'security area', 'security checkpoint',
                  'screening operation', 'security screening', 'スキャナー', '화 gates',
                  '安检线', 'screening technology')
# 娱乐、科普、学生作业、声音类一律不要。
NOISE_SIGNAL = ('asmr', 'meditation', 'relaxing', 'asleep', 'sleep ', 'prank', 'compilation',
                'meme', 'reaction to', 'simulation presentation', "let\'s open up", 'assignment',
                'homework', 'lecture', 'shopping', 'review of', 'explained', 'top 10',
                'things you didn', 'things you did not', 'what to bring', 'in plain english',
                'long lines', 'lines form', 'queue', 'waiting time', 'wait time', 'how to travel',
                'travel tips', 'what to expect', 'things to know')
AIRPORT_CONTEXT = ('airport', 'terminal', 'airline', 'airway', 'flight', 'airside', 'apron',
                    'checkpoint', 'screening', 'baggage', 'departure', 'passenger')


def has_project_signal(text):
    """判断一条视频描述是否带项目/设备信号，且不是娱乐或纯科普。"""
    low = ' ' + (text or '').lower() + ' '
    if any(k in low for k in NOISE_SIGNAL):
        return False
    if not any(k in low for k in AIRPORT_CONTEXT):
        return False
    return any(k in low for k in PROJECT_SIGNAL)


def _age_to_date(text, today=None):
    """把 YouTube 的 '3 weeks ago' / '10mo ago' 换算成日期。"""
    import re as _re
    from datetime import date as _date, timedelta as _td
    today = today or _date.today()
    t = (text or '').lower()
    m = _re.search(r'(\d+)\s*(hour|minute|day|week|month|year|mo|yr|h|d|w|y)\b', t)
    if not m:
        return ''
    n = int(m.group(1))
    unit = m.group(2)
    if unit.startswith('hour') or unit.startswith('minute') or unit == 'h':
        return today.isoformat()
    if unit == 'd':
        return (today - _td(days=n)).isoformat()
    if unit == 'w':
        return (today - _td(days=7 * n)).isoformat()
    if unit == 'y':
        return (today - _td(days=365 * n)).isoformat()
    if unit.startswith('day'):
        return (today - _td(days=n)).isoformat()
    if unit.startswith('week'):
        return (today - _td(days=7 * n)).isoformat()
    if unit.startswith('month') or unit == 'mo':
        return (today - _td(days=30 * n)).isoformat()
    if unit.startswith('year') or unit == 'yr':
        return (today - _td(days=365 * n)).isoformat()
    return ''


CHANNEL_HINTS = {
    'Dubai Airports': '阿联酋', 'Hamad International': '卡塔尔', 'Riyadh Airports': '沙特阿拉伯',
    'Dubai International': '阿联酋', 'Etihad Airways': '阿联酋', 'Qatar Airways': '卡塔尔',
    'Kuwait Airways': '科威特', 'Gulf Air': '巴林', 'Oman Air': '阿曼', 'flynas': '沙特阿拉伯',
    'Saudia': '沙特阿拉伯', 'Emirates': '阿联酋', 'Royal Jordanian': '约旦',
    'Middle East Airlines': '黎巴嫩', 'Jinnah International': '巴基斯坦', 'Turkish Airlines': '土耳其',
}


def _resolve_channel_ids(browser, handles):
    """打开频道页拿 channel_id（有头无头都行，只要渲染出 RSS 链接）。"""
    out = {}
    ctx = browser.new_context(viewport={'width': 1280, 'height': 900}, locale='en-US',
                              user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                                         '(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36')
    ctx.add_cookies([{'name': 'CONSENT', 'value': 'YES+1', 'domain': '.youtube.com', 'path': '/'}])
    pg = ctx.new_page()
    for handle in handles:
        url = 'https://www.youtube.com/@' + handle.lstrip('@')
        try:
            pg.goto(url, wait_until='domcontentloaded', timeout=30000)
            pg.wait_for_timeout(2500)
            href = pg.evaluate("""() => {
                const a = document.querySelector('link[rel=alternate][type="application/rss+xml"]');
                if (a && a.href) return a.href;
                const html = document.documentElement.innerHTML;
                let m = html.match(/channel_id=([A-Za-z0-9_-]{20,})/);
                if (m) return 'https://www.youtube.com/feeds/videos.xml?channel_id=' + m[1];
                m = html.match(/"channelId":"(UC[A-Za-z0-9_-]{20,})"/);
                if (m) return 'https://www.youtube.com/feeds/videos.xml?channel_id=' + m[1];
                m = html.match(/"externalId":"(UC[A-Za-z0-9_-]{20,})"/);
                if (m) return 'https://www.youtube.com/feeds/videos.xml?channel_id=' + m[1];
                try {
                    const data = window.ytInitialData;
                    const s = JSON.stringify(data);
                    const m2 = s.match(/"channelId":"(UC[A-Za-z0-9_-]{20,})"/);
                    if (m2) return 'https://www.youtube.com/feeds/videos.xml?channel_id=' + m2[1];
                } catch (e) {}
                return '';
            }""")
            if href:
                out[handle] = href
                print(f'  频道 {handle} -> {href.split("=")[-1][:16]}...', flush=True)
            else:
                print(f'  频道 {handle} 未取到 channel_id', flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f'  频道 {handle} 失败: {type(exc).__name__}', flush=True)
    try:
        ctx.close()
    except Exception:  # noqa: BLE001
        pass
    return out


def fetch_channel_uploads(handles, today=None, max_age_days=400, browser=None):
    """抓频道最新上传：RSS 给真实发布日期和视频 ID，比搜索页可靠。"""
    import re as _re
    import urllib.request
    import xml.etree.ElementTree as ET
    from datetime import date as _date
    today = today or _date.today()
    own = browser is None
    pw = None
    if own:
        import os
        if not os.environ.get('PLAYWRIGHT_BROWSERS_PATH'):
            for cand in (ROOT.parent / '.browsers', ROOT / '.browsers'):
                if cand.is_dir():
                    os.environ['PLAYWRIGHT_BROWSERS_PATH'] = str(cand)
                    break
        from playwright.sync_api import sync_playwright
        pw = sync_playwright().start()
        browser = pw.chromium.launch(headless=True, args=['--disable-blink-features=AutomationControlled', '--no-sandbox'])
    try:
        feeds = _resolve_channel_ids(browser, handles)
        results = []
        for handle, feed in feeds.items():
            try:
                req = urllib.request.Request(feed, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=25) as resp:
                    xml = resp.read(400000)
            except Exception as exc:  # noqa: BLE001
                print(f'  ! RSS 失败 {handle}: {type(exc).__name__}', flush=True)
                continue
            try:
                root = ET.fromstring(xml)
            except Exception as exc:  # noqa: BLE001
                print(f'  ! RSS 解析失败 {handle}: {type(exc).__name__}', flush=True)
                continue
            ns = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015'}
            for entry in root.findall('a:entry', ns):
                title_el = entry.find('a:title', ns)
                title = (title_el.text or '').strip() if title_el is not None else ''
                pub_el = entry.find('a:published', ns)
                pub = (pub_el.text or '')[:10] if pub_el is not None else ''
                link_el = entry.find('a:link', ns)
                url = link_el.get('href') if link_el is not None else ''
                content_el = entry.find('a:content', ns)
                blob = (content_el.text or '') if content_el is not None else ''
                low = (title + ' ' + blob).lower()
                if not title or not url or not pub:
                    continue
                if not any(k in low for k in SCREEN_HIT):
                    continue
                if not has_project_signal(title + ' ' + (r.get('desc') or '')):
                    continue
                if any(k in low for k in EXPLAINER):
                    continue
                age_days = (today - date.fromisoformat(pub)).days
                if age_days > max_age_days or age_days < 0:
                    continue
                country = CHANNEL_HINTS.get(handle) or _country_of(title + ' ' + blob)
                is_airport_channel = any(k in handle.lower() for k in
                                        ('airport', 'airports', 'airways', 'airlines', 'aviation', 'dubai', 'hamad', 'riyadh'))
                if is_airport_channel:
                    if not any(k in low for k in ('screen', 'security', 'x-ray', 'xray', 'ct ',
                                                  'lane', 'terminal', 'baggage', 'bag', '安检')):
                        continue
                else:
                    # 厂商频道：只收讲机场/旅客/安检现场的；纯产品渲染、实验室演示不收
                    if not any(k in low for k in ('airport', 'terminal', 'airline', 'apron',
                                                  'passenger', '安检', 'airside', 'security screening',
                                                  'x-ray', 'xray', 'ct scanner', 'baggage screening',
                                                  'checkpoint', 'hold baggage')):
                        continue
                vid = ''
                m = _re.search(r'v=([A-Za-z0-9_-]{6,})', url)
                if m:
                    vid = m.group(1)
                score = 3 if country != '跨区域' else 0
                if any(v in low for v in VENDOR_HINTS) or handle.lower() in low:
                    score += 2
                if age_days <= 30:
                    score += 3
                elif age_days <= 120:
                    score += 2
                elif age_days <= 365:
                    score += 1
                results.append({
                    'video_url': url,
                    'title': title,
                    'publisher': handle,
                    'published_at': pub,
                    'observed_at': today.isoformat(),
                    'country': country,
                    'thumbnail_url': ('https://i.ytimg.com/vi/%s/hqdefault.jpg' % vid) if vid else '',
                    'note': 'YouTube 频道 %s 最新上传（RSS），用于跟踪该厂商/机场的旅检设备动态' % handle,
                    'evidence_urls': [url],
                    'components': [],
                    'relevance_type': '旅检视频',
                    'subtype': '旅检视频',
                    '_score': score,
                    '_age_days': age_days,
                })
            print(f'  频道 {handle} 候选累计 {len(results)}', flush=True)
    finally:
        if own:
            try:
                browser.close()
            except Exception:  # noqa: BLE001
                pass
            pw.stop()
    return results

def _country_of(text):
    low = (text or '').lower()
    for country, hints in ME_HINTS.items():
        for h in hints:
            if h in low:
                return country
    return '跨区域'


def fetch_youtube(queries, per_query=6, today=None, max_age_days=400, browser=None):
    """用浏览器跑 YouTube 搜索页，取真实标题、频道与发布时间。

    不用第三方 API，也不解析被 JS 拦住的 HTML；直接渲染搜索页读 DOM。
    """
    from datetime import date as _date
    today = today or _date.today()
    results = []
    own = browser is None
    if own:
        import os
        # 必须在 sync_playwright().start() 之前设置：驱动进程在 start 时继承环境变量
        if not os.environ.get('PLAYWRIGHT_BROWSERS_PATH'):
            for cand in (ROOT.parent / '.browsers', ROOT / '.browsers'):
                if cand.is_dir():
                    os.environ['PLAYWRIGHT_BROWSERS_PATH'] = str(cand)
                    break
        from playwright.sync_api import sync_playwright
        pw = sync_playwright().start()
        browser = pw.chromium.launch(headless=True, args=['--disable-blink-features=AutomationControlled', '--no-sandbox'])
    try:
        ctx = browser.new_context(viewport={'width': 1400, 'height': 900}, locale='en-US',
                                  user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                                             '(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36')
        ctx.add_cookies([{'name': 'CONSENT', 'value': 'YES+1', 'domain': '.youtube.com', 'path': '/'}])
        pg = ctx.new_page()
        for q in queries:
            try:
                pg.goto('https://www.youtube.com/results?search_query=' + q.replace(' ', '+'),
                        wait_until='domcontentloaded', timeout=45000)
                pg.wait_for_timeout(3500)
                rows = pg.evaluate("""() => {
                    const out = [];
                    document.querySelectorAll('ytd-video-renderer').forEach(el => {
                        const a = el.querySelector('a#video-title');
                        const meta = (el.innerText || '').split(String.fromCharCode(10));
                        const age = meta.find(x => /ago$/.test(x)) || '';
                        const channel = meta.find((x, i) => i > 2 && x && !/ago$/.test(x) && !/^[0-9]/.test(x) && x.length < 60) || '';
                        out.push({title: (el.querySelector('#video-title') || {}).innerText || '',
                                  href: a ? a.href : '', age: age, channel: channel,
                                  desc: meta[meta.length - 1] || ''});
                    });
                    return out;
                }""")
            except Exception as exc:  # noqa: BLE001
                print(f'  ! 查询失败 {q}: {type(exc).__name__}: {str(exc)[:200]}', flush=True)
                import traceback; traceback.print_exc()
                continue
            for r in rows[:per_query]:
                url = (r.get('href') or '').split('&')[0]
                if '/watch' not in url:
                    continue
                title = (r.get('title') or '').strip()
                low = (title + ' ' + (r.get('desc') or '')).lower()
                if not any(k in low for k in SCREEN_HIT):
                    continue
                if not has_project_signal(title + ' ' + (r.get('desc') or '')):
                    continue
                if any(k in low for k in EXPLAINER):
                    continue
                vid = ''
                m = re.search(r'v=([A-Za-z0-9_-]{6,})', url)
                if m:
                    vid = m.group(1)
                pub = _age_to_date(r.get('age'), today)
                if not pub:
                    continue
                age_days = (today - date.fromisoformat(pub)).days
                if age_days > max_age_days:
                    continue
                chan = (r.get('channel') or '')
                low_all = low + ' ' + chan.lower()
                if not any(k in low_all for k in PUBLISHER_OK):
                    continue
                country = _country_of(title + ' ' + (r.get('desc') or '') + ' ' + chan)
                score = 0
                if country != '跨区域':
                    score += 3
                if any(v in low for v in VENDOR_HINTS):
                    score += 2
                if any(a in low for a in AIRPORT_HINT):
                    score += 2
                if age_days <= 30:
                    score += 2
                elif age_days <= 120:
                    score += 1
                results.append({
                    'video_url': url,
                    'title': title,
                    'publisher': r.get('channel') or 'YouTube',
                    'published_at': pub,
                    'observed_at': today.isoformat(),
                    'country': country,
                    'thumbnail_url': ('https://i.ytimg.com/vi/%s/hqdefault.jpg' % vid) if vid else '',
                    'note': 'YouTube 搜索「%s」命中；页面显示发布时间 %s' % (q, r.get('age') or pub),
                    'evidence_urls': [url],
                    'components': [],
                    'relevance_type': '旅检视频',
                    'subtype': '旅检视频',
                    '_score': score,
                    '_age_days': age_days,
                })
            print(f'  搜索「{q}」命中 {len(rows)} 条，候选累计 {len(results)}', flush=True)
    finally:
        if own:
            try:
                browser.close()
            except Exception:  # noqa: BLE001
                pass
            pw.stop()
    # 同一条视频只留一条
    uniq = {}
    for it in results:
        k = video_key(it['video_url'])
        if k not in uniq or it['_score'] > uniq[k]['_score']:
            uniq[k] = it
    out = sorted(uniq.values(), key=lambda x: (-x['_score'], x['_age_days']))
    for it in out:
        it.pop('_score', None)
        it.pop('_age_days', None)
    return out

def video_key(url):
    """同一条视频只认一个 key：YouTube 取 v=，其余按域名+路径归一。"""
    u = (url or '').strip()
    m = re.search(r'(?:v=|youtu\.be/)([A-Za-z0-9_-]{6,})', u)
    if 'youtu' in u and m:
        return 'video:youtube:' + m.group(1)
    norm = re.sub(r'[?#].*$', '', u).rstrip('/').lower()
    norm = re.sub(r'^https?://(www\.)?', '', norm)
    return 'video:' + re.sub(r'[^a-z0-9]+', '-', norm)[:80]


# 标题里的「项目信号」不是关键词堆砌，而是「哪个机场/航站楼」+「什么安检设备」两件事
# 至少各出现一个；纯讲解、ASMR、游戏与 Vlog 一律不算线索，避免为凑下限放水。
NOISE = ('asmr', 'roleplay', 'relaxing', 'sleep', 'lofi', 'prank', 'gameplay',
         'how it works', 'see through', 'stop doing', 'tips', 'what happens',
         'can they see', 'do they see', 'you need to know', 'things you',
         'minecraft', 'fortnite', 'vlog', 'reaction')
EXPLAINER = ('how does', 'how do ', 'what is', 'explained', 'explainer', 'animation',
             'top 10', 'top 5', 'documentary', 'history of')
NEWS = ('open', 'opens', 'opened', 'install', 'installs', 'installed', 'launch', 'launches',
        'award', 'awarded', 'deploy', 'deploys', 'deliver', 'delivers', 'commission',
        'commissioned', 'upgrade', 'upgrades', 'expand', 'expansion', 'unveil', 'handover',
        'contract', 'signs', 'signed', 'test', 'tests', 'trial', 'trials', 'begin', 'begins',
        'new ', 'افتتاح', 'تشغيل', 'تركيب', 'توسعة', 'تطوير', 'جديد',
        'mise en service', 'installation', 'nouveau', 'kuruldu', 'devreye', 'açıldı', 'yeni',
        'εγκατάσταση', 'νέο', 'کردنەوە', 'دامەزراندن')
PLACE = ('airport', 'terminal', 'airside', 'landside', 'concourse', 'check-in hall',
         'baggage hall', ' departure', 'arrival',
         # 多语种：阿拉伯语 / 法语 / 土耳其语 / 希腊语 / 库尔德语
         'مطار', 'صالة', 'aéroport', 'havaliman', 'terminal', 'αεροδρόμιο', 'فڕۆکەخانە')
EQUIP = ('baggage', 'bag ', 'bags', 'screening', 'scanner', 'scan lane', 'x-ray', 'xray',
         'ct ', 'ct)', 'computed tomography', 'security lane', 'checkpoint', 'conveyor',
         'bhs', 'hold baggage', 'explosive', 'eds', 'edds', 'tray', 'reject', 'sortation',
         # 回框/旅检设备的多语种写法
         'صواني', 'ماسح', 'أشعة', 'فحص', 'bac', 'bacs', 'tapis', 'tepsi', 'tarayıcı',
         'δίσκ', 'έλεγχος', 'ακτίνες', 'سینی', 'پشکنین')

# 自动回框（ARS）单独判定：只要画面说的是机场里的托盘回流设备，即使标题没有
# 「安装/启用」这类动作词也算线索，否则阿语/土语标题会被英文规则误杀。
ARS_HIT = ('tray return', 'return system', 'tray handling', 'automatic tray',
           '自动回框', '回框', '回筐', '托盘回收',
           'إعادة الصواني', 'إرجاع الصواني', 'tepsi iade', 'tepsi geri',
           'retour des bacs', 'επιστροφή δίσκων', 'گەڕاندنەوەی سینی')


def has_project_signal(title):
    """True only when the title names a place and an equipment, and reads like news."""
    text = ' ' + re.sub(r'\s+', ' ', (title or '').lower()) + ' '
    if not text.strip():
        return False
    if any(w in text for w in NOISE):
        return False
    place = any(w in text for w in PLACE)
    equip = any(w in text for w in EQUIP)
    news = any(w in text for w in NEWS)
    if place and any(w in text for w in ARS_HIT):
        return True
    if any(w in text for w in EXPLAINER) and not news:
        return False
    return equip or (place and news)

def validate(items):
    """把候选视频整理成 import_curated 认识的条目，并挑出不合格的。"""
    ok, bad = [], []
    for raw in items:
        url = (raw.get('video_url') or raw.get('url') or '').strip()
        problems = []
        if not re.match(r'^https?://', url):
            problems.append('缺少视频地址')
        # 平台视频（YouTube/LinkedIn/Vimeo）与厂商官网视频都收：
        # 关键是能点开、能看见旅检场景，而不是限定在某个域名。
        country = raw.get('country')
        if country not in SOURCES['countries'] and country != '跨区域':
            problems.append('国家不在中东 12 国内')
        title = (raw.get('title') or '').strip()
        if len(title) < 6:
            problems.append('标题过短，无法判断内容')
        if not raw.get('publisher'):
            problems.append('缺少发布方（厂商/机场/媒体）')
        if not (raw.get('published_at') or raw.get('observed_at')):
            problems.append('缺少发布日期')
        if problems:
            bad.append({'title': title or url, 'url': url, 'problems': problems})
            continue
        details = {
            'video_url': url,
            'publisher': raw['publisher'],
            'note': raw.get('note') or '',
            'relevance_type': raw.get('relevance_type') or '旅检视频',
            'thumbnail_url': raw.get('thumbnail_url') or '',
            'project_url': raw.get('project_url') or '',
            'evidence_urls': raw.get('evidence_urls') or [url],
            'components': raw.get('components') or [],
            'scope_grade': 'explicit',
            # 只提示不拦截：厂商产品演示也算证据，但要在人读的时候一眼看出它偏「讲解」
            'weak_signal': bool(title) and not has_project_signal(title),
        }
        ok.append({
            'kind': 'video',
            'item_key': video_key(url),
            'country': country,
            'track': 'passenger',
            'subtype': raw.get('subtype') or '旅检视频',
            'title': title,
            'status': raw.get('status') or 'project_showcase',
            'source_url': url,
            'published_at': (raw.get('published_at') or raw.get('observed_at'))[:10],
            'first_seen': (raw.get('first_seen') or date.today().isoformat())[:10],
            'details': details,
        })
    return ok, bad


def main():
    ap = argparse.ArgumentParser(description='旅检视频线索：计划、校验、入库')
    ap.add_argument('--plan', action='store_true')
    ap.add_argument('--stats', action='store_true')
    ap.add_argument('--fetch', action='store_true', help='按今天的计划去 YouTube 抓候选视频')
    ap.add_argument('--query', default='', help='自定义检索词（逗号分隔），覆盖今日计划')
    ap.add_argument('--per-query', type=int, default=6)
    ap.add_argument('--min-days', type=int, default=400, help='默认收录近多少天发布的视频')
    ap.add_argument('--channels', type=int, default=12, help='本次抓多少个频道')
    ap.add_argument('--no-channels', action='store_true', help='只走搜索，不抓频道')
    ap.add_argument('--check', default='')
    ap.add_argument('--import', dest='do_import', default='')
    args = ap.parse_args()

    if args.fetch:
        pl = plan()
        queries = ([q.strip() for q in args.query.split(',') if q.strip()]
                   if args.query else pl['queries'])
        print(f'抓取 {len(queries)} 组检索词（每天上限 {DAILY_MIN} 条）', flush=True)
        items = []
        if not args.no_channels:
            pool = []
            for key in ('operators', 'media', 'vendors'):
                for it in SOURCES.get(key, []):
                    h = it['youtube'].rstrip('/').split('/')[-1]
                    if h not in pool:
                        pool.append(h)
            # 厂商与媒体频道每天固定带两个（它们才有设备/报道类内容），
            # 机场与航司频道按日轮换，避免天天只抓同样几个。
            from datetime import date as _date
            n = _date.today().toordinal()
            vendors = [it['youtube'].rstrip('/').split('/')[-1] for it in SOURCES.get('vendors', [])]
            media = [it['youtube'].rstrip('/').split('/')[-1] for it in SOURCES.get('media', [])]
            airports = [it['youtube'].rstrip('/').split('/')[-1] for it in SOURCES.get('operators', [])]
            fixed = vendors[n % max(len(vendors), 1):n % max(len(vendors), 1)] + vendors[:n % max(len(vendors), 1)]
            fixed = fixed[:2] + media[n % max(len(media), 1):][:1] + media[:n % max(len(media), 1)][:1]
            rest = airports[n % max(len(airports), 1):] + airports[:n % max(len(airports), 1)]
            handles = []
            for h in fixed + rest:
                if h not in handles:
                    handles.append(h)
            handles = handles[:args.channels]
            print(f'抓取 {len(handles)} 个频道的最新上传', flush=True)
            try:
                items += fetch_channel_uploads(handles, max_age_days=args.min_days)
            except Exception as exc:  # noqa: BLE001
                print(f'  ! 频道抓取异常: {type(exc).__name__}: {exc}')
        items += fetch_youtube(queries, per_query=args.per_query, max_age_days=args.min_days)
        seen_in_db = set()
        try:
            import storage
            storage.init()
            with storage.db() as con:
                rows = storage.records(con, "SELECT item_key FROM curated_items WHERE kind='video'")
            seen_in_db = {r['item_key'] for r in rows}
        except Exception as exc:  # noqa: BLE001
            print(f'  (读历史去重失败: {type(exc).__name__})')
        fresh = [it for it in items if video_key(it['video_url']) not in seen_in_db]
        # 当天文件累积：多跑几轮检索不丢已抓到的候选
        path = ROOT / f"videos-{pl['date']}.json"
        merged = list(fresh)
        if path.exists():
            try:
                old = json.loads(path.read_text(encoding='utf-8'))
                have = {video_key(x['video_url']) for x in old.get('items', [])}
                merged = old.get('items', []) + [x for x in fresh if video_key(x['video_url']) not in have]
            except Exception:  # noqa: BLE001
                merged = list(fresh)
        out = {'date': pl['date'], 'generated_at': pl['date'], 'queries': queries,
               'fetched': len(items), 'new': len(merged), 'items': merged}
        path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'抓到 {len(items)} 条，其中库中没有的 {len(fresh)} 条 -> {path.name}')
        for it in fresh[:12]:
            print(f"  · [{it['country']}] {it['title'][:56]} ({it['publisher']}, {it['published_at']})")
        return 0 if fresh else 1

    if args.plan or (not args.check and not args.do_import and not args.stats):
        print(json.dumps(plan(), ensure_ascii=False, indent=1))
        return 0

    import storage
    storage.init()

    if args.stats:
        with storage.db() as con:
            rows = storage.records(con, "SELECT first_seen, COUNT(*) c FROM curated_items "
                                        "WHERE kind='video' GROUP BY first_seen ORDER BY first_seen DESC LIMIT 14")
            today_n = con.execute("SELECT COUNT(*) FROM curated_items WHERE kind='video' AND first_seen=?",
                                  (storage.today(),)).fetchone()[0]
        print(f'今日新增旅检视频 {today_n} 条（下限 {DAILY_MIN} 条）')
        for r in rows:
            print(f"  {r['first_seen']}  {r['c']} 条")
        return 0

    path = Path(args.check or args.do_import)
    if not path.is_absolute():
        path = ROOT / path
    payload = json.loads(path.read_text(encoding='utf-8'))
    items = payload.get('items') if isinstance(payload, dict) else payload
    ok, bad = validate(items or [])
    print(f'可入库 {len(ok)} 条 / 不合格 {len(bad)} 条')
    for b in bad:
        print(f"  ✗ {b['title'][:50]} -> {'；'.join(b['problems'])}")
    for o in ok:
        flag = '⚠' if o['details'].get('weak_signal') else '✓'
        print(f"  {flag} [{o['country']}] {o['title'][:56]}  ({o['details']['publisher']})")
    weak = [o for o in ok if o['details'].get('weak_signal')]
    if weak:
        print(f'提示：{len(weak)} 条标题看不出具体机场/设备项目（偏讲解或产品演示），入库保留但需人工判断。')
    if args.do_import and ok:
        res = storage.import_curated({'items': ok})
        print(f"已入库 {res['updated']} 条")
        if res['updated'] < DAILY_MIN:
            print(f'注意：今日视频 {res["updated"]} 条，低于每日下限 {DAILY_MIN} 条，继续补搜。')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
