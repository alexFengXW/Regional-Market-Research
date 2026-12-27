"""Offline checks for the Africa first-edition data and generated site."""
from __future__ import annotations

import json
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
OUT = REPO / "africa"


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


class AfricaData(unittest.TestCase):
    def setUp(self):
        self.countries = load("countries.json")
        self.leads = load("leads.json")
        self.tenders = load("tenders.json")
        self.history = load("history.json")
        self.news = load("news.json")
        self.videos = load("videos.json")
        self.all = self.leads + self.tenders + self.history + self.news + self.videos

    def test_all_54_un_m49_states(self):
        """Africa edition covers the 54 UN M49 member states, not a shortlist."""
        self.assertEqual(len(self.countries), 54)
        self.assertEqual(len({c["iso"] for c in self.countries}), 54)
        names = [c["name_zh"] for c in self.countries]
        for must in ("埃及", "南非", "尼日利亚", "阿尔及利亚", "佛得角", "塞舌尔",
                     "南苏丹", "埃斯瓦蒂尼", "圣多美和普林西比"):
            self.assertIn(must, names)
        # UN M49 subregion split: 6 + 16 + 9 + 18 + 5
        self.assertEqual(Counter(c["subregion"] for c in self.countries),
                         {"北非": 6, "西非": 16, "中非": 9, "东非": 18, "南部非洲": 5})
        self.assertNotIn("以色列", names)
        self.assertNotIn("西撒哈拉", names)
        # every country has macro + at least one airport, and a risk grade
        for c in self.countries:
            self.assertTrue(c["macro"].get("pop"), c["iso"])
            self.assertTrue(c["area_km2"], c["iso"])
            self.assertTrue(c["major_airports"], c["iso"])
            self.assertIn(c["risk"], {"high", "mid", "low"}, c["iso"])
        # world-bank gaps stay empty instead of being estimated
        for iso in ("er", "ss"):
            c = next(x for x in self.countries if x["iso"] == iso)
            self.assertIsNone(c["macro"]["gdp_usd"], iso)
        self.assertGreaterEqual(sum(len(c["major_airports"]) for c in self.countries), 150)

    def test_unique_curated_keys_and_expected_mix(self):
        keys = [x["item_key"] for x in self.all]
        self.assertEqual(len(keys), len(set(keys)))
        mix = Counter(x["kind"] for x in self.all)
        self.assertEqual(set(mix), {"lead_opportunity", "tender_notice",
                                   "historical_project", "country_news", "video"})
        self.assertGreaterEqual(mix["lead_opportunity"], 16)
        self.assertGreaterEqual(mix["tender_notice"], 8)
        self.assertEqual(mix["historical_project"], 18)
        self.assertGreaterEqual(mix["country_news"], 23)
        self.assertEqual(mix["video"], 6)
        tr = Counter(x["track"] for x in self.leads)
        self.assertGreaterEqual(tr["bhs"], 12)
        self.assertGreaterEqual(tr["passenger"], 4)
        self.assertEqual(set(tr) - {"bhs", "passenger"}, set())
        self.assertEqual(Counter(x["track"] for x in self.history), {"bhs": 12, "passenger": 6})

    def test_every_item_has_evidence_and_country(self):
        allowed = {c["name_zh"] for c in self.countries} | {"跨区域"}
        for x in self.all:
            self.assertIn(x["country"], allowed, x["item_key"])
            self.assertTrue(x["source_url"].startswith(("http://", "https://")), x["item_key"])
            self.assertTrue((x.get("details") or {}).get("note"), x["item_key"])
            if x["kind"] not in ("country_news", "video"):
                self.assertTrue(x.get("parts"), x["item_key"])

    def test_video_section_uses_global_references_with_local_thumbs(self):
        self.assertEqual(len(self.videos), 6)
        for x in self.videos:
            self.assertEqual(x["track"], "passenger")
            self.assertEqual(x["country"], "跨区域")
            self.assertTrue(x["details"]["thumbnail_url"].startswith("thumbs/video-"))
            self.assertTrue((REPO / "africa" / x["details"]["thumbnail_url"]).is_file())
            self.assertIn("非非洲装机", x["details"]["note"])
            self.assertTrue(x["details"]["video_url"].startswith("https://www.youtube.com/watch?v="))

    def test_single_open_tender_is_recent_and_not_expired(self):
        op = [x for x in self.tenders if x["status"] == "open"]
        self.assertEqual(len(op), 1)
        self.assertEqual(op[0]["item_key"], "af-za-cpt-bhs-controls-2026")
        self.assertGreaterEqual(op[0]["details"]["deadline"], "2026-12-25")
        self.assertEqual(op[0]["details"]["reference"], "CTIA8277/2026/RFP")
        self.assertEqual(op[0]["track"], "bhs")
        self.assertGreaterEqual(sum(1 for x in self.tenders if x["status"] == "closed"), 7)

    def test_resources_and_palette(self):
        r = load("resources.json")
        self.assertEqual(len(r["portals"]), 20)
        self.assertEqual(len(r["specialists"]), 9)
        self.assertEqual(len(r["monitors"]), 10)
        self.assertIn("0B3B2E".lower(), (ROOT / "build.py").read_text(encoding="utf-8").lower())

    def test_built_pages_exist(self):
        for name in ("index.html", "leads.html", "tenders.html", "history.html", "economy.html", "about.html"):
            self.assertTrue((OUT / name).is_file(), name)
        for c in self.countries:
            self.assertTrue((OUT / f"country-{c['iso']}.html").is_file(), c["iso"])
        self.assertTrue((OUT / "assets" / "非洲54国重点机场.xlsx").is_file())
        self.assertTrue((OUT / "assets" / "region-map-africa.svg").is_file())
        self.assertTrue((OUT / "assets" / "region-map-africa-wide.svg").is_file())


if __name__ == "__main__":
    unittest.main()
