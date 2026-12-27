"""Local web server for the 13-country source radar. Python 3.10+, stdlib only."""
import argparse
import hmac
import json
import re
import os
import secrets
import sqlite3
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse, unquote

import storage
import bhs_taxonomy as bhs
import regions

ROOT=Path(__file__).resolve().parent
AFRICA_ROOT=(ROOT.parent/'africa').resolve()
SEA_ROOT=(ROOT.parent/'sea').resolve()
TOKEN_FILE=ROOT/'.admin_token'
STATIC={path:(name,'text/html; charset=utf-8') for path,name in {
    '/':'index.html','/index.html':'index.html','/leads.html':'leads.html',
    '/tenders.html':'tenders.html','/economy.html':'economy.html',
    '/history.html':'history.html','/owners.html':'owners.html',
    '/admin.html':'admin.html'}.items()}
STATIC['/logo.png']=('logo.png','image/png')
# 国别页与配图在静态托管下直接可访问；本地预览也要能点开，否则经济页点进去是 404
for _iso in ('sy','lb','eg','iq','jo','kw','sa','bh','qa','ae','om','ye','tr'):
    STATIC[f'/country-{_iso}.html']=(f'country-{_iso}.html','text/html; charset=utf-8')
_MIME={'.jpg':'image/jpeg','.png':'image/png','.svg':'image/svg+xml','.json':'application/json'}
ASSET_DIRS=('thumbs','assets')
PAGES={
    'home':('index.html','中东 12 国机场项目雷达','BHS + PASSENGER SCREENING',
            ''),
    'leads':('leads.html','项目线索 / 持续跟踪','PROJECT WATCH',
             ''),
    'tenders':('tenders.html','招标 / 采购动态','PROCUREMENT SIGNALS',
               ''),
    'economy':('economy.html','国别窗口 / 经济与局势','COUNTRY INTELLIGENCE',
               ''),
    'history':('history.html','过往项目 / 装机地图','INSTALLED BASE',
               ''),
    'owners':('owners.html','机场业主 / 触达通道','AIRPORT OWNERS',
              '30 个业主实体、131 座机场的归属与触达路径：官网、采购入口、公开邮箱与电话。'),
}

def token():
    supplied=os.environ.get('RADAR_ADMIN_TOKEN')
    if supplied: return supplied
    if not TOKEN_FILE.exists():
        TOKEN_FILE.write_text(secrets.token_urlsafe(32),encoding='utf-8')
        TOKEN_FILE.chmod(0o600)
    return TOKEN_FILE.read_text(encoding='utf-8').strip()

def region_bar_html():
    """Region chips: one real region today, the rest as explicit empty placeholders."""
    con = storage.db()
    try:
        counts = {r[0]: r[1] for r in con.execute(
            "SELECT region, COUNT(*) FROM resources WHERE is_active=1 GROUP BY region")}
    finally:
        con.close()
    out = []
    for chip in regions.placeholder_summary(counts):
        if chip['code'] == 'africa':
            # The Africa first edition is a separate, richer static site (12 markets).
            out.append('<a class="region-chip region-jump" href="../africa/index.html">非洲 12 国平台 ↗</a>')
            out.append('<a class="region-chip region-jump" href="../sea/index.html">东南亚 11 国平台 ↗</a>')
            continue
        cls = 'region-chip active' if chip['active'] else 'region-chip soon'
        title = '' if chip['active'] else ' title="占位：该区域尚未接入来源"'
        out.append(f'<span class="{cls}"{title}>{chip["name"]} <b>{chip["count"]}</b></span>')
    out.append('<span class="region-note">当前只收录中东 12 国资源；非洲 12 国与东南亚 11 国为独立平台（2026-12-25 首版）；其他区域为占位</span>')
    return ''.join(out)


def attach_all_thumbs(state):
    """Every page rail needs art, not just the home feed."""
    buckets = [state.get('today_feed') or []]
    buckets += [v for v in (state.get('feeds') or { }).values() if v]
    known = { }
    import thumbs
    for bucket in buckets:
        fresh = [x for x in bucket if x.get('key') not in known]
        if fresh:
            thumbs.attach(fresh)
        for x in bucket:
            hit = known.get(x.get('key'))
            if hit:
                x['thumb'], x['thumb_tile'] = hit
            else:
                known[x.get('key')] = (x.get('thumb'), x.get('thumb_tile'))

