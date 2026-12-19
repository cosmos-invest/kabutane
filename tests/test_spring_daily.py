import unittest
from datetime import datetime
from build_shikiho_spring_2027 import calculate, session, JST

START, MID, END = ("2026-12-16", "2026-12-17", "2026-12-18")
NOW = datetime(2026, 12, 19, 11, tzinfo=JST)
MANIFEST = {"baseline_date": START, "stocks": [{"code": str(i)} for i in range(7000, 7029)]}


class SpringDailyTest(unittest.TestCase):
    def test_completed_session(self):
        self.assertEqual(session(NOW), END)
        self.assertEqual(session(datetime(2026, 12, 18, 15, 59, tzinfo=JST)), MID)
        self.assertEqual(session(datetime(2027, 1, 4, 8, tzinfo=JST)), "2026-12-30")
        self.assertEqual(session(datetime(2027, 1, 11, 17, tzinfo=JST)), "2027-01-08")

    def test_retry_only_missing_and_use_common_days(self):
        def fetch(symbols, start, end, attempt):
            if attempt:
                self.assertEqual(symbols, ["7000.T"])
            for s in symbols:
                if s == "7000.T" and not attempt:
                    yield s, {END: 110}
                elif s == "1306.T":
                    yield s, {START: 100, END: 101}
                else:
                    yield s, {START: 100, MID: 90, END: 110}
        result = calculate(MANIFEST, NOW, {}, fetch)
        self.assertEqual(len(result["records"]), 29)
        self.assertEqual([row["date"] for row in result["basket"]], [START, END])
        self.assertEqual(result["basket"][-1]["return_pct"], 10)
        self.assertEqual(result["basket"][-1]["benchmark_pct"], 1)
        self.assertEqual(result["records"]["7000"]["max_drawdown_pct"], -10)

    def test_no_loss_of_previous_day_or_stale_close(self):
        for bad in ("1306.T", "7010.T"):
            for day in (START, MID, END):
                def fetch(symbols, start, end, attempt):
                    for s in symbols:
                        yield s, {d: 100 for d in (START, MID, END) if s != bad or d != day}
                with self.assertRaises(RuntimeError):
                    calculate(MANIFEST, NOW, {"basket": [{"date": MID}]}, fetch)
