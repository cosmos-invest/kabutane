import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


class BeginnerJourneyTests(unittest.TestCase):
    def test_home_has_route_roles_and_hidden_advanced_entries(self):
        html = read("index.html")
        self.assertIn('href="find.html"', html)
        self.assertIn('href="sitemap.html"', html)
        self.assertIn('href="practice.html"', html)
        self.assertNotIn('id="candidateGrid"', html)
        self.assertIn('id="candidateGrid"', read("find.html"))
        self.assertIn("assets/free-learning.css", html)

    def test_detail_follows_four_stage_order(self):
        html = read("detail.html")
        positions = [html.index(f'id="{marker}"') for marker in ("priceChart", "fundamentalsPanel", "marginBalancePanel", "detailLargeHoldingsPanel")]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("GCは上昇の予言ではなく", html)
        self.assertIn("機関投資家の空売り残高とは別", html)
        self.assertIn('class="panel advanced-panel"', html)

    def test_large_holdings_keeps_detail_optional(self):
        html = read("large-holdings.html")
        script = read("assets/large-holdings.js")
        self.assertIn("この画面だけで、売買を決めない", html)
        self.assertIn("機関投資家の空売り残高", html)
        self.assertIn("limit = 20", script)
        self.assertIn("保有目的の記載を読む", script)
        self.assertIn("訂正・その他", script)

    def test_learning_and_howto_repeat_same_route(self):
        learn = read("learn.html")
        howto = read("howto.html")
        self.assertIn("1社を、4つの問いで見る", learn)
        self.assertIn("信用売り残と機関空売りは別", learn)
        self.assertIn("具体例：大口の増加があっても、すぐ買わない", learn)
        self.assertIn("4つの問いを上から読む", howto)
        for marker in ("① 値動きはどう？", "② 会社の体力は？", "③ 需給は重くない？", "④ 大口はなぜ動いた？"):
            self.assertIn(marker, howto)

    def test_core_pages_share_journey_styles(self):
        for page in ("find.html", "detail.html", "large-holdings.html", "learn.html", "howto.html", "all-stocks.html", "watchlist.html"):
            self.assertIn("assets/beginner-journey.css?v=1", read(page), page)

    def test_pwa_promotes_beginner_route(self):
        sw = read("sw.js")
        manifest = json.loads(read("manifest.webmanifest"))
        self.assertRegex(sw, r'kabutane-pwa-v\d+')
        self.assertIn("./sitemap.html", sw)
        self.assertIn("./assets/beginner-journey.css?v=1", sw)
        shortcuts = {item["name"]: item["url"] for item in manifest["shortcuts"]}
        self.assertEqual(shortcuts["はじめての使い方"], "./howto.html")
        self.assertEqual(shortcuts["気になる株"], "./watchlist.html")
        self.assertNotIn("大口保有を見る", shortcuts)

    def test_premium_discovery_boundary_is_preserved(self):
        rules = read("AGENTS.md")
        all_stocks = read("all-stocks.html")
        detail = read("detail.html")
        self.assertIn("全機能無料公開", rules)
        self.assertNotIn('value="GC"', all_stocks)
        self.assertIn("暫定GC / 暫定DC", detail)

    def test_radar_is_the_primary_tool(self):
        html = read("premium-supply-beta.html")
        for key in ("premiumSearch", "premiumRows", "premiumDataDate", "premium-etf-pcf.html"):
            self.assertIn(key, html)
        for key in ("premiumStarterCards", "premiumPreviousReview", "premium-research.js", "ktHealthRows", "premiumLargeHolder"):
            self.assertNotIn(key, html)
        self.assertIn("最大92点", read("learn.html"))
        self.assertIn("買わずに観察を続けることも前進", read("learn.html"))


if __name__ == "__main__":
    unittest.main()
