"""Fetch ADM1 boundaries from geoBoundaries (CC BY 4.0) for the countries where
Natural Earth's 10m admin-1 is out of date (Kenya still 8 provinces, Ghana 10
regions, Morocco 16 incl. Western Sahara, Uganda 112 vs 135 districts, ...).

Writes one merged, simplified GeoJSON used by country_maps.py in preference to
the Natural Earth subset for those ISO3 codes.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

from shapely.geometry import mapping, shape

OUT = Path(r"C:/Users/Alexf/.wpscomate/agent/projects/bhs-radar/airport_radar/data/admin1_gb.geojson")
API = "https://www.geoboundaries.org/api/current/gbOpen/{iso}/ADM1/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")

TARGETS = {
    "KEN": "肯尼亚", "GHA": "加纳", "MAR": "摩洛哥", "UGA": "乌干达",
    "ETH": "埃塞俄比亚", "TZA": "坦桑尼亚", "IDN": "印度尼西亚",
    "CIV": "科特迪瓦", "SGP": "新加坡", "ZAF": "南非", "NGA": "尼日利亚",
}


def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=120) as r:
        raw = r.read()
    return raw if binary else raw.decode("utf-8")


def main():
    out, report = [], []
    for iso3, name_zh in TARGETS.items():
        meta = json.loads(get(API.format(iso=iso3)))
        url, year = meta.get("gjDownloadURL"), meta.get("boundaryYearRepresented")
        if not url:
            print(f"{iso3}: no download url")
            continue
        try:
            data = json.loads(get(url))
        except Exception as e:  # noqa: BLE001
            print(f"{iso3}: fetch failed {type(e).__name__}: {e}")
            continue
        n = 0
        for f in data.get("features", []):
            try:
                g = shape(f["geometry"]).simplify(0.004, preserve_topology=True)
            except Exception:  # noqa: BLE001
                continue
            if g.is_empty:
                continue
            p = f.get("properties") or {}
            label = (p.get("shapeName") or p.get("shapeISO") or p.get("name") or "").strip()
            out.append({"type": "Feature",
                        "properties": {"adm0_a3": iso3, "name": label,
                                       "name_en": label, "country_zh": name_zh,
                                       "source": f"geoBoundaries ADM1 {year}"},
                        "geometry": mapping(g)})
            n += 1
        report.append((iso3, name_zh, n, year))
        print(f"{iso3} {name_zh}: {n} units, vintage {year}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"type": "FeatureCollection", "features": out},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {len(out)} features -> {OUT.stat().st_size/1024/1024:.2f} MB")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
