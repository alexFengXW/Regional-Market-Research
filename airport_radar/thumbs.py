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
ISO = {'叙利亚': 'sy', '黎巴嫩': 'lb', '塞浦路斯': 'cy', '伊拉克': 'iq', '约旦': 'jo',
       '科威特': 'kw', '沙特阿拉伯': 'sa', '巴林': 'bh', '卡塔尔': 'qa', '阿联酋': 'ae',
       '阿曼': 'om', '也门': 'ye'}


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


def _upgrade_url(url):
    """WordPress-style ``-300x200`` thumbnails usually have a full-size sibling."""
    return re.sub(r'-\d{2,4}x\d{2,4}(?=\.[a-z]{3,4}(?:$|\?))', '', url)


def _page_candidates(page_url):
    """Every plausible lead image on the page, best guess first."""
    try:
        raw, ctype = _get(page_url, timeout=15)
    except Exception:  # noqa: BLE001
        return []
    if 'html' not in ctype and 'xml' not in ctype:
        return []
    html = raw.decode('utf-8', 'ignore')[:900_000]
    found = []

    def add(url):
        if not url:
            return
        url = url.strip().replace('&amp;', '&')
        if url.startswith('//'):
            url = 'https:' + url
        elif url.startswith('/'):
            url = urllib.parse.urljoin(page_url, url)
        if not url.startswith('http'):
            return
        for candidate in (_upgrade_url(url), url):
            if candidate not in found:
                found.append(candidate)

    for pat in (r'<meta[^>]+property=["\']og:image(?::secure_url)?["\'][^>]+content=["\']([^"\']+)',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image',
                r'<meta[^>]+name=["\']twitter:image(?::src)?["\'][^>]+content=["\']([^"\']+)',
                r'<link[^>]+rel=["\']image_src["\'][^>]+href=["\']([^"\']+)',
                r'"image"\s*:\s*\{[^}]*"url"\s*:\s*"([^"]+)"',
                r'"image"\s*:\s*"([^"]+\.(?:jpg|jpeg|png|webp))"'):
        for m in re.finditer(pat, html, re.I):
            add(m.group(1))

    for m in re.finditer(r'<img[^>]+>', html, re.I):
        tag = m.group(0)
        if re.search(r'(logo|icon|sprite|avatar|placeholder|badge)', tag, re.I):
            continue
        for attr in (r'srcset=["\']([^"\']+)', r'data-src=["\']([^"\']+)', r'src=["\']([^"\']+)'):
            hit = re.search(attr, tag, re.I)
            if not hit:
                continue
            value = hit.group(1).split(',')[0].strip().split(' ')[0]
            if re.search(r'\.(svg|gif)$', value, re.I):
                continue
            add(value)
            break

    parsed = urllib.parse.urlparse(page_url)
    found += [f'{parsed.scheme}://{parsed.netloc}/favicon.ico',
              f'https://icons.duckduckgo.com/ip3/{parsed.netloc}.ico',
              f'https://www.google.com/s2/favicons?domain={parsed.netloc}&sz=128']
    return found[:24]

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


TONE = {'lead': ((12, 92, 112), (8, 58, 74)),
        'tender': ((18, 74, 104), (9, 46, 66)),
        'economy': ((20, 84, 88), (9, 52, 58)),
        'history': ((26, 88, 96), (12, 60, 66))}


