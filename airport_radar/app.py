"""Local web server for the 12-country source radar. Python 3.10+, stdlib only."""
import argparse
import hmac
import json
import os
import secrets
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import storage
import bhs_taxonomy as bhs

ROOT=Path(__file__).resolve().parent
TOKEN_FILE=ROOT/'.admin_token'
STATIC={'/':'index.html','/index.html':'index.html','/admin.html':'admin.html'}

def token():
    supplied=os.environ.get('RADAR_ADMIN_TOKEN')
    if supplied: return supplied
    if not TOKEN_FILE.exists():
        TOKEN_FILE.write_text(secrets.token_urlsafe(32),encoding='utf-8')
        TOKEN_FILE.chmod(0o600)
    return TOKEN_FILE.read_text(encoding='utf-8').strip()

def build_static():
    import base64
    state=storage.state()
    snapshot=json.dumps(state,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    terms=json.dumps({'components':bhs.COMPONENTS,'terms':bhs.SEARCH_TERMS,'general':bhs.GENERAL_BHS},ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    logo=base64.b64encode((ROOT/'logo.png').read_bytes()).decode('ascii')
    html=(ROOT/'site.template.html').read_text(encoding='utf-8')
    html=html.replace('__LOGO_DATA__','data:image/png;base64,'+logo).replace('__STATE_JSON__',snapshot).replace('__KEYWORDS_JSON__',terms)
    (ROOT/'index.html').write_text(html,encoding='utf-8')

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
        parsed=urlparse(self.path); path=parsed.path
        if path=='/api/health': return self.respond(200,{'ok':True,'today':storage.today()})
        if path=='/api/state': return self.respond(200,storage.state())
        if path=='/api/admin/state':
            if not self.authorized(): return
            return self.respond(200,storage.state(include_archived=True))
        if path=='/api/history':
            try: rid=int(parse_qs(parsed.query)['resource_id'][0])
            except (KeyError,ValueError,IndexError): return self.respond(400,{'error':'资源ID无效'})
            return self.respond(200,{'events':storage.history(rid)})
        if path=='/api/export':
            if not self.authorized(): return
            raw=json.dumps(storage.state(include_archived=True),ensure_ascii=False,indent=2).encode('utf-8')
            return self.respond(200,raw,'application/json; charset=utf-8',{'Content-Disposition':'attachment; filename="airport-radar-export.json"'})
        if path in STATIC:
            name=STATIC[path]
            raw=(ROOT/name).read_bytes()
            return self.respond(200,raw,'text/html; charset=utf-8')
        self.respond(404,{'error':'未找到页面'})
    def do_POST(self):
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
    sub.add_parser('rebuild');sub.add_parser('init')
    args=parser.parse_args()
    storage.init()
    if args.command=='import':
        result=storage.import_batch(json.loads(args.json_file.read_text(encoding='utf-8')))
        build_static();print(json.dumps(result,ensure_ascii=False));return
    build_static()
    if args.command in ('init','rebuild'): print('HTML及数据库已就绪');return
    admin_token=token()
    port=args.port if args.command=='serve' else 8765
    print(f'前台 http://127.0.0.1:{port}/')
    print(f'后台 http://127.0.0.1:{port}/admin.html')
    print(f'本机管理口令: {admin_token}')
    print('仅监听本机；内网部署请另配身份验证、TLS及访问控制。',flush=True)
    ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()

if __name__=='__main__':main()