def build_static():
    import base64
    state=storage.state()
    # 埃及已归入非洲区（2026-12-25）：主视图（快照与首页）不含埃及，国别页仍保留生成
    def _me_only(st):
        out=dict(st)
        out['resources']=[r for r in st.get('resources') or [] if r.get('country')!='埃及']
        out['curated']=[x for x in st.get('curated') or [] if x.get('country')!='埃及']
        out['countries']=[c for c in st.get('countries') or [] if c.get('iso')!='eg']
        return out
    try:
        import thumbs
        attach_all_thumbs(state)
    except Exception:  # noqa: BLE001
        for item in state.get('today_feed') or []:
            item.setdefault('thumb', None)
    snapshot=json.dumps(_me_only(state),ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    terms=json.dumps({'components':bhs.COMPONENTS,'terms':bhs.SEARCH_TERMS,'general':bhs.GENERAL_BHS},ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    logo=base64.b64encode((ROOT/'logo.png').read_bytes()).decode('ascii')
    _own=(ROOT/'data'/'owners.json')
    owners_json=_own.read_text(encoding='utf-8').replace('</','<\\/') if _own.exists() else '[]'
    template=(ROOT/'site.template.html').read_text(encoding='utf-8')
    script=(ROOT/'site.js').read_text(encoding='utf-8').replace('</','<\\/')
    for kind,(filename,title,eyebrow,description) in PAGES.items():
        hero=base64.b64encode((ROOT/f'hero-{kind}.svg').read_bytes()).decode('ascii')
        html=template
        for token,value in {
            '__LOGO_DATA__':'data:image/png;base64,'+logo,
            '__HERO_DATA__':'data:image/svg+xml;base64,'+hero,
            '__STATE_JSON__':snapshot,'__KEYWORDS_JSON__':terms,
            '__PAGE_KIND__':kind,'__PAGE_TITLE__':title,
            '__PAGE_EYEBROW__':eyebrow,'__PAGE_DESC__':f'<p class="hero-desc">{description}</p>' if description else '',
            '__PAGE_SCRIPT__':script,
            '__REGION_BAR__':region_bar_html(),
            '__OWNERS_JSON__':owners_json,
        }.items(): html=html.replace(token,value)
        (ROOT/filename).write_text(html,encoding='utf-8')
    try:
        import country_pages
        country_pages.build(state['curated'],state.get('countries') or [])
    except Exception as exc:  # noqa: BLE001
        print('国别页生成跳过:',exc)
    try:
        import landing
        landing.build(_me_only(state))
    except Exception as exc:  # noqa: BLE001
        print('总览入口生成跳过:',exc)

class Handler(BaseHTTPRequestHandler):
    server_version='AirportRadar/1.0'
    def log_message(self,format,*args):
        super().log_message(format,*args)
    def respond(self,status,data,content_type='application/json; charset=utf-8',headers=None):
        body=(json.dumps(data,ensure_ascii=False).encode('utf-8') if not isinstance(data,bytes) else data)
        self.send_response(status)
        self.send_header('Content-Type',content_type)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        if headers:
            for key,value in headers.items(): self.send_header(key,value)
        self.end_headers(); self.wfile.write(body)
    def rebuild_async(self):
        import threading
        def run():
            try:
                build_static()
            except Exception as exc:  # noqa: BLE001
                print('后台重建失败:', exc)
        threading.Thread(target=run, daemon=True).start()

    def authorized(self):
        sent=self.headers.get('X-Admin-Token','')
        if not sent or not hmac.compare_digest(sent,token()):
            self.respond(401,{'error':'后台口令不正确'});return False
        return True
    def json_body(self):
        size=int(self.headers.get('Content-Length','0'))
        if not 0<size<3_000_000: raise ValueError('提交内容为空或超过3MB')
        return json.loads(self.rfile.read(size))
    def do_GET(self):
        parsed=urlparse(self.path); path=unquote(parsed.path)
        if path=='/api/health': return self.respond(200,{'ok':True,'today':storage.today()})
        if path=='/api/state':
            # 页面打开后会再取一次实时状态；这里如果不补缩略图，
            # 通过本地服务看页面时今日卡的配图会全部变空。
            snap=storage.state()
            try: attach_all_thumbs(snap)
            except Exception: pass
            return self.respond(200,snap)
        if path=='/api/admin/state':
            if not self.authorized(): return
            return self.respond(200,storage.state(include_archived=True))
        if path=='/api/history':
            try: rid=int(parse_qs(parsed.query)['resource_id'][0])
            except (KeyError,ValueError,IndexError): return self.respond(400,{'error':'资源ID无效'})
            return self.respond(200,{'events':storage.history(rid)})
        if path=='/api/reports':
            if not self.authorized(): return
            return self.respond(200, {'summary':storage.report_summary(),'open':storage.open_reports()})
        if path=='/api/export':
            if not self.authorized(): return
            raw=json.dumps(storage.state(include_archived=True),ensure_ascii=False,indent=2).encode('utf-8')
            return self.respond(200,raw,'application/json; charset=utf-8',{'Content-Disposition':'attachment; filename="airport-radar-export.json"'})
        if path in STATIC:
            name,content_type=STATIC[path]
            raw=(ROOT/name).read_bytes()
            return self.respond(200,raw,content_type)
        # 独立非洲平台（../africa/）：随仓库一起离线可用；本地服务也提供只读静态访问。
        if path == '/africa' or path.startswith('/africa/'):
            rel = path[len('/africa/'):].lstrip('/') or 'index.html'
            f = (AFRICA_ROOT / rel).resolve()
            if (f == AFRICA_ROOT or AFRICA_ROOT in f.parents) and f.is_file():
                ctype = mimetypes.guess_type(f.name)[0] or 'application/octet-stream'
                if ctype.startswith('text/') or ctype in ('application/javascript', 'application/json', 'image/svg+xml'):
                    ctype += '; charset=utf-8'
                return self.respond(200, f.read_bytes(), ctype)
            return self.respond(404, {'error': '未找到非洲平台页面'})
        # 独立东南亚平台（../sea/）：与非洲站同一套只读静态访问。
        if path == '/sea' or path.startswith('/sea/'):
            rel = path[len('/sea/'):].lstrip('/') or 'index.html'
            f = (SEA_ROOT / rel).resolve()
            if (f == SEA_ROOT or SEA_ROOT in f.parents) and f.is_file():
                ctype = mimetypes.guess_type(f.name)[0] or 'application/octet-stream'
                if ctype.startswith('text/') or ctype in ('application/javascript', 'application/json', 'image/svg+xml'):
                    ctype += '; charset=utf-8'
                return self.respond(200, f.read_bytes(), ctype)
            return self.respond(404, {'error': '未找到东南亚平台页面'})
        # 缩略图、国旗与地图底图：只放行 thumbs/ 与 assets/ 下的静态文件
        m=re.match(r'^/(thumbs|assets)/([\w./-]+)$', path)
        if m and '..' not in m.group(2):
            f=(ROOT/m.group(1)/m.group(2))
            if f.is_file():
                return self.respond(200,f.read_bytes(),_MIME.get(f.suffix.lower(),'application/octet-stream'))
        self.respond(404,{'error':'未找到页面'})
    def do_POST(self):
        if self.path == '/api/report':
            try:
                payload = self.json_body()
                result = storage.add_report(payload.get('url'), payload.get('target'),
                                            payload.get('reason', 'dead'), payload.get('note'))
                return self.respond(201, result)
            except (ValueError, json.JSONDecodeError) as exc:
                return self.respond(400, {'error': str(exc)})
        if self.path in ('/api/track', '/api/untrack'):
            try:
                payload = self.json_body()
                key = payload.get('item_key')
                if not key:
                    raise ValueError('缺少 item_key')
                if self.path == '/api/track':
                    result = storage.track_item(key)
                else:
                    result = storage.untrack_item(key)
                self.rebuild_async()
                return self.respond(200, result)
            except (ValueError, json.JSONDecodeError) as exc:
                return self.respond(400, {'error': str(exc)})
        if not self.authorized(): return
        try:
            payload=self.json_body()
            if self.path=='/api/resources':
                rid=storage.add_resource(payload)
                build_static()
                return self.respond(201,{'id':rid})
            if self.path=='/api/import':
                result=storage.import_batch(payload);build_static()
                return self.respond(200,result)
            if self.path=='/api/curated':
                result=storage.import_curated(payload);build_static()
                return self.respond(200,result)
            self.respond(404,{'error':'未知接口'})
        except (ValueError,sqlite3.IntegrityError,json.JSONDecodeError) as exc:
            self.respond(400,{'error':str(exc)})
    def do_PATCH(self):
        if not self.authorized(): return
        try:
            if not self.path.startswith('/api/resources/'): raise ValueError('未知接口')
            rid=int(self.path.rsplit('/',1)[1]);storage.edit_resource(rid,self.json_body());build_static()
            self.respond(200,{'ok':True})
        except (ValueError,sqlite3.IntegrityError,json.JSONDecodeError) as exc:
            self.respond(400,{'error':str(exc)})

def main():
    parser=argparse.ArgumentParser(description='12-country airport resource radar')
    sub=parser.add_subparsers(dest='command')
    serve=sub.add_parser('serve');serve.add_argument('--port',type=int,default=8765)
    imp=sub.add_parser('import');imp.add_argument('json_file',type=Path)
    curate=sub.add_parser('curate');curate.add_argument('json_file',type=Path)
    audit=sub.add_parser('audit-tenders');audit.add_argument('json_file',type=Path)
    rep=sub.add_parser('import-reports');rep.add_argument('path',type=Path,nargs='?',default=ROOT/'reports-inbox')
    sub.add_parser('rebuild');sub.add_parser('init');sub.add_parser('close-expired')
    ci=sub.add_parser('country-import');ci.add_argument('path',type=Path)
    args=parser.parse_args()
    storage.init()
    if args.command=='import':
        result=storage.import_batch(json.loads(args.json_file.read_text(encoding='utf-8')))
        result['expired_closed']=storage.close_expired()['closed']
        build_static();print(json.dumps(result,ensure_ascii=False));return
    if args.command=='curate':
        result=storage.import_curated(json.loads(args.json_file.read_text(encoding='utf-8')))
        result['expired_closed']=storage.close_expired()['closed']
        build_static();print(json.dumps(result,ensure_ascii=False));return
    if args.command=='import-reports':
        files=[]
        if args.path.is_dir(): files=sorted(args.path.glob('*.json'))
        elif args.path.is_file(): files=[args.path]
        added=dup=bad=0
        for f in files:
            try: payload=json.loads(f.read_text(encoding='utf-8'))
            except (ValueError,OSError): bad+=1; continue
            for row in (payload if isinstance(payload,list) else payload.get('reports',[])):
                try: r=storage.add_report(row.get('url'),row.get('target'),row.get('reason','dead'),row.get('note'))
                except ValueError: bad+=1; continue
                added+=0 if r['duplicate'] else 1; dup+=1 if r['duplicate'] else 0
        print(json.dumps({'files':len(files),'added':added,'duplicate':dup,'invalid':bad},ensure_ascii=False));return
    if args.command=='close-expired':
        print(json.dumps(storage.close_expired(),ensure_ascii=False));return
    if args.command=='audit-tenders':
        result=storage.import_tender_access(json.loads(args.json_file.read_text(encoding='utf-8')))
        build_static();print(json.dumps(result,ensure_ascii=False));return
    build_static()
    if args.command in ('init','rebuild'): print('总览入口、首页、四个子页及数据库已就绪');return
    admin_token=token()
    port=args.port if args.command=='serve' else 8765
    print(f'前台 http://127.0.0.1:{port}/')
    print(f'子页 http://127.0.0.1:{port}/leads.html · /tenders.html · /economy.html · /history.html')
    print(f'后台 http://127.0.0.1:{port}/admin.html')
    print(f'本机管理口令: {admin_token}')
    print('仅监听本机；内网部署请另配身份验证、TLS及访问控制。',flush=True)
    ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()

if __name__=='__main__':main()