def _motif(draw, w, h, kind, tint=(255, 255, 255), shift=0, seed=0):
    """A small flat illustration of what the card is about, not just type."""
    a1 = tint + (46,)
    a2 = tint + (26,)
    cx, cy = w - 108 + shift, h // 2

    if kind == 'tender':
        draw.rounded_rectangle([cx - 62, cy - 68, cx + 40, cy + 62], 8, outline=a1, width=3)
        for i in range(4):
            y = cy - 40 + i * 20
            draw.line([(cx - 40, y), (cx + 4 if i < 3 else cx + 18, y)], fill=a2, width=4)
        draw.ellipse([cx - 4, cy + 4, cx + 52, cy + 60], outline=(180, 185, 5, 150), width=5)
        draw.ellipse([cx + 12, cy + 20, cx + 36, cy + 44], fill=(180, 185, 5, 90))
    elif kind == 'economy':
        base = cy + 62
        base_h = (46, 78, 62, 104, 88)
        heights = tuple(max(24, x + ((seed >> (i * 3)) % 5 - 2) * 9) for i, x in enumerate(base_h))
        for i, hh in enumerate(heights):
            x = cx - 88 + i * 36
            draw.rounded_rectangle([x, base - hh, x + 20, base], 4, fill=a2 if i % 2 else a1)
        pts = [(cx - 88 + i * 36 + 10, base - hh - 16) for i, hh in enumerate(heights)]
        draw.line(pts, fill=(180, 185, 5, 190), width=4, joint='curve')
        for x, y in pts:
            draw.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(180, 185, 5, 220))
    elif kind == 'history':
        draw.rounded_rectangle([cx - 92, cy + 26, cx + 84, cy + 52], 13, fill=a2)
        for i, dx in enumerate((-58, -6, 46)):
            draw.rounded_rectangle([cx + dx - 20, cy - 32, cx + dx + 20, cy + 26], 7, outline=a1, width=3)
            draw.line([(cx + dx, cy - 26), (cx + dx, cy + 18)], fill=a2, width=3)
    else:
        draw.ellipse([cx - 96, cy - 96, cx + 96, cy + 96], outline=a2, width=2)
        draw.ellipse([cx - 66, cy - 66, cx + 66, cy + 66], outline=a2, width=2)
        draw.arc([cx - 92, cy - 92, cx + 92, cy + 92], 205, 335, fill=(180, 185, 5, 170), width=4)
        draw.line([(cx - 118, cy + 74), (cx + 118, cy + 74)], fill=a1, width=5)
        draw.rectangle([cx - 26, cy - 34, cx + 22, cy + 74], fill=(9, 40, 54, 210))
        draw.rectangle([cx - 26, cy - 34, cx + 22, cy - 20], fill=a1)
        draw.rectangle([cx - 14, cy + 4, cx + 10, cy + 74], fill=a2)
        draw.line([(cx + 2, cy - 66), (cx + 2, cy - 34)], fill=a1, width=4)


def _fit(draw, text, paths, size, max_width, floor=26):
    while size > floor:
        font = _font(paths, size)
        if draw.textlength(text, font=font) <= max_width:
            return font
        size -= 3
    return _font(paths, floor)


