"""Publisher images for the "今日更新" rail.

Each card shows a real picture from the source page (og:image, twitter:image) and
falls back to the publisher's icon. Files are cached under ``thumbs/`` next to the
HTML pages so the offline snapshot keeps working; nothing is written to SQLite and
nothing is committed as evidence -- these are decorative only.
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
THUMB_DIR = ROOT / 'thumbs'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
SIZE = (480, 270)
MAX_BYTES = 2_500_000


def _get(url, timeout=12):
    req = urllib.request.Request(url, headers={'User-Agent': UA,
                                               'Accept': 'image/*,text/html;q=0.9,*/*;q=0.8'})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(MAX_BYTES), (resp.headers.get('Content-Type') or '').lower()


def _apple_icon(page_url):
    try:
        raw, ctype = _get(page_url)
    except Exception:  # noqa: BLE001
        return None
    if 'html' not in ctype and 'xml' not in ctype:
        return None
    html = raw.decode('utf-8', 'ignore')[:400_000]
    m = re.search(r'<link[^>]+rel=["\']apple-touch-icon[^"\']*["\'][^>]+href=["\']([^"\']+)', html, re.I)
    return urllib.parse.urljoin(page_url, m.group(1)) if m else None


def _og_image(page_url):
    try:
        raw, ctype = _get(page_url)
    except Exception:  # noqa: BLE001
        return None
    if 'html' not in ctype and 'xml' not in ctype:
        return None
    html = raw.decode('utf-8', 'ignore')[:400_000]
    for pat in (r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)',
                r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image'):
        m = re.search(pat, html, re.I)
        if m:
            return urllib.parse.urljoin(page_url, m.group(1))
    return None


def _favicon(page_url):
    parsed = urllib.parse.urlparse(page_url)
    host = parsed.netloc
    return [f'{parsed.scheme}://{host}/favicon.ico',
            f'{parsed.scheme}://{host}/apple-touch-icon.png',
            f'https://icons.duckduckgo.com/ip3/{host}.ico',
            f'https://www.google.com/s2/favicons?domain={host}&sz=128']


def _logo_like(img) -> bool:
    """Logos sit on a flat background; photos do not. Cheap 8-colour histogram."""
    try:
        small = img.convert('RGB').resize((72, 72))
        counts = small.quantize(colors=8).getcolors()
        return max(c for c, _ in counts) / (72 * 72) > 0.42
    except Exception:  # noqa: BLE001
        return False


def _save(raw, dest: Path) -> bool:
    try:
        img = Image.open(io.BytesIO(raw)).convert('RGB')
    except Exception:  # noqa: BLE001
        return False
    w, h = img.size
    if w < 24 or h < 24:
        return False
    target = SIZE[0] / SIZE[1]
    cover = max(SIZE[0] / w, SIZE[1] / h)
    img = img.resize((max(1, int(w * cover)), max(1, int(h * cover))), Image.LANCZOS)
    left = (img.width - SIZE[0]) // 2
    top = (img.height - SIZE[1]) // 2
    img = img.crop((left, top, left + SIZE[0], top + SIZE[1]))
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, 'JPEG', quality=72, optimize=True)
    return True


def thumb_for(key: str, page_url: str) -> str | None:
    """Return a path relative to the HTML pages, or None when nothing usable."""
    if not page_url:
        return None
    name = hashlib.sha1(key.encode('utf-8')).hexdigest()[:12] + '.jpg'
    dest = THUMB_DIR / name
    if dest.exists() and not os.environ.get('THUMB_REBUILD'):
        return f'thumbs/{name}'
    candidates = [c for c in [_og_image(page_url), _apple_icon(page_url)]
                  if c] + _favicon(page_url)
    for src in candidates:
        try:
            raw, ctype = _get(src)
            if raw and ('image' in ctype or src.endswith(('.jpg', '.jpeg', '.png', '.ico', '.webp'))):
                if _save(raw, dest):
                    return f'thumbs/{name}'
        except Exception:  # noqa: BLE001
            continue
    return None


def attach(items, workers=6):
    """Fill item['thumb'] in place for every feed card."""
    def work(it):
        try:
            it['thumb'] = thumb_for(it.get('key') or it.get('title', ''), it.get('image_source') or it.get('url'))
        except Exception:  # noqa: BLE001
            it['thumb'] = None
        return it
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(work, items))
