"""One-level link following for tender sources -- the capability the standalone
scanner had and the entry-page-only sweep lacked.

A procurement portal's landing page usually lists notices by title only; the
scope, reference number and deadline live one click deeper. This module takes the
HTML already fetched by the sweep, keeps the links that look like a notice or a
document, reads a bounded number of them (HTTP first, Chromium if needed),
and reports the pages that actually mention BHS / passenger screening.

It never writes to `resources`: findings are evidence for the judgement layer.
"""
from __future__ import annotations

import re
import sqlite3
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import daily_sweep as ds

REL = re.compile(
    r'(baggage|bhs|tender|bid\b|bids\b|rfq|rfp|procure|contract|solicit|notice|'
    r'opportunit|document|download|project|مناقص|عطاء|إعلان|مزايد|طرح)', re.I)
NOISE = re.compile(
    r'(login|sign-?in|register|privacy|cookie|terms|sitemap|contact|about|'
    r'careers|newsletter|subscribe|faq|help)', re.I)
ASSET = re.compile(r'\.(jpg|jpeg|png|gif|svg|css|js|ico|woff2?|zip|rar|xlsx?|docx?)($|\?)', re.I)
MAX_LINKS = 6
TTL_DAYS = 7
# A page can mention "x-ray" or "screening" without being an airport job at all
# (radiology equipment, port cargo scanning). Tender links therefore only count when
# the page also carries airport context or an explicit baggage term.
CTX = re.compile(r'(airport|air-port|terminal|aviation|aerodrome|مطار|صالة|طيران|'
                 r'baggage|bag room|bhs\b)', re.I)
BAGGAGE_TERMS = re.compile(r'(baggage|bhs|hbs|cbis|hold baggage)', re.I)


def ensure_schema(con):
    con.execute('''CREATE TABLE IF NOT EXISTS link_seen(
        url TEXT PRIMARY KEY, resource_id INTEGER, first_seen TEXT,
        last_seen TEXT, status TEXT, hits INTEGER)''')
    con.commit()


def _recent(con):
    cut = (datetime.now() - timedelta(days=TTL_DAYS)).isoformat(timespec='seconds')
    return {r[0] for r in con.execute('SELECT url FROM link_seen WHERE last_seen>=?', (cut,))}


STRONG_TEXT = re.compile(
    r'(tender|bid\b|bids\b|rfq|rfp|solicit|invitation|notice|announcement|award|'
    r'مناقص|عطاء|إعلان|مزايد|طرح)', re.I)
STRONG_URL = re.compile(
    r'/(tenders?|bids?|rfqs?|rfps?|notice|opportunit\w*|solicit\w*|award|'
    r'procurement)[s\-_/]', re.I)
DETAIL = re.compile(r'(/details?/|/view/|/notice/|/\d{3,})', re.I)


def extract(html, base, limit=MAX_LINKS):
    """Keep likely notice links, best first: strong anchor text, then URL shape."""
    host = urllib.parse.urlparse(base).netloc
    scored, seen = [], set()
    for m in re.finditer(r'(?is)<a\b[^>]*?href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', html or ''):
        href = m.group(1).strip()
        text = re.sub(r'\s+', ' ', re.sub(r'(?s)<[^>]+>', ' ', m.group(2))).strip()
        if href.startswith(('mailto:', 'javascript:', 'tel:', '#')) or ASSET.search(href):
            continue
        url = urllib.parse.urljoin(base, href).split('#')[0]
        if urllib.parse.urlparse(url).netloc != host:
            continue
        if NOISE.search(url) or NOISE.search(text):
            continue
        key = url.rstrip('/')
        if key in seen or key == base.rstrip('/'):
            continue
        score = 0
        if STRONG_TEXT.search(text):
            score += 3
        if STRONG_URL.search(urllib.parse.urlparse(url).path):
            score += 2
        if DETAIL.search(urllib.parse.urlparse(url).path):
            score += 1
        if REL.search(href) or REL.search(text):
            score += 1
        if score < 1:
            continue
        seen.add(key)
        scored.append((score, {'url': url, 'text': text[:80]}))
    scored.sort(key=lambda x: -x[0])
    out, uniq = [], set()
    for sc, link in scored:
        if link['url'] in uniq:
            continue
        uniq.add(link['url'])
        out.append(link)
        if len(out) >= limit:
            break
    return out


_ROBOTS = {}


def _disallow_map(base):
    """Disallow rules that apply to a generic crawler, cached per host."""
    parsed = urllib.parse.urlparse(base)
    host = parsed.netloc
    if host in _ROBOTS:
        return _ROBOTS[host]
    rules = []
    try:
        _, _, _, raw = ds.fetch(f'{parsed.scheme}://{host}/robots.txt')
        text = raw.decode('utf-8', 'ignore')
        applies = False
        for line in text.splitlines():
            line = line.split('#')[0].strip()
            if not line or ':' not in line:
                continue
            key, val = line.split(':', 1)
            key, val = key.strip().lower(), val.strip()
            if key == 'user-agent':
                applies = val == '*'
            elif key == 'disallow' and applies and val:
                rules.append(val)
    except Exception:  # noqa: BLE001
        rules = []
    _ROBOTS[host] = rules
    return rules


