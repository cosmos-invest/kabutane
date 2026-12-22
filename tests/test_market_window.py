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
