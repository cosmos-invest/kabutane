import unittest
from datetime import datetime
from market_window import daily_end


class MarketWindowTest(unittest.TestCase):
    def test_tokyo_exclusive_end(self):
        for t in ["2026-12-18T07:00:00+00:00","2026-12-18T17:00:00+00:00"]:
            for period in ("1mo","1y"):
                self.assertEqual(daily_end(period,"1d",datetime.fromisoformat(t)), "2026-12-19")
        self.assertEqual(daily_end("1y","1d",datetime.fromisoformat("2026-12-18T06:20:00+00:00")), "2026-12-18")
        self.assertIsNone(daily_end("max","1mo"))

    def test_missing_session_and_partial_download_are_blocked(self):
        from market_window import require_closes
        import pandas as pd
        day = datetime(2026, 12, 21).date()
        df = pd.DataFrame({"Close": [11]}, index=pd.to_datetime(["2026-12-21"]))
        require_closes({"x":df}, 1, day)
        with self.assertRaises(RuntimeError):
            require_closes({"x":df}, 10, day)
        with self.assertRaises(RuntimeError):
            require_closes({"x":df}, 1, datetime(2026,12,22).date())

    def test_only_missing_outputs_need_retry(self):
        from scripts.refresh_due import due
        target = "2026-12-21"
        etf = dict(active_target_count=41, available_count=41, latest_fund_date=target)
        daily = {"price_date":target}
        summer = {"latest_price_date":target}
        self.assertFalse(any(due(target, daily, daily, etf, summer).values()))
        self.assertEqual(due(target, daily, {}, dict(etf,error_count=31), summer),
                         {"core":True, "daily":False, "etf":True})

    def test_ice_pair_and_minimum(self):
        from scripts.update_etf_pcf import archive_pair
        a, b = {"fund_date":"2026-12-18"}, {"fund_date":"2026-12-21"}
        self.assertEqual(archive_pair([b,a], b["fund_date"]), (b,a))
        self.assertEqual(archive_pair([a], b["fund_date"]), (None,None))

    def test_public_copy(self):
        from build_site_health import public_radar
        row = {"tags":["大口保有増加","暫定GC"], "large_holding":{"event_kind":"x"},
               "reasons":["Xの保有割合報告","出来高"], "priority_score":73}
        self.assertEqual(public_radar({"records":[row]})["records"][0],
                         {"tags":["暫定GC"],"reasons":["出来高"],"priority_score":73})

    def test_delistings_only_apply_after_effective_date(self):
        from scripts.session_status import recent_delistings
        html = "<table>" + "".join(
            f"<tr><td>{d}</td><td>株式会社</td><td>{code}</td><td>プライム</td></tr>"
            for d, code in [("2026/12/21","7743"),("2026/12/23","4722"),("2025/12/01","1234")]
        ) + "</table>"
        self.assertEqual(recent_delistings(html, datetime(2026,12,21).date()), {"7743":"2026-12-21"})
