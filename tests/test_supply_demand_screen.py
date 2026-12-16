from __future__ import annotations

from pathlib import Path
import unittest

from scripts.build_supply_demand_screen import recent_weeks, score_history

ROOT = Path(__file__).resolve().parents[1]


class SupplyDemandScreenTests(unittest.TestCase):
    def test_scores_buy_balance_reduction_and_ratio_improvement(self) -> None:
        history = [
            {"date": "2026-07-03", "buy_balance": 200000, "sell_balance": 20000, "ratio": 10.0, "buy_change": 0},
            {"date": "2026-07-10", "buy_balance": 180000, "sell_balance": 22000, "ratio": 8.18, "buy_change": -20000},
            {"date": "2026-07-17", "buy_balance": 165000, "sell_balance": 25000, "ratio": 6.6, "buy_change": -15000},
            {"date": "2026-07-24", "buy_balance": 150000, "sell_balance": 28000, "ratio": 5.36, "buy_change": -15000},
            {"date": "2026-07-31", "buy_balance": 135000, "sell_balance": 30000, "ratio": 4.5, "buy_change": -15000},
        ]
        result = score_history(history)
        self.assertIsNotNone(result)
        assert result is not None
        self.assertGreaterEqual(result["score"], 65)
        self.assertGreater(result["buy_reduction_pct"], 30)
        self.assertGreater(result["ratio_reduction_pct"], 50)
        self.assertEqual(result["buy_down_steps"], 4)

    def test_skipped_iso_week_breaks_window_even_at_ten_days(self):
        rows = [{"date": d} for d in ("2026-12-04", "2026-12-14")]
        self.assertEqual(recent_weeks(rows), rows[-1:])

    def test_daily_rows_do_not_count_as_four_weeks(self):
        rows=[{"date":f"2026-12-{d:02d}","buy_balance":100000-d*3000,"sell_balance":1000,"ratio":20,"frequency":"daily"} for d in (7,8,9,10,11)]
        self.assertIsNone(score_history(rows))

    def test_old_and_new_weeks_do_not_bridge_gap(self):
        rows=[{"date":d,"buy_balance":100000-i*15000,"sell_balance":1000,"ratio":100-i*15} for i,d in enumerate(("2026-07-17","2026-07-24","2026-07-31","2026-12-11"))]
        self.assertIsNone(score_history(rows))

    def test_requires_at_least_four_weeks(self) -> None:
        history = [
            {"date": "2026-07-10", "buy_balance": 100000, "sell_balance": 10000, "ratio": 10.0},
            {"date": "2026-07-17", "buy_balance": 90000, "sell_balance": 12000, "ratio": 7.5},
            {"date": "2026-07-24", "buy_balance": 80000, "sell_balance": 14000, "ratio": 5.71},
        ]
        self.assertIsNone(score_history(history))

    def test_does_not_promote_worsening_buy_balance(self) -> None:
        history = [
            {"date": "2026-07-03", "buy_balance": 100000, "sell_balance": 20000, "ratio": 5.0},
            {"date": "2026-07-10", "buy_balance": 110000, "sell_balance": 19000, "ratio": 5.79},
            {"date": "2026-07-17", "buy_balance": 120000, "sell_balance": 18000, "ratio": 6.67},
            {"date": "2026-07-24", "buy_balance": 130000, "sell_balance": 17000, "ratio": 7.65},
        ]
        self.assertIsNone(score_history(history))

    def test_free_observation_page_is_noindex_and_in_navigation(self) -> None:
        premium = (ROOT / "premium-supply-beta.html").read_text(encoding="utf-8")
        script = (ROOT / "assets" / "premium-supply-beta.js").read_text(encoding="utf-8")
        self.assertIn('name="robots" content="noindex,nofollow,noarchive"', premium)
        self.assertNotIn('id="roomGate"', premium)
        self.assertIn("data/premium/opportunity-radar.json", script)
        self.assertIn("暫定GC", premium)
        for public_page in ("index.html", "research.html", "sitemap.html"):
            text = (ROOT / public_page).read_text(encoding="utf-8")
            self.assertIn("premium-supply-beta.html", text, public_page)


if __name__ == "__main__":
    unittest.main()
