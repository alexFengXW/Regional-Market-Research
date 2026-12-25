"""SQLite persistence and idempotent daily imports for the airport resource radar."""
import hashlib
import json
import re
import sqlite3
import bhs_taxonomy as bhs
import regions
from datetime import date, datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'radar.sqlite3'
TZ = ZoneInfo('Asia/Shanghai')
COUNTRIES = ('叙利亚','黎巴嫩','伊拉克','约旦','科威特','沙特阿拉伯','巴林','卡塔尔','阿联酋','阿曼','也门','埃及','土耳其','跨区域')
CATEGORIES = ('招标','项目','战略','局势','经济','行业','概况','历史')
EDITABLE = ('country','category','title','url','purpose','access','frequency','priority','summary','summary_status','source_published_at','evidence_url','source_type','is_active','bhs_scope','bhs_components','bhs_note','section','stage')

def now():
    return datetime.now(TZ).isoformat(timespec='seconds')

def today():
    return datetime.now(TZ).date().isoformat()

def db():
    con = sqlite3.connect(DB, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    con.execute('PRAGMA journal_mode=WAL')
    return con

def init():
    with db() as con:
        con.executescript('''
        CREATE TABLE IF NOT EXISTS resources (
          id INTEGER PRIMARY KEY, country TEXT NOT NULL, category TEXT NOT NULL,
          title TEXT NOT NULL, url TEXT NOT NULL UNIQUE, purpose TEXT NOT NULL,
          access TEXT NOT NULL, frequency TEXT NOT NULL, priority TEXT NOT NULL,
          origin TEXT NOT NULL, source_type TEXT NOT NULL, summary TEXT NOT NULL,
          summary_status TEXT NOT NULL, source_published_at TEXT,
          evidence_url TEXT, checked_at TEXT, last_change_at TEXT,
          last_check_outcome TEXT NOT NULL DEFAULT 'pending',
          is_active INTEGER NOT NULL DEFAULT 1,
          bhs_scope TEXT NOT NULL DEFAULT 'unclassified',
          bhs_components TEXT NOT NULL DEFAULT '[]',
          bhs_note TEXT NOT NULL DEFAULT '',
          section TEXT NOT NULL DEFAULT 'unclassified',
          stage TEXT NOT NULL DEFAULT 'unknown',
          region TEXT NOT NULL DEFAULT 'me13',
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL, added_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS events (
          id INTEGER PRIMARY KEY, resource_id INTEGER NOT NULL REFERENCES resources(id),
          kind TEXT NOT NULL, headline TEXT NOT NULL, detail TEXT NOT NULL,
          evidence_url TEXT, published_at TEXT, observed_at TEXT NOT NULL,
          event_key TEXT NOT NULL UNIQUE
        );
        CREATE INDEX IF NOT EXISTS events_observed ON events(observed_at DESC);
        CREATE TABLE IF NOT EXISTS runs (
          id INTEGER PRIMARY KEY, run_date TEXT NOT NULL, created_at TEXT NOT NULL,
          changed_count INTEGER NOT NULL, unchanged_count INTEGER NOT NULL,
          blocked_count INTEGER NOT NULL, discovered_count INTEGER NOT NULL,
          note TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS tracked_items (
          item_key TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL,
          country TEXT NOT NULL, track TEXT NOT NULL, status TEXT NOT NULL,
          source_url TEXT, published_at TEXT, details_json TEXT NOT NULL DEFAULT '',
          tracked_at TEXT NOT NULL, note TEXT
        );
        CREATE TABLE IF NOT EXISTS curated_items (
          id INTEGER PRIMARY KEY, kind TEXT NOT NULL, item_key TEXT NOT NULL UNIQUE,
          linked_resource_id INTEGER REFERENCES resources(id), country TEXT NOT NULL,
          track TEXT NOT NULL, subtype TEXT NOT NULL, title TEXT NOT NULL,
          status TEXT NOT NULL, source_url TEXT NOT NULL, published_at TEXT,
          observed_at TEXT NOT NULL, details_json TEXT NOT NULL,
          first_seen TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS curated_kind_country ON curated_items(kind,country);
        CREATE TABLE IF NOT EXISTS link_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL,
            target TEXT,
            reason TEXT NOT NULL,
            note TEXT,
            reported_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            attempts INTEGER NOT NULL DEFAULT 0,
            last_checked_at TEXT,
            last_error TEXT,
            resolution TEXT
        );
        CREATE INDEX IF NOT EXISTS link_reports_open ON link_reports(status,url);
        CREATE TABLE IF NOT EXISTS country_profiles (
            iso TEXT PRIMARY KEY,
            name_zh TEXT NOT NULL,
            name_en TEXT,
            payload TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS removed_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL,
            target TEXT,
            reason TEXT,
            replacement_url TEXT,
            note TEXT,
            removed_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS curated_removed (
            item_key TEXT PRIMARY KEY,
            payload TEXT NOT NULL,
            reason TEXT,
            removed_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tender_access (
          resource_id INTEGER PRIMARY KEY REFERENCES resources(id),
          status TEXT NOT NULL CHECK(status IN ('list','partial','blocked')),
          observed_at TEXT NOT NULL, method TEXT NOT NULL,
          note TEXT NOT NULL, evidence_url TEXT NOT NULL,
          sample_title TEXT, sample_date TEXT, sample_deadline TEXT
        );
        CREATE TABLE IF NOT EXISTS captcha_queue (
          url TEXT PRIMARY KEY,
          resource_id INTEGER,
          title TEXT NOT NULL DEFAULT '',
          country TEXT NOT NULL DEFAULT '',
          http_status INTEGER,
          note TEXT NOT NULL DEFAULT '',
          status TEXT NOT NULL DEFAULT 'pending',
          first_seen TEXT NOT NULL,
          last_seen TEXT NOT NULL,
          resolved_at TEXT
        );
        CREATE TABLE IF NOT EXISTS source_links (
          owner_kind TEXT NOT NULL, owner_key TEXT NOT NULL,
          role TEXT NOT NULL, url TEXT NOT NULL, canonical_url TEXT NOT NULL,
          PRIMARY KEY(owner_kind,owner_key,role,url)
        );
        CREATE INDEX IF NOT EXISTS source_links_canonical ON source_links(canonical_url);
        ''')
        columns={r['name'] for r in con.execute('PRAGMA table_info(resources)')}
        for name,ddl in [('bhs_scope',"TEXT NOT NULL DEFAULT 'unclassified'"),
                         ('bhs_components',"TEXT NOT NULL DEFAULT '[]'"),
                         ('bhs_note',"TEXT NOT NULL DEFAULT ''"),
                         ('section',"TEXT NOT NULL DEFAULT 'unclassified'"),
                         ('stage',"TEXT NOT NULL DEFAULT 'unknown'")]:
            if name not in columns: con.execute(f'ALTER TABLE resources ADD COLUMN {name} {ddl}')
        if con.execute('SELECT COUNT(*) FROM resources').fetchone()[0] == 0:
            rows = json.loads((ROOT/'seed.json').read_text(encoding='utf-8'))
            for row in rows:
                keys = tuple(row)
                con.execute(f"INSERT INTO resources ({','.join(keys)}) VALUES ({','.join('?'*len(keys))})",tuple(row.values()))
                if row['origin'] in ('每日发现','人工维护'):
                    headline='首版新发现的官方链接' if row['origin']=='每日发现' else '人工新增BHS来源'
                    con.execute('INSERT INTO events(resource_id,kind,headline,detail,evidence_url,published_at,observed_at,event_key) VALUES (?,?,?,?,?,?,?,?)',
                                (row['id'],'new_source',headline,row['summary'],row['evidence_url'] or row['url'],
                                 row['source_published_at'],row['added_at'],'new:'+row['url']))
        for row in con.execute("SELECT * FROM resources WHERE bhs_scope='unclassified'").fetchall():
            scope,components,note,active=bhs.classify(row)
            con.execute('UPDATE resources SET bhs_scope=?,bhs_components=?,bhs_note=?,is_active=? WHERE id=?',
                        (scope,json.dumps(components,ensure_ascii=False),note,active,row['id']))
        # The Yemen notice was previously filed as a generic project. Its source
        # explicitly calls it a tender, and the bid window ended in 2025.
        con.execute("UPDATE resources SET category='招标' WHERE id=84 AND category='项目'")
        for row in con.execute("SELECT * FROM resources WHERE section='unclassified'").fetchall():
            section=bhs.section_for(row['category'],row['bhs_scope'])
            stage=bhs.KNOWN_STAGES.get(row['id'],bhs.stage_for(section,row['bhs_scope']))
            con.execute('UPDATE resources SET section=?,stage=? WHERE id=?',(section,stage,row['id']))
        # 首次发现日期：今日更新只认它，observed_at 可能被重复导入刷新。
        ccols = {r[1] for r in con.execute('PRAGMA table_info(curated_items)')}
        if 'first_seen' not in ccols:
            con.execute("ALTER TABLE curated_items ADD COLUMN first_seen TEXT NOT NULL DEFAULT ''")
        con.execute("UPDATE curated_items SET first_seen=substr(COALESCE(NULLIF(observed_at,''),updated_at),1,10) WHERE first_seen='' OR first_seen IS NULL")
        # Region dimension: created for databases that predate it, then backfilled so
        # every existing row carries an explicit region instead of an implicit one.
        cols={r[1] for r in con.execute('PRAGMA table_info(resources)')}
        if 'region' not in cols:
            con.execute("ALTER TABLE resources ADD COLUMN region TEXT NOT NULL DEFAULT 'me13'")
        for row in con.execute("SELECT id,country,region FROM resources WHERE region='' OR region IS NULL"):
            con.execute('UPDATE resources SET region=? WHERE id=?',(regions.region_of(row['country']),row['id']))
        sync_source_links(con)

def _feed_item(x, accent, label, cta, note=None):
    d = x.get('details') or {}
    title = (x['title'] or '')[:90]
    text = note or d.get('note') or d.get('latest_title') or d.get('summary') or ''
    return {'key': x['item_key'], 'kind': x['kind'], 'accent': accent,
            'country': x['country'], 'title': title,
            'note': re.sub(r'\s+', ' ', str(text))[:180],
            'url': d.get('official_notice_url') or x.get('source_url') or '',
            'image_source': x.get('source_url') or d.get('official_notice_url') or '',
            'cta': cta, 'date': (x.get('published_at') or x.get('observed_at') or '')[:10],
            'label': label, 'status': x.get('status') or '',
            'publisher': d.get('publisher') or ''}


BHS_FEED_RE = re.compile(
    r'(baggage|\bbhs\b|\bhbs\b|\bcbis\b|screening|x-?ray|\bct\b|\beds\b|carousel|'
    r'conveyor|sortation|reclaim|jetway|行李|安检|旅检|托运|分拣)', re.I)
EXPANSION_RE = re.compile(r'(expansion|expand|upgrade|renovat|refurbish|new terminal|terminal [0-9]|'
                          r'master plan|greenfield|扩建|扩容|翻新|改造|新建航站楼|航站楼)', re.I)
DEAD_STATUS = ('outside_scope', 'closed', 'cancelled', 'awarded', 'delivered', 'excluded')


def _feed_relevant(item):
    """Only BHS / passenger-screening items belong in the today rail.

    The rail is the "open this now" surface: a car-rental tender or a staff
    canteen EOI that merely lives on an airport procurement portal is noise,
    however fresh it is.
    """
    d = item.get('details') or {}
    if d.get('scope_grade') in ('excluded', 'background'):
        return False
    if item.get('status') in DEAD_STATUS:
        return False
    blob = ' '.join(str(v) for v in (
        item.get('title'), d.get('note'), item.get('subtype'), d.get('latest_title'),
        d.get('airport'), ' '.join(d.get('components') or []),
        ' '.join(d.get('parts') or []),
    ) if v)
    # 招标只收公告本身写明 BHS / 旅客（含随身行李）安检设备的条目。
    # 机场电梯、Local DCS、语音通信、玻璃隔断、护照查验亭等设施/运营标，
    # 即使同属一个机场，也不进入招标页。
    if item.get('kind') == 'tender_notice':
        if d.get('scope_grade') != 'explicit':
            return False
    if not BHS_FEED_RE.search(blob):
        return False
    if item.get('track') == 'general':
        return False
    return True


def _expansion_relevant(item):
    """Leads scope also takes airport works that never spell out BHS."""
    d = item.get('details') or {}
    if d.get('scope_grade') in ('excluded', 'background'):
        return False
    if item.get('status') in DEAD_STATUS:
        return False
    # 招标只看公告本身写明的设备范围：塔台屋面、玻璃隔断、银行网点这类
    # 机场工程即使业主同一家，也不属于行李/安检设备。
    if item.get('kind') == 'tender_notice' and d.get('scope_grade') != 'explicit':
        return False
    blob = ' '.join(str(v) for v in (item.get('title'), d.get('note'), d.get('airport'),
                                     d.get('latest_title')) if v)
    return bool(EXPANSION_RE.search(blob))


def today_feed(con, scope='home', limit=None, on_day=None):
    """今日更新：只收「当天第一次进库」的条目。

    以前按 published_at 取近 90 天/近 3 天，结果同一条线索连续几天挂在首页。
    现在以 first_seen 为准：今天新进库的才进 rail，昨天及更早的一律下沉到
    archive_feed()，由页面底部统计区按日期展示。on_day 用于回放某一天
    （归档区复用它生成历史分日视图）。
    """
    from datetime import date, timedelta
    today_s = today()
    day_s = (on_day or today_s)[:10]

    def is_new(x):
        return (x.get('first_seen') or '')[:10] == day_s

    def cut(days):
        return (date.fromisoformat(today_s) - timedelta(days=days)).isoformat()

    rows = []
    for r in con.execute('SELECT * FROM curated_items'):
        item = dict(r)
        try:
            item['details'] = json.loads(item.pop('details_json') or '')
        except Exception:  # noqa: BLE001
            item['details'] = {}
        rows.append(item)

    def pub(x):
        return (x.get('published_at') or '')[:10]

    feed, seen = [], set()

    def add(item):
        if item['key'] in seen or not item['url']:
            return
        seen.add(item['key'])
        feed.append(item)

    def add_tenders():
        # 招标页看“当前在招”，不只看“今天第一次进库”；归档仍按 first_seen 分日。
        open_only = scope == 'tenders' and on_day is None
        for x in sorted(rows, key=lambda v: (v['details'].get('deadline') or '9999')):
            if x['kind'] != 'tender_notice' or x['status'] not in ('open', 'candidate'):
                continue
            if not open_only and not is_new(x):
                continue
            dl = (x['details'].get('deadline') or '')[:10]
            if not dl or dl < today_s or not _feed_relevant(x):
                continue
            label = ('BHS/旅检 · 待核 · 截止 ' if x['status'] == 'candidate'
                     else '开放招标 · 截止 ') + dl
            add(_feed_item(x, 'tender', label, '查看原公告'))

    def add_leads(days=90):
        for x in sorted(rows, key=lambda v: pub(v), reverse=True):
            if x['kind'] != 'lead_opportunity' or not is_new(x):
                continue
            if x['status'] not in ('tracking', 'monitor', 'planning', 'awarded', 'renewed', 'delivered'):
                continue
            if pub(x) < cut(days):
                continue
            if _feed_relevant(x):
                add(_feed_item(x, 'lead', '项目线索 · ' + pub(x), '查看项目与联系'))
            elif scope == 'leads' and _expansion_relevant(x):
                add(_feed_item(x, 'lead', '扩建/翻新线索 · 范围待核 · ' + pub(x), '查看项目与联系'))

    def add_portals():
        for x in sorted(rows, key=lambda v: (v.get('observed_at') or ''), reverse=True):
            if x['kind'] != 'portal_update' or not is_new(x):
                continue
            dl = (x['details'].get('deadline') or '')[:10]
            if dl and dl < today_s:
                continue
            if _feed_relevant(x):
                add(_feed_item(x, 'portal', '采购入口 · ' + pub(x), '查看入口'))

    def add_news(days=3):
        for x in sorted(rows, key=lambda v: pub(v), reverse=True):
            if x['kind'] != 'country_news' or not is_new(x):
                continue
            label = '跨国动态 · ' + pub(x) if x['details'].get('cross_border') else '国别要闻 · ' + pub(x)
            add(_feed_item(x, 'news', label, '查看原文'))

    def add_videos():
        for x in sorted(rows, key=lambda v: pub(v), reverse=True):
            if x['kind'] != 'video' or not is_new(x):
                continue
            d = x['details'] or {}
            if not (d.get('video_url') or x['source_url']):
                continue
            add(_feed_item(x, 'news', '旅检视频 · ' + pub(x), '观看视频'))

    def add_history(days=180):
        for x in sorted(rows, key=lambda v: pub(v), reverse=True):
            if x['kind'] != 'historical_project' or not is_new(x):
                continue
            d = x['details'] or {}
            if not (d.get('components') or d.get('supplier')):
                continue
            add(_feed_item(x, 'news', '装机证据 · ' + pub(x), '查看装机与合同'))

    # 旅检视频不进「今日更新」：视频统一在下方的「旅检 · 视频线索」区展示，
    # 否则每天 10 条视频会把真正的线索/招标挤下首屏。
    if scope == 'leads':
        add_leads()
    elif scope == 'tenders':
        add_tenders(); add_portals()
    elif scope == 'economy':
        add_news()
    elif scope == 'history':
        add_history()
    else:
        add_tenders(); add_leads(); add_news(); add_portals()
    return feed[:limit] if limit else feed



def archive_feed(con, scope='home', days=14):
    """昨天及更早的今日更新，按日期下沉，供页面底部统计区展示。

    与 today_feed 共用同一套相关性闸门，唯一区别是不再要求 first_seen 是今天，
    因此归档里的条目和它们上首页那天看到的内容完全一致。
    """
    from datetime import date, timedelta
    out = []
    base = date.fromisoformat(today())
    for i in range(1, days + 1):
        d = (base - timedelta(days=i)).isoformat()
        items = today_feed(con, scope, on_day=d)
        if items:
            out.append({'date': d, 'count': len(items), 'items': items})
    return out

def records(con, sql, args=()):
    return [dict(r) for r in con.execute(sql,args).fetchall()]

THUMB_DIR = Path(__file__).resolve().parent / 'thumbs'

def cached_thumb(key):
    """Reuse a thumbnail already fetched for the rail; never fetch during rebuild."""
    try:
        name = hashlib.sha1(str(key).encode('utf-8')).hexdigest()[:12] + '.jpg'
    except Exception:  # noqa: BLE001
        return None
    return f'thumbs/{name}' if (THUMB_DIR / name).exists() else None

def record_challenges(items):
    """把被 Cloudflare / 验证码拦下的来源记进库。

    平台自身要能看见「待你过验证」——不能只在报告里说一句，也不能等用户
    自己去翻日志。url 作主键：同一来源重复出现只更新状态，不刷日期。
    """
    init()
    if not items:
        return {'recorded': 0}
    with db() as con:
        n = 0
        for it in items:
            url = (it.get('url') or '').strip()
            if not url:
                continue
            con.execute(
                """INSERT INTO captcha_queue(url,resource_id,title,country,http_status,note,status,first_seen,last_seen)
                   VALUES(?,?,?,?,?,?,'pending',?,?)
                   ON CONFLICT(url) DO UPDATE SET
                     resource_id=excluded.resource_id,title=excluded.title,country=excluded.country,
                     http_status=excluded.http_status,note=excluded.note,last_seen=excluded.last_seen,
                     status=CASE WHEN captcha_queue.status='resolved' THEN 'pending' ELSE captcha_queue.status END""",
                (url, it.get('resource_id'), it.get('title') or '', it.get('country') or '',
                 it.get('http'), it.get('note') or '', today(), now()))
            n += 1
    return {'recorded': n}


def pending_challenges(con=None):
    """还在等人过验证的来源清单（平台顶部提醒 + 人工回扫用）。"""
    init()
    def _run(c):
        return records(c, "SELECT * FROM captcha_queue WHERE status='pending' "
                           "ORDER BY COALESCE(resource_id,9999), first_seen, url")
    if con is not None:
        return _run(con)
    with db() as c:
        return _run(c)


def resolve_challenges(urls):
    """人工过完验证的来源标记为 resolved，平台提醒同步减少。"""
    init()
    urls = [u for u in (urls or []) if u]
    if not urls:
        return {'resolved': 0}
    with db() as con:
        n = 0
        for u in urls:
            cur = con.execute("UPDATE captcha_queue SET status='resolved', resolved_at=? "
                              "WHERE url=?", (now(), u))
            n += cur.rowcount or 0
    return {'resolved': n}

def state(include_archived=False):
    init()
    with db() as con:
        resources = records(con,'SELECT * FROM resources '+('' if include_archived else 'WHERE is_active=1 ')+'ORDER BY id')
        # Keep same-day closure/archive events in the daily feed even though the
        # retired source is no longer part of the active resource cards.
        events = records(con,'SELECT e.*,r.title AS resource_title,r.country,r.category,r.bhs_scope,r.section,r.is_active AS resource_active FROM events e JOIN resources r ON r.id=e.resource_id WHERE e.observed_at>=? ORDER BY e.observed_at DESC,e.id DESC LIMIT 80',(today()+'T',))
        runs = records(con,'SELECT * FROM runs ORDER BY id DESC LIMIT 10')
        all_events = con.execute("SELECT COUNT(*) FROM events e WHERE e.observed_at>=? AND e.kind='material'",(today()+'T',)).fetchone()[0]
        reports = report_summary(con)
        curated = records(con,'SELECT * FROM curated_items ORDER BY kind,published_at DESC,id DESC')
        for item in curated:
            item['details']=json.loads(item.pop('details_json'))
        tracked = records(con,'SELECT * FROM tracked_items ORDER BY tracked_at DESC')
        for item in tracked:
            try:
                item['details']=json.loads(item.pop('details_json') or '')
            except ValueError:
                item['details']={}
            item['item_key']=item['item_key']
            item['effective_status'],item['status_note']=effective_status(item)
            item['evidence_age_days'],item['stale']=evidence_age(item)
            item['thumb']=cached_thumb(item['item_key'])
        tender_access = records(con,'''SELECT a.* FROM tender_access a JOIN resources r ON r.id=a.resource_id
                                       WHERE r.is_active=1 AND r.section='tender' ORDER BY a.resource_id''')
        challenges = pending_challenges(con)
    return {'resources':resources,'events_today':events,'runs':runs,
            'curated':curated,'tender_access':tender_access,
            'today_feed':today_feed(con,'home'),
            'feeds':{k:today_feed(con,k) for k in ('home','leads','tenders','economy','history')},
            'archives':{k:archive_feed(con,k) for k in ('home','leads','tenders','economy','history')},
            'challenges':{'pending':len(challenges),'items':challenges},
            'server_date':today(),'generated_at':now(),'today_changes':all_events,'reports':reports,
            'countries':country_profiles(),
            'tracked':tracked,
            'timezone':'Asia/Shanghai'}

def close_expired():
    """Persist the deadline rule: a passed tender is closed, not a candidate."""
    init()
    today_s = today()
    changed = []
    with db() as con:
        rows = records(con, "SELECT item_key,status,details_json FROM curated_items WHERE kind='tender_notice'")
        for row in rows:
            d = json.loads(row['details_json'] or '')
            dl = (d.get('deadline') or '')[:10]
            if dl and dl < today_s and row['status'] not in ('closed', 'cancelled', 'awarded', 'outside_scope'):
                d['status_note'] = '截止 ' + dl + ' 已过，按截止日规则置为已截止'
                d['closed_by_rule_at'] = now()
                con.execute("UPDATE curated_items SET status='closed',details_json=? WHERE item_key=?",
                            (json.dumps(d, ensure_ascii=False), row['item_key']))
                changed.append(row['item_key'])
    return {'closed': len(changed), 'items': changed}


def evidence_age(item, day=None):
    """How long since the source itself moved -- a 18-month-old lead is a档案, not a lead."""
    if item.get('kind') not in ('lead_opportunity', 'tender_notice'):
        return None, False
    day = day or date.today()
    raw = (item.get('published_at') or item.get('observed_at') or '')[:10]
    try:
        then = date.fromisoformat(raw)
    except ValueError:
        return None, False
    days = (day - then).days
    return days, days > 365


def _deadline_of(item):
    d = item.get('details') or {}
    return (d.get('deadline') or '')[:10]


def effective_status(item, day=None):
    """Deadline is a fact; status is an opinion that goes stale.

    A tender whose closing date already passed cannot still be "candidate" or
    "open", whatever the record says. Projects (lead_opportunity) keep their
    project status -- the airport is still being built after a bid closes.
    """
    day = day or today()
    status = (item.get('status') or '').strip()
    if item.get('kind') != 'tender_notice':
        return status, ''
    if status in ('closed', 'cancelled', 'awarded'):
        return status, ''
    dl = _deadline_of(item)
    if dl and dl < day:
        return 'closed', '截止 ' + dl + ' 已过'
    return status, ''


CURATED_KINDS = {'country_news','tender_notice','portal_update','project_contact','historical_project','lead_opportunity','video'}
CURATED_TRACKS = {'bhs','passenger','general'}

def import_curated(payload):
    """Upsert reviewed, evidence-linked research without changing daily resource checks."""
    init()
    if not isinstance(payload,dict) or not isinstance(payload.get('items'),list):
        raise ValueError('整理资料必须是包含 items 数组的 JSON 对象')
    if len(payload['items'])>300: raise ValueError('单次最多整理300条')
    updated=0
    with db() as con:
        for row in payload['items']:
            if not isinstance(row,dict): raise ValueError('每项须为对象')
            for key in ('kind','item_key','country','track','subtype','title','status','source_url','details'):
                if not row.get(key): raise ValueError('缺少整理资料字段: '+key)
            if row['kind'] not in CURATED_KINDS or row['track'] not in CURATED_TRACKS:
                raise ValueError('整理资料类型或方向无效')
            if row['country'] not in COUNTRIES: raise ValueError('整理资料国家无效')
            valid_url(row['source_url'])
            details=row['details']
            if not isinstance(details,dict): raise ValueError('details 须为对象')
            for field in ('evidence_urls','contact_url','video_url','thumbnail_url'):
                urls=details.get(field,[])
                if not isinstance(urls,list): urls=[urls] if urls else []
                for url in urls: valid_url(url)
            rid=row.get('linked_resource_id')
            if rid is not None and not con.execute('SELECT 1 FROM resources WHERE id=?',(rid,)).fetchone():
                raise ValueError('关联资源不存在: '+str(rid))
            if row['kind']=='tender_notice' and row['status']=='open':
                if not details.get('official_notice_url') or not details.get('deadline'):
                    raise ValueError('开放招标须有官方公告和截止日期')
                valid_url(details['official_notice_url'])
            # first_seen 是「这条第一次进库是哪天」，只写一次；后续重导入不得刷新，
            # 否则旧线索会反复出现在今日更新里。补历史数据时由导入方显式给 first_seen。
            first_seen=(row.get('first_seen') or (row.get('observed_at') or today()))[:10]
            observed=row.get('observed_at') or today()
            values=(row['kind'],row['item_key'],rid,row['country'],row['track'],row['subtype'],row['title'],row['status'],row['source_url'],row.get('published_at'),observed,json.dumps(details,ensure_ascii=False,sort_keys=True),first_seen)
            old=con.execute('SELECT kind,item_key,linked_resource_id,country,track,subtype,title,status,source_url,published_at,observed_at,details_json,first_seen FROM curated_items WHERE item_key=?',(row['item_key'],)).fetchone()
            if old and tuple(old)==values: continue
            con.execute('''INSERT INTO curated_items(kind,item_key,linked_resource_id,country,track,subtype,title,status,source_url,published_at,observed_at,details_json,first_seen,updated_at)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(item_key) DO UPDATE SET
                           kind=excluded.kind,linked_resource_id=excluded.linked_resource_id,country=excluded.country,
                           track=excluded.track,subtype=excluded.subtype,title=excluded.title,status=excluded.status,
                           source_url=excluded.source_url,published_at=excluded.published_at,observed_at=excluded.observed_at,
                           details_json=excluded.details_json,updated_at=excluded.updated_at''',values+(now(),))
            updated+=1
        sync_source_links(con)
    return {'updated':updated,'submitted':len(payload['items'])}

REPORT_REASONS = {'dead':'打不开 / 404','denied':'访问被拒绝 / 403','login':'需要登录或验证','moved':'跳到无关页面','stale':'内容过期 / 与描述不符'}

def add_report(url, target='', reason='dead', note=''):
    """User-submitted broken-link feedback. Kept out of curated_items on purpose."""
    init()
    url = (url or '').strip()
    if not re.match(r'^https?://', url):
        raise ValueError('链接格式不正确')
    if reason not in REPORT_REASONS:
        raise ValueError('问题类型无效')
    with db() as con:
        recent = con.execute("SELECT id FROM link_reports WHERE url=? AND status IN ('open','retry','needs_manual') AND reported_at>?",
                             (url, (now()[:13]))).fetchone()
        if recent:
            return {'id': recent['id'], 'duplicate': True}
        cur = con.execute('INSERT INTO link_reports(url,target,reason,note,reported_at) VALUES (?,?,?,?,?)',
                          (url, target or '', reason, (note or '').strip()[:500], now()))
        return {'id': cur.lastrowid, 'duplicate': False}

def report_summary(con=None):
    own = con is None
    if own:
        init(); con = sqlite3.connect(str(DB)); con.row_factory = sqlite3.Row
    try:
        rows = con.execute("SELECT url,COUNT(*) n FROM link_reports WHERE status!='resolved' GROUP BY url").fetchall()
        total = con.execute("SELECT COUNT(*) FROM link_reports WHERE status IN ('open','retry','needs_manual')").fetchone()[0]
        fixed = con.execute("SELECT COUNT(*) FROM link_reports WHERE status='resolved'").fetchone()[0]
        return {'open_urls': {r['url']: r['n'] for r in rows}, 'open': total, 'resolved': fixed}
    finally:
        if own: con.close()

def open_reports():
    init()
    with db() as con:
        return records(con, "SELECT * FROM link_reports WHERE status IN ('open','retry','needs_manual') ORDER BY url,id")

def close_report(report_id, status, error='', resolution=''):
    with db() as con:
        con.execute('UPDATE link_reports SET status=?,attempts=attempts+1,last_checked_at=?,last_error=?,resolution=? WHERE id=?',
                    (status, now(), (error or '')[:300], resolution, report_id))

def curated_by_url(url):
    """Curated items that lean on a URL, either as source or as supporting evidence."""
    init()
    with db() as con:
        rows = records(con, 'SELECT * FROM curated_items')
    hits = []
    for row in rows:
        d = json.loads(row.pop('details_json'))
        urls = [row.get('source_url')] + list(d.get('evidence_urls') or [])
        if url in [u for u in urls if u]:
            row['details'] = d
            hits.append(row)
    return hits

def replacement_candidates(country, dead_url, limit=8):
    init()
    with db() as con:
        return records(con, """SELECT id,title,url,country,section,summary,last_check_outcome
                               FROM resources WHERE is_active=1 AND country=? AND url<>?
                               AND COALESCE(last_check_outcome,'')='ok'
                               ORDER BY priority DESC, id LIMIT ?""", (country, dead_url, limit))

def resource_by_url(url):
    init()
    with db() as con:
        row = con.execute('SELECT id FROM resources WHERE url=? LIMIT 1', (url,)).fetchone()
        return row['id'] if row else None

def deactivate_resource(rid, note=''):
    init()
    with db() as con:
        con.execute('UPDATE resources SET is_active=0 WHERE id=?', (rid,))
        con.execute('INSERT INTO removed_links(url,target,reason,note,removed_at) SELECT url,?,?,?,? FROM resources WHERE id=?',
                    ('r:%d' % rid, '自动核查连续失败', note, now(), rid))

def record_removal(url, target, reason, replacement='', note=''):
    init()
    with db() as con:
        con.execute('INSERT INTO removed_links(url,target,reason,replacement_url,note,removed_at) VALUES (?,?,?,?,?,?)',
                    (url, target, reason, replacement, note, now()))

def remove_curated(item_key, reason):
    """Drop a lead whose evidence cannot be replaced; keep an audit copy first."""
    init()
    with db() as con:
        row = con.execute('SELECT * FROM curated_items WHERE item_key=?', (item_key,)).fetchone()
        if not row:
            return False
        con.execute('INSERT OR REPLACE INTO curated_removed(item_key,payload,reason,removed_at) VALUES (?,?,?,?)',
                    (item_key, json.dumps(dict(row), ensure_ascii=False), reason, now()))
        con.execute('DELETE FROM curated_items WHERE item_key=?', (item_key,))
        return True

def append_evidence(item_key, url, note=''):
    init()
    with db() as con:
        row = con.execute('SELECT details_json FROM curated_items WHERE item_key=?', (item_key,)).fetchone()
        if not row:
            return False
        d = json.loads(row['details_json'])
        d['evidence_urls'] = list(d.get('evidence_urls') or []) + [url]
        d['evidence_replaced_at'] = now()
        if note:
            d['evidence_note'] = note
        con.execute('UPDATE curated_items SET details_json=? WHERE item_key=?',
                    (json.dumps(d, ensure_ascii=False), item_key))
        return True

COUNTRY_ISO = {'叙利亚': 'sy', '黎巴嫩': 'lb', '伊拉克': 'iq',
               '约旦': 'jo', '科威特': 'kw', '沙特阿拉伯': 'sa', '巴林': 'bh',
               '卡塔尔': 'qa', '阿联酋': 'ae', '阿曼': 'om', '也门': 'ye',
               '埃及': 'eg', '土耳其': 'tr'}


def upsert_country(profile):
    init()
    iso = profile.get('iso') or COUNTRY_ISO.get(profile.get('name_zh'))
    if not iso:
        raise ValueError('缺少国家代码')
    with db() as con:
        con.execute('INSERT INTO country_profiles(iso,name_zh,name_en,payload,updated_at) VALUES (?,?,?,?,?) '
                    'ON CONFLICT(iso) DO UPDATE SET name_zh=excluded.name_zh,name_en=excluded.name_en,'
                    'payload=excluded.payload,updated_at=excluded.updated_at',
                    (iso, profile.get('name_zh', ''), profile.get('name_en', ''),
                     json.dumps(profile, ensure_ascii=False), now()))
    return iso


_NUM = re.compile(r'[-+]?\d[\d,]*\.?\d*')
_UNIT = re.compile(r'([\d,.]+)\s*(万亿美元|亿美元|十亿美元|万美元|美元|亿|万)')
_PCT = re.compile(r'([-+]?\d+(?:\.\d+)?)\s*%')
_FACTOR = {'万亿美元': 1000.0, '亿美元': 0.1, '十亿美元': 1.0,
           '万美元': 10000.0, '美元': 1.0, '亿': 100000000.0, '万': 10000.0}

def _scaled(text, allowed):
    """First number with the unit that immediately follows it, normalised."""
    for m in _UNIT.finditer(str(text or '')):
        unit = m.group(2)
        if unit not in allowed:
            continue
        try:
            val = float(m.group(1).replace(',', ''))
        except ValueError:
            continue
        return round(val * _FACTOR[unit], 3)
    return None

def country_metrics(data):
    """Numbers the page can draw with; raw Chinese strings stay untouched."""
    level = str(data.get('security_level') or '')
    risk = 'high' if '高' in level else 'mid' if ('局部' in level or '中' in level) else 'low'
    pct = _PCT.search(str(data.get('gdp_growth') or ''))
    return {
        'gdp_bn': _scaled(data.get('gdp_usd_bn'), {'万亿美元', '亿美元', '十亿美元'}),
        'gdp_pc': _scaled(data.get('gdp_per_capita_usd'), {'万美元', '美元'}),
        'pop': _scaled(data.get('population'), {'亿', '万'}),
        'growth': float(pct.group(1)) if pct else None,
        'risk': risk,
    }


def country_profiles():
    init()
    with db() as con:
        rows = records(con, 'SELECT * FROM country_profiles ORDER BY rowid')
    out = []
    for row in rows:
        data = json.loads(row['payload'])
        data['iso'] = row['iso']
        data['updated_at'] = row['updated_at']
        data['metrics'] = country_metrics(data)
        out.append(data)
    return out


def history(resource_id):
    with db() as con:
        return records(con,'SELECT * FROM events WHERE resource_id=? ORDER BY observed_at DESC,id DESC LIMIT 100',(resource_id,))

def valid_url(value):
    if not isinstance(value,str) or len(value)>1800:
        raise ValueError('URL格式或长度不正确')
    u=urlsplit(value)
    if u.scheme!='https' or not u.hostname or u.username or u.password:
        raise ValueError('资源及证据链接必须是有效的HTTPS地址')
    return value

TRACKING_QUERY_KEYS = {'fbclid', 'gclid', 'msclkid', 'igshid'}

def canonical_url(value):
    """Compare source links without merging distinct tender or project IDs."""
    url = urlsplit(valid_url(value))
    host = url.hostname.lower()
    if host.startswith('www.'): host = host[4:]
    port = url.port
    authority = f'[{host}]' if ':' in host else host
    netloc = authority if port in (None, 443) else f'{authority}:{port}'
    query = sorted((key, val) for key, val in parse_qsl(url.query, keep_blank_values=True)
                   if not key.lower().startswith('utm_') and key.lower() not in TRACKING_QUERY_KEYS)
    return urlunsplit(('https', netloc, url.path.rstrip('/') or '/', urlencode(query), ''))

def sync_source_links(con):
    """Index every stored source and evidence URL without turning evidence into monitored resources."""
    expected=set()
    def add(kind,key,role,url):
        if not isinstance(url,str) or not url.startswith('https://'): return
        try: canonical=canonical_url(url)
        except ValueError: return
        expected.add((kind,str(key),role,url,canonical))
    def nested(kind,key,role,value):
        if isinstance(value,str): add(kind,key,role,value)
        elif isinstance(value,list):
            for i,part in enumerate(value): nested(kind,key,f'{role}[{i}]',part)
        elif isinstance(value,dict):
            for field,part in value.items(): nested(kind,key,f'{role}.{field}',part)
    for row in con.execute('SELECT id,url,evidence_url FROM resources'):
        add('resource',row['id'],'url',row['url'])
        add('resource',row['id'],'evidence_url',row['evidence_url'])
    for row in con.execute('SELECT id,evidence_url FROM events'):
        add('event',row['id'],'evidence_url',row['evidence_url'])
    for row in con.execute('SELECT item_key,source_url,details_json FROM curated_items'):
        add('curated',row['item_key'],'source_url',row['source_url'])
        nested('curated',row['item_key'],'details',json.loads(row['details_json']))
    for row in con.execute('SELECT resource_id,evidence_url FROM tender_access'):
        add('tender_access',row['resource_id'],'evidence_url',row['evidence_url'])
    existing=set(tuple(r) for r in con.execute('SELECT owner_kind,owner_key,role,url,canonical_url FROM source_links'))
    if expected==existing: return
    con.executemany('DELETE FROM source_links WHERE owner_kind=? AND owner_key=? AND role=? AND url=?',
                    [(kind,key,role,url) for kind,key,role,url,_ in existing-expected])
    con.executemany('INSERT OR IGNORE INTO source_links VALUES (?,?,?,?,?)',expected-existing)

def import_tender_access(payload):
    """Audit public readability separately from successful source checks and BHS bid verification."""
    init()
    rows=payload.get('audits') if isinstance(payload,dict) else None
    if not isinstance(rows,list): raise ValueError('招标入口核查须包含 audits 数组')
    with db() as con:
        active={r['id'] for r in con.execute("SELECT id FROM resources WHERE is_active=1 AND section='tender'")}
        provided=[r.get('resource_id') for r in rows]
        if len(provided)!=len(set(provided)) or set(provided)!=active:
            raise ValueError(f'招标入口核查必须覆盖全部启用招标资源；缺少 {sorted(active-set(provided))}，多出 {sorted(set(provided)-active)}')
        for row in rows:
            if row.get('status') not in ('list','partial','blocked'): raise ValueError('入口状态无效')
            for key in ('observed_at','method','note','evidence_url'):
                if not row.get(key): raise ValueError('入口核查缺少 '+key)
            valid_url(row['evidence_url'])
            if len(row['note'])>600: raise ValueError('入口说明过长')
            values=(row['resource_id'],row['status'],row['observed_at'],row['method'],row['note'],
                    row['evidence_url'],row.get('sample_title'),row.get('sample_date'),row.get('sample_deadline'))
            con.execute('''INSERT INTO tender_access VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(resource_id) DO UPDATE SET
                status=excluded.status,observed_at=excluded.observed_at,method=excluded.method,
                note=excluded.note,evidence_url=excluded.evidence_url,sample_title=excluded.sample_title,
                sample_date=excluded.sample_date,sample_deadline=excluded.sample_deadline''',values)
        sync_source_links(con)
    return {'audited':len(rows),'list':sum(r['status']=='list' for r in rows),
            'partial':sum(r['status']=='partial' for r in rows),'blocked':sum(r['status']=='blocked' for r in rows)}

def canonical_duplicate(con, url, except_id=None):
    key = canonical_url(url)
    for row in con.execute('SELECT id,url FROM resources'):
        if row['id'] != except_id and canonical_url(row['url']) == key:
            return row['id']
    return None

def validate_resource(data,partial=False):
    if not isinstance(data,dict): raise ValueError('资源必须是对象')
    result={k:v for k,v in data.items() if k in EDITABLE}
    if not partial:
        for k in ('country','category','title','url','purpose','access','frequency','priority','summary'):
            if not result.get(k): raise ValueError(f'缺少字段: {k}')
    if 'country' in result and result['country'] not in COUNTRIES: raise ValueError('国家不在12国或跨区域中')
    if 'category' in result and result['category'] not in CATEGORIES: raise ValueError('类别无效')
    if 'priority' in result and result['priority'] not in ('A','B','C'): raise ValueError('优先级无效')
    if 'bhs_scope' in result and result['bhs_scope'] not in bhs.SCOPES: raise ValueError('BHS关联级别无效')
    if 'section' in result and result['section'] not in bhs.SECTIONS: raise ValueError('页面分层无效')
    if 'stage' in result and result['stage'] not in bhs.STAGES: raise ValueError('项目/公告阶段无效')
    if 'bhs_components' in result:
        value=result['bhs_components']
        if isinstance(value,str):
            try: value=json.loads(value)
            except json.JSONDecodeError: value=[x.strip() for x in value.split(',') if x.strip()]
        if not isinstance(value,(list,tuple)) or any(x not in bhs.COMPONENTS for x in value):
            raise ValueError('BHS部件标签无效')
        result['bhs_components']=json.dumps(list(dict.fromkeys(value)),ensure_ascii=False)
    if 'url' in result: valid_url(result['url'])
    if result.get('evidence_url'): valid_url(result['evidence_url'])
    for k,v in result.items():
        if isinstance(v,str) and len(v)>3000: raise ValueError(f'{k}过长')
    if 'is_active' in result: result['is_active']=int(bool(result['is_active']))
    return result

def add_resource(data,origin='人工维护',con=None):
    obj=validate_resource(data)
    obj.setdefault('bhs_scope','monitor' if obj['category']=='招标' else 'context')
    obj.setdefault('bhs_components','[]')
    obj.setdefault('bhs_note','')
    obj.setdefault('section',bhs.section_for(obj['category'],obj['bhs_scope']))
    obj.setdefault('stage',bhs.stage_for(obj['section'],obj['bhs_scope']))
    if obj['bhs_scope']=='excluded': obj.update(section='hidden',stage='unknown')
    components=json.loads(obj['bhs_components'])
    if obj['bhs_scope'] in ('explicit','specialized') and not components:
        raise ValueError('明确BHS线索或专业来源须标注具体部件')
    if obj['bhs_scope']=='explicit' and not obj.get('evidence_url'):
        raise ValueError('明确BHS线索须给出证明行李系统范围的证据链接')
    if obj.get('summary_status')=='verified' and not obj.get('evidence_url'):
        raise ValueError('已核实摘要需要证据链接')
    timestamp=now()
    verified=obj.get('summary_status')=='verified'
    obj.update(origin=origin,source_type=obj.get('source_type','机构/业主'),
               summary_status=obj.get('summary_status','pending'),
               source_published_at=obj.get('source_published_at'),evidence_url=obj.get('evidence_url'),
               checked_at=timestamp if verified else None,last_change_at=None,last_check_outcome='baseline' if verified else 'pending',
               is_active=0 if obj['bhs_scope']=='excluded' else 1,created_at=timestamp,updated_at=timestamp,added_at=timestamp)
    keys=tuple(obj)
    def insert(c):
        duplicate=canonical_duplicate(c,obj['url'])
        if duplicate is not None: raise ValueError(f'资源网址已存在（#{duplicate}；仅统计参数或格式不同）')
        cur=c.execute(f"INSERT INTO resources ({','.join(keys)}) VALUES ({','.join('?'*len(keys))})",tuple(obj.values()))
        return cur.lastrowid
    if con is not None: return insert(con)
    with db() as c:
        rid=insert(c)
        _event(c,rid,'new_source','人工新增监测来源',obj['summary'],obj['evidence_url'] or obj['url'],obj['source_published_at'],timestamp,'new:'+obj['url'])
        sync_source_links(c)
        return rid

def edit_resource(resource_id,data):
    obj=validate_resource(data,partial=True)
    if not obj: raise ValueError('没有可编辑字段')
    obj['updated_at']=now()
    with db() as con:
        current=con.execute('SELECT * FROM resources WHERE id=?',(resource_id,)).fetchone()
        if current is None: raise ValueError('找不到资源')
        if 'url' in obj:
            duplicate=canonical_duplicate(con,obj['url'],except_id=resource_id)
            if duplicate is not None: raise ValueError(f'资源网址已存在（#{duplicate}；仅统计参数或格式不同）')
        scope=obj.get('bhs_scope',current['bhs_scope'])
        section=obj.get('section',current['section'])
        if 'section' not in obj and ('category' in obj or 'bhs_scope' in obj):
            section=bhs.section_for(obj.get('category',current['category']),scope)
            obj['section']=section
        if 'stage' not in obj and 'section' in obj:
            obj['stage']=bhs.stage_for(section,scope)
        comps=json.loads(obj.get('bhs_components',current['bhs_components']))
        evidence=obj.get('evidence_url',current['evidence_url'])
        if scope=='excluded':
            if obj.get('is_active')==1: raise ValueError('排除项不能直接恢复；请先调整BHS关联层级')
            obj.update(is_active=0,section='hidden',stage='unknown')
        if scope in ('explicit','specialized') and not comps:
            raise ValueError('明确BHS线索或专业来源须标注具体部件')
        if scope=='explicit' and not evidence:
            raise ValueError('明确BHS线索须给出证据链接')
        if obj.get('summary_status')=='verified':
            if not evidence:
                raise ValueError('已核实摘要需要证据链接')
        cur=con.execute('UPDATE resources SET '+','.join(f'{k}=?' for k in obj)+' WHERE id=?',tuple(obj.values())+(resource_id,))
        if cur.rowcount==0: raise ValueError('找不到资源')
        sync_source_links(con)

def _event(c,rid,kind,headline,detail,evidence,published,observed,key):
    c.execute('INSERT OR IGNORE INTO events(resource_id,kind,headline,detail,evidence_url,published_at,observed_at,event_key) VALUES (?,?,?,?,?,?,?,?)',
              (rid,kind,headline,detail,evidence,published,observed,key))
    return c.execute('SELECT changes()').fetchone()[0]==1

def import_batch(payload):
    """Commit one reviewed batch atomically. Replays don't create duplicate highlights."""
    init()
    if not isinstance(payload,dict): raise ValueError('导入文件必须是JSON对象')
    checks=payload.get('checks',[]); discovered=payload.get('new_resources',[])
    if not isinstance(checks,list) or not isinstance(discovered,list): raise ValueError('checks和new_resources必须是数组')
    if len(checks)+len(discovered)>500: raise ValueError('单次导入上限500条')
    timestamp=now(); counts={'changed':0,'unchanged':0,'blocked':0,'discovered':0,'duplicates':0}
    with db() as con:
        for item in discovered:
            obj=validate_resource(item)
            if obj.get('summary_status')=='verified' and not obj.get('evidence_url'):
                raise ValueError('新来源标为已核实时必须给出证据链接')
            if canonical_duplicate(con,obj['url']) is not None:
                counts['duplicates']+=1; continue
            rid=add_resource(obj,origin='每日发现',con=con)
            key='new:'+obj['url']
            _event(con,rid,'new_source','新增监测来源',obj['summary'],obj.get('evidence_url') or obj['url'],obj.get('source_published_at'),timestamp,key)
            counts['discovered']+=1
        for item in checks:
            if not isinstance(item,dict): raise ValueError('checks每项必须是对象')
            rid=item.get('resource_id')
            row=con.execute('SELECT * FROM resources WHERE id=?',(rid,)).fetchone() if rid else con.execute('SELECT * FROM resources WHERE url=?',(item.get('url'),)).fetchone()
            if row is None: raise ValueError(f'找不到待核查来源 {rid or item.get("url")}')
            outcome=item.get('outcome')
            if outcome not in ('changed','unchanged','blocked'): raise ValueError('outcome须为changed、unchanged或blocked')
            if outcome=='unchanged' and not item.get('summary'):
                raise ValueError('无变化核查须更新摘要，说明本次未见新进展')
            summary=item.get('summary') or row['summary']
            if outcome=='changed' and (not item.get('summary') or not item.get('evidence_url') or not item.get('headline')):
                raise ValueError('有新进展必须提供摘要、证据URL和标题')
            if len(summary)>3000: raise ValueError('摘要过长')
            evidence=item.get('evidence_url') or row['evidence_url']
            if evidence: valid_url(evidence)
            published=item.get('source_published_at',row['source_published_at'])
            if published and (not isinstance(published,str) or len(published)>35): raise ValueError('来源发布时间格式错误')
            rel=validate_resource({k:item[k] for k in ('bhs_scope','bhs_components','bhs_note','section','stage') if k in item},partial=True)
            scope=rel.get('bhs_scope',row['bhs_scope'])
            comps=rel.get('bhs_components',row['bhs_components'])
            section=rel.get('section',bhs.section_for(row['category'],scope) if 'bhs_scope' in rel else row['section'])
            stage=rel.get('stage',bhs.stage_for(section,scope) if 'section' in rel or 'bhs_scope' in rel else row['stage'])
            if scope=='excluded': section,stage='hidden','unknown'
            if scope in ('explicit','specialized') and not json.loads(comps):
                raise ValueError('BHS线索或专业来源须标注部件')
            if scope=='explicit' and not evidence:
                raise ValueError('明确BHS线索须有证据URL')
            if outcome=='changed':
                material_key=item.get('event_key') or hashlib.sha256((str(row['id'])+'|'+str(evidence)+'|'+str(published)+'|'+summary).encode()).hexdigest()
                inserted=_event(con,row['id'],'material',item['headline'],summary,evidence,published,timestamp,'change:'+material_key)
                if inserted: counts['changed']+=1
                else: counts['duplicates']+=1
            else:
                counts[outcome]+=1
            # A blocked attempt is not a successful source check. Keep the last
            # verified timestamp so the UI does not imply this source was read.
            checked_at = row['checked_at'] if outcome == 'blocked' else timestamp
            con.execute('''UPDATE resources SET summary=?,source_published_at=?,evidence_url=?,checked_at=?,
                last_change_at=CASE WHEN ? AND ? THEN ? ELSE last_change_at END,
                last_check_outcome=?,summary_status=?,updated_at=?,bhs_scope=?,bhs_components=?,bhs_note=?,section=?,stage=?,
                is_active=CASE WHEN ?='excluded' THEN 0 ELSE is_active END WHERE id=?''',
                (summary,published,evidence,checked_at,outcome=='changed',outcome=='changed' and inserted if outcome=='changed' else False,
                 timestamp,outcome,'blocked' if outcome=='blocked' else 'verified',timestamp,
                 scope,comps,rel.get('bhs_note',row['bhs_note']),section,stage,scope,row['id']))
        if checks or discovered:
            con.execute('INSERT INTO runs(run_date,created_at,changed_count,unchanged_count,blocked_count,discovered_count,note) VALUES (?,?,?,?,?,?,?)',
                        (today(),timestamp,counts['changed'],counts['unchanged'],counts['blocked'],counts['discovered'],str(payload.get('note',''))[:1000]))
        sync_source_links(con)
    return counts


def tracked_list():
    init()
    with db() as con:
        rows = records(con, 'SELECT * FROM tracked_items ORDER BY tracked_at DESC')
    for item in rows:
        try:
            item['details'] = json.loads(item.pop('details_json') or '')
        except ValueError:
            item['details'] = {}
    return rows


def track_item(item_key):
    """把一条今日更新（或任意整理条目）归档进「招投标跟踪」。幂等。"""
    init()
    with db() as con:
        row = con.execute('SELECT * FROM curated_items WHERE item_key=?', (item_key,)).fetchone()
        if not row:
            raise ValueError('找不到该条目：' + str(item_key))
        detail = json.loads(row['details_json'] or '')
        con.execute('INSERT OR REPLACE INTO tracked_items '
                    '(item_key,kind,title,country,track,status,source_url,published_at,details_json,tracked_at) '
                    'VALUES (?,?,?,?,?,?,?,?,?,?)',
                    (row['item_key'], row['kind'], row['title'], row['country'], row['track'],
                     row['status'], row['source_url'], row['published_at'],
                     row['details_json'] or '', now()))
    detail['tracked'] = True
    return {'item_key': row['item_key'], 'title': row['title'], 'country': row['country'],
            'track': row['track'], 'status': row['status'], 'details': detail}


def untrack_item(item_key):
    init()
    with db() as con:
        cur = con.execute('DELETE FROM tracked_items WHERE item_key=?', (item_key,))
    return {'removed': cur.rowcount}
