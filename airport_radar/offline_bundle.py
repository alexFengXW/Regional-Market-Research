#!/usr/bin/env python3
"""Build a single-file offline copy of the static radar site.

The generated site is a set of HTML files plus thumbs/assets.  When those are
zipped and re-opened from another folder, a missing companion file or a browser
that refuses a local fetch can make a page look broken.  This builder packs the
whole site into one HTML file: every page is kept in an iframe, every local
image is embedded once, and internal links are routed by the parent shell.

Usage:
    python airport_radar/offline_bundle.py
    python airport_radar/offline_bundle.py --out "../dist/德利BHS资源雷达-离线版.html"
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
DEFAULT_OUT = REPO / 'dist' / '德利BHS资源雷达-离线版.html'
DEFAULT_ZIP = REPO / 'dist' / '德利BHS资源雷达-离线版.zip'

MAIN_PAGES = (
    ('home', 'index.html'),
    ('overview', 'airport_radar/index.html'),
    ('leads', 'airport_radar/leads.html'),
    ('tenders', 'airport_radar/tenders.html'),
    ('history', 'airport_radar/history.html'),
    ('economy', 'airport_radar/economy.html'),
)

MIME = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
    '.gif': 'image/gif',
    '.svg': 'image/svg+xml',
    '.ico': 'image/x-icon',
}

ATTR_RE = re.compile(r'(?P<pre>\b(?:src|href)\s*=\s*")(?P<url>[^"]+)(?P<post>")', re.I)
CSS_URL_RE = re.compile(r'url\((["\']?)([^)"\']+)\1\)', re.I)


def _read(path: Path) -> str:
    return path.read_text(encoding='utf-8')


def _data_uri(path: Path) -> str:
    mime = MIME.get(path.suffix.lower(), 'application/octet-stream')
    return 'data:%s;base64,%s' % (mime, base64.b64encode(path.read_bytes()).decode('ascii'))


def _asset_path(url: str, page_path: str) -> Path | None:
    """Resolve a relative asset URL to a file on disk, if it is one."""
    if not url or url.startswith(('data:', 'http:', 'https:', '#', 'mailto:', 'tel:', 'javascript:')):
        return None
    clean = url.split('?', 1)[0].split('#', 1)[0]
    if not clean or clean.lower().endswith(('.html', '.htm', '.md')):
        return None
    candidates = []
    if page_path.startswith('airport_radar/'):
        candidates.append(ROOT / clean)
    candidates.append(REPO / clean)
    candidates.append(ROOT / clean)
    for p in candidates:
        try:
            if p.is_file():
                return p.resolve()
        except OSError:
            pass
    return None


def _inline_css_urls(text: str, page_path: str, assets: dict[str, str]) -> str:
    def repl(m):
        quote, url = m.group(1), m.group(2).strip()
        p = _asset_path(url, page_path)
        if not p:
            return m.group(0)
        key = p.relative_to(REPO).as_posix()
        assets.setdefault(key, _data_uri(p))
        return 'url(%s%s%s)' % (quote, _data_uri(p), quote)
    return CSS_URL_RE.sub(repl, text)


def _prepare_page(key: str, path: str, assets: dict[str, str]) -> str:
    text = _read(REPO / path)
    text = _inline_css_urls(text, path, assets)

    def repl(m):
        url = m.group('url').strip()
        p = _asset_path(url, path)
        if not p:
            return m.group(0)
        key_name = p.relative_to(REPO).as_posix()
        assets.setdefault(key_name, _data_uri(p))
        # src is filled by the parent's __ASSETS map; href to an asset is rare.
        attr = m.group('pre').split('=')[0].strip().lower()
        if attr == 'src':
            return 'src="" data-asset="%s"' % key_name
        return m.group(0)

    text = ATTR_RE.sub(repl, text)

    # The docs link points at a Markdown file that is not part of the one-file
    # bundle.  Send it to the repository instead of a dead local path.
    text = text.replace('href="README.md"', 'href="https://github.com/alexFengXW/Regional-Market-Research/blob/main/README.md" target="_blank"')
    text = text.replace('href="../README.md"', 'href="https://github.com/alexFengXW/Regional-Market-Research/blob/main/README.md" target="_blank"')

    script = r'''<script>
(function(){
  var BASE = __PAGE_KEY__;
  function resolveKey(href){
    if(!href) return null;
    if(/^(https?:|mailto:|tel:|data:|javascript:|#)/i.test(href)) return null;
    try{
      var u = new URL(href, 'https://offline.local/' + BASE);
      var p = u.pathname.replace(/^\/+/, '');
      if(parent.__PAGE_PATHS[p]) return parent.__PAGE_PATHS[p];
      var b = p.split('/').pop();
      return parent.__PAGE_BASENAMES[b] || null;
    }catch(e){ return null; }
  }
  document.addEventListener('click', function(e){
    var a = e.target.closest ? e.target.closest('a[href]') : null;
    if(!a || a.target === '_blank') return;
    var href = a.getAttribute('href');
    var key = resolveKey(href);
    if(key){
      e.preventDefault();
      parent.postMessage({t:'nav', k:key}, '*');
    }
  }, true);
  function asset(u){
    if(!u) return '';
    u = u.replace(/^\.\//,'');
    return (parent.__ASSETS && (parent.__ASSETS[u] || parent.__ASSETS['airport_radar/' + u] || parent.__ASSETS[u.replace(/^airport_radar\//,'')])) || '';
  }
  function fix(root){
    if(!root || root.nodeType !== 1) return;
    var imgs = root.tagName === 'IMG' ? [root] : root.querySelectorAll('img[src],img[data-asset]');
    for(var i=0;i<imgs.length;i++){
      var img=imgs[i], s=img.getAttribute('src') || img.getAttribute('data-asset');
      if(s && !/^(data:|https?:|blob:)/i.test(s)){
        var d=asset(s); if(d) img.setAttribute('src', d);
      }
    }
  }
  document.addEventListener('DOMContentLoaded', function(){ fix(document.documentElement); });
  new MutationObserver(function(ms){
    ms.forEach(function(m){
      if(m.type === 'attributes'){ fix(m.target); return; }
      m.addedNodes.forEach(function(n){ if(n.nodeType === 1) fix(n); });
    });
  }).observe(document.documentElement, {childList:true, subtree:true, attributes:true, attributeFilter:['src']});
})();
</script>'''
    # BASE is a URL path (e.g. airport_radar/index.html), not a quoted string.
    script = script.replace('__PAGE_KEY__', json.dumps(path, ensure_ascii=False))
    idx = text.rfind('</body>')
    if idx == -1:
        text += script
    else:
        text = text[:idx] + script + text[idx:]
    return text


def build(out: Path = DEFAULT_OUT, zip_path: Path | None = DEFAULT_ZIP) -> tuple[Path, Path | None]:
    pages: dict[str, str] = {}
    paths: dict[str, str] = {}
    basenames: dict[str, str] = {}
    assets: dict[str, str] = {}

    all_pages = list(MAIN_PAGES)
    for f in sorted(ROOT.glob('country-*.html')):
        all_pages.append((f.stem, 'airport_radar/' + f.name))

    # Preload every local thumbnail and asset.  Many images are created by
    # page JavaScript from data fields, so a src= scan alone would miss them.
    for folder in ('thumbs', 'assets'):
        base = ROOT / folder
        if not base.is_dir():
            continue
        for f in base.rglob('*'):
            if f.is_file() and f.suffix.lower() in MIME:
                key_name = f.relative_to(REPO).as_posix()
                assets.setdefault(key_name, _data_uri(f))

    for key, path in all_pages:
        if not (REPO / path).is_file():
            continue
        paths[path] = key
        basenames.setdefault(Path(path).name, key)
        pages[key] = _prepare_page(key, path, assets)

    state_date = ''
    try:
        import storage
        state = storage.state()
        state_date = str(state.get('server_date') or state.get('generated_at') or '')[:10]
    except Exception:
        pass

    pages_json = json.dumps(pages, ensure_ascii=False)
    assets_json = json.dumps(assets, ensure_ascii=False)
    paths_json = json.dumps(paths, ensure_ascii=False)
    basenames_json = json.dumps(basenames, ensure_ascii=False)
    # A literal </script> inside any page string would close the outer script.
    for value in (pages_json, assets_json, paths_json, basenames_json):
        pass
    pages_json = pages_json.replace('</', '<\\/')
    assets_json = assets_json.replace('</', '<\\/')
    paths_json = paths_json.replace('</', '<\\/')
    basenames_json = basenames_json.replace('</', '<\\/')

    logo = ''
    logo_path = ROOT / 'logo.png'
    if logo_path.is_file():
        logo = _data_uri(logo_path)

    shell = r'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#0a3644">
<title>德利 BHS 资源雷达｜离线单文件版</title>
<style>
:root{--navy:#0a3644;--teal:#087f94;--yellow:#dce01f;--ink:#14333e;--muted:#687d79;--line:#ded6bf;--bg:#f2eee1;--card:#fbf8ee}
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:var(--bg);color:var(--ink);font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",sans-serif}
.shell{height:100%;display:flex;flex-direction:column}
.top{flex:0 0 auto;background:var(--navy);color:#fff;display:flex;align-items:center;gap:18px;padding:0 18px;min-height:58px;box-shadow:0 1px 0 #ffffff1f}
.brand{display:flex;align-items:center;gap:10px;min-width:210px;text-decoration:none;color:#fff}
.brand img{height:34px;width:auto;display:block}
.brand b{font-size:14px;letter-spacing:.02em;white-space:nowrap}
.brand small{display:block;font-size:10px;color:#a9c9cb;margin-top:1px;white-space:nowrap}
.tabs{display:flex;gap:2px;align-items:center;overflow:auto;flex:1;scrollbar-width:none}
.tabs::-webkit-scrollbar{display:none}
.tabs button{border:0;background:transparent;color:#cfe3e4;font:13px/1 inherit;padding:9px 11px;border-radius:7px;cursor:pointer;white-space:nowrap}
.tabs button:hover{background:#ffffff14;color:#fff}
.tabs button.on{background:var(--yellow);color:#152d32;font-weight:800}
.select-wrap{display:flex;align-items:center;gap:7px;flex:0 0 auto}
.select-wrap label{font-size:11px;color:#a9c9cb}
.select-wrap select{border:1px solid #ffffff2b;background:#0b3a47;color:#fff;border-radius:7px;padding:7px 9px;font-size:12px;max-width:160px}
.full{border:1px solid #ffffff2b;background:#ffffff0a;color:#e7f2f2;border-radius:7px;padding:7px 10px;font-size:12px;cursor:pointer}
.full:hover{background:#ffffff1a}
.frame{position:relative;flex:1;min-height:0;background:var(--bg)}
iframe{width:100%;height:100%;border:0;display:block;background:var(--bg)}
.loading{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;background:var(--bg);color:var(--muted);font-size:13px;z-index:2}
.loading.hide{display:none}
@media(max-width:900px){.brand{min-width:0}.brand b{display:none}.brand small{display:none}.top{gap:10px;padding:0 12px}.select-wrap label{display:none}}
</style>
</head>
<body>
<div class="shell">
<header class="top">
<a class="brand" href="#" onclick="return false"><img src="__LOGO__" alt="CIMC Pteris"><span><b>德利 BHS 资源雷达</b><small>离线单文件版 · __DATE__</small></span></a>
<nav class="tabs" id="tabs">
<button data-nav="home">总览</button>
<button data-nav="overview">首页</button>
<button data-nav="leads">项目线索</button>
<button data-nav="tenders">招标</button>
<button data-nav="history">过往项目</button>
<button data-nav="economy">国别窗口</button>
</nav>
<div class="select-wrap"><label for="country">国家</label><select id="country"><option value="">选择国家</option>__COUNTRY_OPTIONS__</select><button class="full" id="full">全屏</button></div>
</header>
<div class="frame"><div class="loading" id="loading">正在加载离线页面…</div><iframe id="view" title="德利 BHS 资源雷达"></iframe></div>
</div>
<script>
const PAGES = __PAGES__;
const __ASSETS = __ASSETS__;
const __PAGE_PATHS = __PATHS__;
const __PAGE_BASENAMES = __BASENAMES__;
window.__ASSETS = __ASSETS;
window.__PAGE_PATHS = __PAGE_PATHS;
window.__PAGE_BASENAMES = __PAGE_BASENAMES;
const view = document.getElementById('view');
const loading = document.getElementById('loading');
const country = document.getElementById('country');
let current = '';
function show(key, push){
  if(!PAGES[key]) return;
  current = key;
  loading.classList.remove('hide');
  view.srcdoc = PAGES[key];
  document.querySelectorAll('#tabs button').forEach(function(b){b.classList.toggle('on', b.dataset.nav === key);});
  if(key.indexOf('country-') === 0){ country.value = key; } else { country.value = ''; }
  if(push !== false && history.replaceState){ try{ history.replaceState(null, '', '#' + key); }catch(e){}
}
}
view.addEventListener('load', function(){ loading.classList.add('hide'); });
window.addEventListener('message', function(e){
  if(e.data && e.data.t === 'nav' && e.data.k) show(e.data.k);
});
document.getElementById('tabs').addEventListener('click', function(e){
  const b = e.target.closest('button[data-nav]');
  if(b) show(b.dataset.nav);
});
country.addEventListener('change', function(){ if(country.value) show(country.value); });
document.getElementById('full').addEventListener('click', function(){
  if(!document.fullscreenElement){ document.documentElement.requestFullscreen && document.documentElement.requestFullscreen(); }
  else { document.exitFullscreen && document.exitFullscreen(); }
});
const initial = (location.hash || '').replace(/^#/, '');
show(PAGES[initial] ? initial : 'home', false);
</script>
</body>
</html>'''

    country_names = {}
    try:
        import storage
        st = storage.state()
        for p in st.get('countries') or []:
            country_names[p.get('iso')] = p.get('name_zh') or p.get('name_en') or p.get('iso')
    except Exception:
        pass
    options = []
    for f in sorted(ROOT.glob('country-*.html')):
        key = f.stem
        iso = key.split('-', 1)[1] if '-' in key else key
        options.append('<option value="%s">%s</option>' % (key, country_names.get(iso, iso.upper())))
    shell = shell.replace('__LOGO__', logo)
    shell = shell.replace('__DATE__', state_date)
    shell = shell.replace('__COUNTRY_OPTIONS__', ''.join(options))
    shell = shell.replace('__PAGES__', pages_json)
    shell = shell.replace('__ASSETS__', assets_json)
    shell = shell.replace('__PATHS__', paths_json)
    shell = shell.replace('__BASENAMES__', basenames_json)

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(shell, encoding='utf-8')
    zpath = None
    if zip_path:
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        note = zip_path.with_name('使用说明.txt')
        note.write_text(
            '德利 BHS 资源雷达 · 离线单文件版\n\n'
            '1. 解压后双击“德利BHS资源雷达-离线版.html”即可，不需要安装 Python，也不需要启动服务器。\n'
            '2. 顶部可切换总览、首页、项目线索、招标、过往项目和国别窗口；国家下拉框可直接跳转。\n'
            '3. 所有页面、图片和台账数据都在这一个 HTML 文件里，拷给别人时只发这个文件也能看。\n'
            '4. 外部的原文链接需要联网才能打开。\n',
            encoding='utf-8')
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            z.write(out, out.name)
            z.write(note, note.name)
        zpath = zip_path
    return out, zpath


def main():
    ap = argparse.ArgumentParser(description='把静态站点打包成单文件离线版')
    ap.add_argument('--out', default=str(DEFAULT_OUT))
    ap.add_argument('--zip', default=str(DEFAULT_ZIP))
    args = ap.parse_args()
    out, zpath = build(Path(args.out), Path(args.zip) if args.zip else None)
    print(f'written: {out} ({out.stat().st_size/1024/1024:.1f} MB)')
    if zpath:
        print(f'written: {zpath} ({zpath.stat().st_size/1024/1024:.1f} MB)')


if __name__ == '__main__':
    main()
