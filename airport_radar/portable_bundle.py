#!/usr/bin/env python3
"""Build a folder-based portable copy of the radar site.

Why a folder instead of the older single-file bundle:
- the site already contains all data inline, so the pages work from file://;
- a folder preserves the original page layout and avoids the double header
  caused by wrapping every page in an iframe shell;
- local images are kept as relative files, so lazy-loaded thumbnails and
  country flags load normally after the zip is extracted.

The output is a top-level folder plus a zip that extracts to that folder, so
the recipient can double-click index.html without installing Python or
starting a server.  `dist/` is intentionally ignored by Git; the builder is
the version-controlled source.
"""
from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
NAME = '德利BHS资源雷达-便携版'
DEFAULT_DIR = REPO / 'dist' / NAME
DEFAULT_ZIP = REPO / 'dist' / f'{NAME}.zip'

PAGES = (
    'index.html',
    'leads.html',
    'tenders.html',
    'history.html',
    'economy.html',
)


def _copy_page(src: Path, dst: Path) -> None:
    text = src.read_text(encoding='utf-8')
    # The admin page needs the local API; it has no meaning in a static copy.
    text = text.replace('<a href="admin.html" class="admin-link">维护后台</a>', '')
    dst.write_text(text, encoding='utf-8')


def build(out_dir: Path = DEFAULT_DIR, zip_path: Path | None = DEFAULT_ZIP) -> tuple[Path, Path | None]:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    (out_dir / 'airport_radar').mkdir(parents=True)

    shutil.copy2(REPO / 'index.html', out_dir / 'index.html')

    ar = out_dir / 'airport_radar'
    for name in PAGES:
        _copy_page(ROOT / name, ar / name)
    for page in sorted(ROOT.glob('country-*.html')):
        _copy_page(page, ar / page.name)
    for asset_dir in ('thumbs', 'assets'):
        shutil.copytree(ROOT / asset_dir, ar / asset_dir)
    shutil.copy2(ROOT / 'logo.png', ar / 'logo.png')

    # Keep the documentation links on the landing page usable offline.
    for doc in ('README.md', 'CHANGELOG.md', 'airport_radar/README.md',
                'airport_radar/DAILY_RUNBOOK.md'):
        src = REPO / doc
        if not src.is_file():
            continue
        dst = out_dir / doc
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    note = (
        '德利BHS资源雷达 · 便携版\n\n'
        '1. 解压后保持“德利BHS资源雷达-便携版”文件夹完整，不要只把 index.html 单独拿出来。\n'
        '2. 双击文件夹里的 index.html 即可浏览，不需要安装 Python，也不需要启动服务器。\n'
        '3. 顶部入口、页面导航和国家下拉都可以直接切换；页面、图片、地图都在 airport_radar 子目录。\n'
        '4. 原文链接和“文档”里的外部链接需要联网；“维护后台”及归档/提交按钮依赖本机服务，便携版不提供。\n'
        '5. 每次日更后在本机仓库运行 python airport_radar/portable_bundle.py 重新生成压缩包。\n'
    )
    (out_dir / '使用说明.txt').write_text(note, encoding='utf-8')
    (out_dir / '打开雷达.bat').write_text(
        '@echo off\r\nstart "" "%~dp0index.html"\r\n', encoding='utf-8')

    zpath = None
    if zip_path:
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for f in sorted(out_dir.rglob('*')):
                if f.is_file():
                    z.write(f, f'{out_dir.name}/{f.relative_to(out_dir).as_posix()}')
        zpath = zip_path
    return out_dir, zpath


def main() -> None:
    ap = argparse.ArgumentParser(description='生成可双击打开的便携版文件夹和压缩包')
    ap.add_argument('--out-dir', default=str(DEFAULT_DIR))
    ap.add_argument('--zip', default=str(DEFAULT_ZIP))
    args = ap.parse_args()
    out_dir, zpath = build(Path(args.out_dir), Path(args.zip) if args.zip else None)
    size = sum(f.stat().st_size for f in out_dir.rglob('*') if f.is_file()) / 1024 / 1024
    print(f'written: {out_dir} ({size:.1f} MB, {sum(1 for f in out_dir.rglob("*") if f.is_file())} files)')
    if zpath:
        print(f'written: {zpath} ({zpath.stat().st_size/1024/1024:.1f} MB)')


if __name__ == '__main__':
    main()