def _flag_plate(img, box_w, box_h, iso, pos):
    """Paste a national flag at 3:2 with rounded corners and a soft edge."""
    src = THUMB_DIR / 'flags' / f'{iso}.png'
    if not src.exists():
        return False
    try:
        flag = Image.open(src).convert('RGBA')
    except Exception:  # noqa: BLE001
        return False
    # keep the flag's own aspect: fit it inside the plate box
    ratio = min(box_w / flag.width, box_h / flag.height)
    size = (max(1, int(flag.width * ratio)), max(1, int(flag.height * ratio)))
    flag = flag.resize(size, Image.LANCZOS)
    mask = Image.new('L', size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], 10, fill=255)
    x, y = pos
    # a soft drop shadow so the flag reads as a plate, not a pasted rectangle
    shadow = Image.new('RGBA', (size[0] + 24, size[1] + 24), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([10, 12, size[0] + 10, size[1] + 12], 12,
                                             fill=(0, 0, 0, 90))
    shadow = shadow.filter(ImageFilter.GaussianBlur(7))
    img.paste(Image.alpha_composite(
        Image.new('RGBA', shadow.size, (0, 0, 0, 0)), shadow), (x - 12, y - 12),
        shadow.split()[-1])
    img.paste(flag, (x, y), mask)
    ImageDraw.Draw(img, 'RGBA').rounded_rectangle(
        [x - 1, y - 1, x + size[0], y + size[1]], 10, outline=(255, 255, 255, 70), width=2)
    return True


def _tile(dest, country, host, name='', kind='', seed='', publisher=''):
    """Stand-in card: the country's flag when the publisher offers no usable photo.

    A flag is a real visual anchor for a reader scanning for "which country is
    this"; a plate of initials is not. Items outside the twelve countries keep
    the flat motif instead of inventing a flag.
    """
    w, h = SIZE
    img = Image.new('RGBA', SIZE, (255, 255, 255, 255))
    draw = ImageDraw.Draw(img, 'RGBA')
    top, bottom = TONE.get(kind or 'lead', TONE['lead'])
    for y in range(h):
        t = y / h
        draw.line([(0, y), (w, y)], fill=(int(top[0] + (bottom[0] - top[0]) * t),
                                          int(top[1] + (bottom[1] - top[1]) * t),
                                          int(top[2] + (bottom[2] - top[2]) * t), 255))
    digest = hashlib.sha1(str(seed).encode()).hexdigest()
    label = (country or '').strip()
    iso = ISO.get(label, '')
    if iso and _flag_plate(img, 286, 200, iso, (56, 74)):
        draw = ImageDraw.Draw(img, 'RGBA')
        font = _fit(draw, label, FONT_BOLD, 46, 196, floor=28)
        draw.text((372, 88), label, font=font, fill=(255, 255, 255))
        draw.rectangle([372, 156, 412, 160], fill=(180, 185, 5))
        sub = publisher or re.sub(r'^(www|careers|jobs)\.', '', host or '')[:24]
        if sub:
            draw.text((372, 174), sub[:24], font=_font(FONT_REG, 17), fill=(198, 226, 231))
        draw.text((372, 202), '来源页无配图', font=_font(FONT_REG, 14), fill=(140, 178, 187))
    else:
        _motif(draw, w, h, kind or 'lead', shift=int(digest[:2], 16) % 34 - 17,
               seed=int(digest[2:8], 16))
        if label:
            font = _fit(draw, label, FONT_BOLD, 48, 320, floor=26)
            draw.text((56, 128), label, font=font, fill=(255, 255, 255))
        sub = publisher or re.sub(r'^(www|careers|jobs)\.', '', host or '')[:26]
        if sub:
            draw.text((56, 196), sub[:30], font=_font(FONT_REG, 18), fill=(198, 226, 231))
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.convert('RGB').save(dest, 'JPEG', quality=88, optimize=True)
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


def thumb_for(key, page_url, country='', kind='', publisher=''):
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
    return f'thumbs/{name}' if _tile(dest, country, host, name, kind, key, publisher) else None


def attach(items, workers=8, budget=None):
    """Fill item['thumb'] in place, but never let image fetching stall a rebuild.

    With 40+ cards a slow publisher would otherwise block the daily run for
    minutes; anything unfinished at the deadline simply gets the brand tile.
    """
    from concurrent.futures import as_completed, TimeoutError as FTimeout

    def work(it):
        try:
            it['thumb'] = thumb_for(it.get('key') or it.get('title', ''),
                                    it.get('image_source') or it.get('url'),
                                    it.get('country') or '', it.get('accent') or '',
                                    it.get('publisher') or '')
            it['thumb_tile'] = bool(it['thumb']) and _is_tile(it['thumb'].split('/')[-1])
        except Exception:  # noqa: BLE001
            it['thumb'] = None
            it['thumb_tile'] = False
        return it

    if not items:
        return items
    budget = budget or float(os.environ.get('THUMB_BUDGET', '25'))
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
            it['thumb'] = f'thumbs/{name}' if _tile(THUMB_DIR / name, it.get('country') or '', host, name, it.get('accent') or '', it.get('key') or '', it.get('publisher') or '') else None
            it['thumb_tile'] = True
    return items
