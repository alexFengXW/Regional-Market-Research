"""Publisher images for the "今日更新" rail.

Order of preference:
1. the page's own share image (og:image / twitter:image / image_src) when it is
   large enough to look sharp at card size;
2. a designed brand tile with crisp type when the only image available is a
   small logo or a low-resolution banner.

Files live under ``thumbs/`` next to the HTML so the offline snapshot works.
Nothing is written to SQLite: these are decoration, never evidence.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
THUMB_DIR = ROOT / 'thumbs'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
SIZE = (640, 360)
MANIFEST = ROOT / 'thumbs' / 'kinds.json'
MAX_BYTES = 4_000_000
SHARP_WIDTH = 470          # below this a photo looks soft once cropped to the card
FONT_BOLD = [r'C:\Windows\Fonts\msyhbd.ttc', r'C:\Windows\Fonts\segoeuib.ttf',
             r'C:\Windows\Fonts\arialbd.ttf']
FONT_REG = [r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\segoeui.ttf',
            r'C:\Windows\Fonts\arial.ttf']


def _get(url, timeout=6):
    req = urllib.request.Request(url, headers={'User-Agent': UA,
                                               'Accept': 'image/*,text/html;q=0.9,*/*;q=0.8'})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(MAX_BYTES), (resp.headers.get('Content-Type') or '').lower()


def _font(paths, size):
    for p in paths:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _page_candidates(page_url):
    """All share-image candidates on the page, best guess first."""
    try:
        raw, ctype = _get(page_url, timeout=15)
    except Exception:  # noqa: BLE001
        return []
    if 'html' not in ctype and 'xml' not in ctype:
        return []
    html = raw.decode('utf-8', 'ignore')[:600_000]
    found = []
    for pat in (r'<meta[^>]+property=["\']og:image(?::secure_url)?["\'][^>]+content=["\']([^"\']+)',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image',
                r'<meta[^>]+name=["\']twitter:image(?::src)?["\'][^>]+content=["\']([^"\']+)',
                r'<link[^>]+rel=["\']image_src["\'][^>]+href=["\']([^"\']+)',
                r'<link[^>]+rel=["\']apple-touch-icon[^"\']*["\'][^>]+href=["\']([^"\']+)'):
        for m in re.finditer(pat, html, re.I):
            url = urllib.parse.urljoin(page_url, m.group(1))
            if url not in found:
                found.append(url)
    parsed = urllib.parse.urlparse(page_url)
    found += [f'{parsed.scheme}://{parsed.netloc}/favicon.ico',
              f'https://icons.duckduckgo.com/ip3/{parsed.netloc}.ico',
              f'https://www.google.com/s2/favicons?domain={parsed.netloc}&sz=128']
    return found


def _logo_like(img) -> bool:
    """Logos sit on a flat background; photos do not. Cheap 8-colour histogram."""
    try:
        small = img.convert('RGB').resize((72, 72))
        counts = small.quantize(colors=8).getcolors()
        return max(c for c, _ in counts) / (72 * 72) > 0.42
    except Exception:  # noqa: BLE001
        return False


def _mark_tile(name):
    try:
        data = json.loads(MANIFEST.read_text(encoding='utf-8')) if MANIFEST.exists() else {}
    except Exception:  # noqa: BLE001
        data = {}
    data[name] = 'tile'
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(data), encoding='utf-8')


def _is_tile(name):
    try:
        return json.loads(MANIFEST.read_text(encoding='utf-8')).get(name) == 'tile'
    except Exception:  # noqa: BLE001
        return False


def _tile(dest, country, host, name=''):
    """A deliberately designed placeholder: sharp type beats a blurry screenshot."""
    w, h = SIZE
    img = Image.new('RGB', SIZE)
    draw = ImageDraw.Draw(img)
    tones = [(12, 92, 112), (16, 74, 104), (26, 82, 88), (10, 66, 84), (22, 88, 96)]
    base = tones[abs(hash((country or '') + (host or ''))) % len(tones)]
    for y in range(h):
        t = y / h
        draw.line([(0, y), (w, y)],
                  fill=(int(base[0] + 5 * t), int(base[1] * (1 - .62 * t)), int(base[2] * (1 - .58 * t))))
    for i, (cx, cy, r) in enumerate(((w - 70, 54, 96), (w - 150, h - 30, 62))):
        draw.ellipse([cx - r, cy - r, cx + r, cy + r],
                     outline=(255, 255, 255, 26) if i == 0 else (255, 255, 255, 16), width=2)
    draw.rectangle([0, h - 4, w, h], fill=(180, 185, 5))
    title = (country or '待定')[:12]
    f_big = _font(FONT_BOLD, 62)
    f_small = _font(FONT_REG, 21)
    draw.text((42, h // 2 - 34), title, font=f_big, fill=(255, 255, 255))
    label = re.sub(r'^(www|careers|jobs)\.', '', host or '')[:34]
    if label:
        draw.text((44, h // 2 + 42), label, font=f_small, fill=(206, 232, 236))
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, 'JPEG', quality=86, optimize=True)
    if name:
        _mark_tile(name)
    return True


def _cover(raw, dest):
    try:
        img = Image.open(io.BytesIO(raw)).convert('RGB')
    except Exception:  # noqa: BLE001
        return False
    w, h = img.size
    if w < 24 or h < 24 or w < SHARP_WIDTH:
        return False
    cover = max(SIZE[0] / w, SIZE[1] / h)
    img = img.resize((max(1, int(w * cover)), max(1, int(h * cover))), Image.LANCZOS)
    left = (img.width - SIZE[0]) // 2
    top = (img.height - SIZE[1]) // 2
    img = img.crop((left, top, left + SIZE[0], top + SIZE[1]))
    img = img.filter(ImageFilter.UnsharpMask(radius=1.1, percent=55, threshold=3))
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, 'JPEG', quality=78, optimize=True)
    return True


def thumb_for(key, page_url, country=''):
    if not page_url:
        return None
    name = hashlib.sha1(key.encode('utf-8')).hexdigest()[:12] + '.jpg'
    dest = THUMB_DIR / name
    if dest.exists() and not os.environ.get('THUMB_REBUILD'):
        return f'thumbs/{name}'
    host = urllib.parse.urlparse(page_url).netloc
    for src in _page_candidates(page_url):
        try:
            raw, ctype = _get(src)
        except Exception:  # noqa: BLE001
            continue
        if not raw or not ('image' in ctype or src.split('?')[0].endswith(
                ('.jpg', '.jpeg', '.png', '.webp', '.ico'))):
            continue
        try:
            probe = Image.open(io.BytesIO(raw))
        except Exception:  # noqa: BLE001
            continue
        if probe.width < SHARP_WIDTH or _logo_like(probe):
            continue
        if _cover(raw, dest):
            return f'thumbs/{name}'
    return f'thumbs/{name}' if _tile(dest, country, host, name) else None


def attach(items, workers=8, budget=25):
    """Fill item['thumb'] in place, but never let image fetching stall a rebuild.

    With 40+ cards a slow publisher would otherwise block the daily run for
    minutes; anything unfinished at the deadline simply gets the brand tile.
    """
    from concurrent.futures import as_completed, TimeoutError as FTimeout

    def work(it):
        try:
            it['thumb'] = thumb_for(it.get('key') or it.get('title', ''),
                                    it.get('image_source') or it.get('url'),
                                    it.get('country') or '')
            it['thumb_tile'] = bool(it['thumb']) and _is_tile(it['thumb'].split('/')[-1])
        except Exception:  # noqa: BLE001
            it['thumb'] = None
            it['thumb_tile'] = False
        return it

    if not items:
        return items
    done = set()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(work, it): it for it in items}
        try:
            for fut in as_completed(futures, timeout=budget):
                done.add(id(futures[fut]))
        except FTimeout:
            pass
    for it in items:
        if id(it) not in done:
            name = hashlib.sha1((it.get('key') or it.get('title', '')).encode('utf-8')).hexdigest()[:12] + '.jpg'
            host = urllib.parse.urlparse(it.get('image_source') or it.get('url') or '').netloc
            it['thumb'] = f'thumbs/{name}' if _tile(THUMB_DIR / name, it.get('country') or '', host, name) else None
            it['thumb_tile'] = True
    return items