def robots_ok(base, path='/') -> bool:
    return not any(path.startswith(d) for d in _disallow_map(base))


def _read_one(url):
    try:
        status, final, ctype, raw = ds.fetch(url)
        if 'pdf' in ctype:
            text = ds.pdf_text_of(raw)
            return {'url': url, 'http': status, 'text': text, 'ctype': 'pdf', 'html': ''}
        body = raw.decode('utf-8', 'ignore')
        return {'url': url, 'http': status, 'text': ds.clean_text(body),
                'ctype': 'html', 'html': body}
    except Exception as exc:  # noqa: BLE001
        return {'url': url, 'http': None, 'text': '', 'ctype': '',
                'note': f'{type(exc).__name__}'}


def _near_context(text, hits, window=400):
    low = text.lower()
    for term in hits:
        for m in ds.PATTERNS[term].finditer(low):
            if CTX.search(low[max(0, m.start() - window): m.start() + window]):
                return True
    return False


def probe(con, results, stamp, max_links=MAX_LINKS, concurrency=6, use_browser=True,
          only_sections=('tender',)):
    """Follow one level from readable tender sources; return BHS-bearing findings."""
    ensure_schema(con)
    recent = _recent(con)
    queue, skipped = [], 0
    for item in results:
        if item['status'] != 'readable' or item.get('section') not in only_sections:
            continue
        html = item.get('html') or ''
        if not html:
            continue
        base = item.get('final_url') or item['url']
        links = extract(html, base, max_links)
        # When the plain-HTTP page is a JS shell with zero qualifying links,
        # do a quick headless render — exactly what the crawler always does
        # before extracting links.
        if not links and use_browser and ds.browser_fetch is not None:
            try:
                ready, _ = ds.browser_fetch.available()
                if ready:
                    res = ds.browser_fetch.render_urls([base], concurrency=1, timeout=25)
                    if res.get(base) and res[base].get('ok'):
                        links = extract(res[base].get('html') or '', base, max_links)
            except Exception:  # noqa: BLE001
                pass
        for link in links:
            if not robots_ok(base, urllib.parse.urlparse(link['url']).path or '/'):
                skipped += 1
                continue
            if link['url'] in recent:
                skipped += 1
                continue
            queue.append({**link, 'resource_id': item['resource_id'],
                          'country': item['country'], 'parent_title': item['title']})
    # one fetch per URL even when several portals link to the same notice
    uniq, seen = [], set()
    for q in queue:
        if q['url'] in seen:
            continue
        seen.add(q['url'])
        uniq.append(q)

    if not uniq:
        return {'probed': 0, 'skipped': skipped, 'findings': []}

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        fetched = list(pool.map(lambda q: _read_one(q['url']), uniq))

    if use_browser and ds.browser_fetch is not None:
        need = [f for f in fetched
                if len(f['text']) < 400 and ds.needs_browser({'status': 'blocked',
                                                              'note': f.get('note', ''),
                                                              'http': f.get('http')})]
        if need:
            ready, _ = ds.browser_fetch.available()
            if ready:
                try:
                    rendered = ds.browser_fetch.render_urls(
                        [f['url'] for f in need], concurrency=4, timeout=30)
                except Exception:  # noqa: BLE001
                    rendered = {}
                for f in need:
                    res = rendered.get(f['url'])
                    if res and res.get('ok'):
                        f['text'] = res.get('text') or ''
                        f['ctype'] = 'pdf' if res.get('pdf') else 'html'
                        f['html'] = res.get('html') or ''

    findings = []
    for meta, f in zip(uniq, fetched):
        text = f['text'] or ''
        hits = {}
        low = text.lower()
        for term in ds.TERMS:
            if len(term) < 3 and term not in ds.SHORT_OK:
                continue
            n = len(ds.PATTERNS[term].findall(low))
            if n:
                hits[term] = n
        status = 'readable' if len(text) >= 400 else 'blocked'
        con.execute('''INSERT INTO link_seen(url,resource_id,first_seen,last_seen,status,hits)
                       VALUES (?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET
                       last_seen=excluded.last_seen,status=excluded.status,hits=excluded.hits''',
                    (f['url'], meta['resource_id'], stamp, stamp, status, sum(hits.values())))
        # The term has to sit next to airport context, not merely somewhere on a page
        # whose footer lists every procuring entity in the country.
        ctx = any(BAGGAGE_TERMS.search(t) for t in hits) or _near_context(text, hits)
        if hits and status == 'readable' and ctx:
            snippet = ''
            for term in sorted(hits, key=lambda t: -hits[t])[:1]:
                found = ds.PATTERNS[term].search(low)
                if found:
                    p = found.start()
                    snippet = text[max(0, p - 140): p + 220]
            findings.append({'resource_id': meta['resource_id'], 'country': meta['country'],
                             'parent_title': meta['parent_title'], 'parent_url': None,
                             'url': f['url'], 'link_text': meta['text'],
                             'ctype': f['ctype'], 'http': f.get('http'),
                             'hits': hits, 'snippet': snippet})
    con.commit()
    findings.sort(key=lambda x: -sum(x['hits'].values()))
    return {'probed': len(uniq), 'skipped': skipped, 'findings': findings}
