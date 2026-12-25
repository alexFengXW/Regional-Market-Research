"""Offline checks for the Southeast-Asia first-edition data and generated site."""
from __future__ import annotations

import json
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
OUT = REPO / "sea"

def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))

class SeaData(unittest.TestCase):
    def setUp(self):
        self.countries = load("countries.json")
        self.leads = load("leads.json")
        self.tenders = load("tenders.json")
        self.history = load("history.json")
        self.news = load("news.json")
        self.videos = load("videos.json")
        self.all = self.leads + self.tenders + self.history + self.news + self.videos

    def test_eleven_markets_and_airports(self):
        self.assertEqual(len(self.countries), 11)
        self.assertEqual(len({c["iso"] for c in self.countries}), 11)
        self.assertEqual(sum(len(c["major_airports"]) for c in self.countries), 38)
        names = [c["name_zh"] for c in self.countries]
        for n in ("印度尼西亚", "泰国", "越南", "菲律宾", "马来西亚", "新加坡",
                  "缅甸", "柬埔寨", "老挝", "文莱", "东帝汶"):
            self.assertIn(n, names)
        # the three other radars must not leak in
        for n in ("埃及", "沙特阿拉伯", "南非"):
            self.assertNotIn(n, names)

    def test_unique_curated_keys_and_expected_mix(self):
        keys = [x["item_key"] for x in self.all]
        self.assertEqual(len(keys), len(set(keys)))
        mix = Counter(x["kind"] for x in self.all)
        self.assertEqual(mix, {"lead_opportunity": 10, "tender_notice": 3,
                               "historical_project": 9, "country_news": 13})
        self.assertEqual(self.videos, [])
        self.assertEqual(Counter(x["track"] for x in self.history), {"bhs": 5, "security": 4})
        self.assertTrue(all(x["track"] == "bhs" for x in self.leads))

    def test_every_item_has_evidence_and_country(self):
        allowed = {c["name_zh"] for c in self.countries} | {"跨区域"}
        for x in self.all:
            self.assertIn(x["country"], allowed, x["item_key"])
            self.assertTrue(x["source_url"].startswith(("http://", "https://")), x["item_key"])
            self.assertTrue((x.get("details") or {}).get("note"), x["item_key"])
            self.assertTrue((x.get("details") or {}).get("evidence_urls"), x["item_key"])
            if x["kind"] != "country_news":
                self.assertTrue(x.get("parts"), x["item_key"])

    def test_tenders_are_dated_and_closed(self):
        self.assertEqual(len(self.tenders), 3)
        for x in self.tenders:
            d = x["details"]
            self.assertIn(x["status"], ("open", "closed"), x["item_key"])
            self.assertTrue(d.get("deadline"), x["item_key"])
            self.assertTrue(d.get("buyer"), x["item_key"])
            self.assertTrue(d.get("official_notice_url"), x["item_key"])
            self.assertTrue(d["deadline"] < "2026-12-25")
        self.assertEqual(sum(1 for x in self.tenders if x["status"] == "closed"), 3)

    def test_history_covers_regional_suppliers_and_security(self):
        text = " ".join(x["title"] + json.dumps(x["details"], ensure_ascii=False) for x in self.history)
        for token in ("Vanderlande", "SureScan", "Rohde & Schwarz", "SITA"):
            self.assertIn(token, text)
        self.assertGreaterEqual(sum(1 for x in self.history if x["track"] == "security"), 4)

    def test_airports_have_owner_and_codes(self):
        for c in self.countries:
            self.assertTrue(c["major_airports"], c["name_zh"])
            for a in c["major_airports"]:
                self.assertTrue(a.get("owner"), a.get("iata"))
                self.assertTrue(a.get("operator"), a.get("iata"))
                self.assertTrue(a.get("bhs"), a.get("iata"))
                self.assertRegex(a.get("iata", ""), r"^[A-Z]{3}$")

    def test_resources_probe_and_palette(self):
        r = load("resources.json")
        self.assertEqual(len(r["portals"]), 14)
        self.assertEqual(len(r["specialists"]), 9)
        self.assertEqual(len(r["monitors"]), 11)
        self.assertEqual(len(r["economy_extra"]), 8)
        for p in r["portals"]:
            self.assertIn(p["probe"]["status"], ("list", "partial", "blocked"), p["title"])
        build = (ROOT / "build.py").read_text(encoding="utf-8").lower()
        self.assertIn("#1a5b86", build)   # shallow-sea blue, lighter than the ME teal
        self.assertIn("#2aa08a", build)
        self.assertNotIn("africa_radar", build)

    def test_built_pages_exist(self):
        for name in ("index.html", "leads.html", "tenders.html", "history.html", "economy.html", "about.html"):
            self.assertTrue((OUT / name).is_file(), name)
        for c in self.countries:
            self.assertTrue((OUT / f"country-{c['iso']}.html").is_file(), c["iso"])
        self.assertTrue((OUT / "assets" / "东南亚11国重点机场.xlsx").is_file())
        self.assertTrue((OUT / "assets" / "region-map-sea.svg").is_file())
        self.assertTrue((OUT / "assets" / "region-map-sea-wide.svg").is_file())
        for iso in ("id", "th", "vn", "ph", "my", "sg", "mm", "kh", "la", "bn", "tl"):
            self.assertTrue((OUT / "thumbs" / "flags" / f"{iso}.png").is_file(), iso)

if __name__ == "__main__":
    unittest.main()
