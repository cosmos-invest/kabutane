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

    def test_retry_only_missing_and_keep_company_days(self):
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
        result = calculate(MANIFEST, NOW, {}, fetch, lambda *_: {})
        self.assertEqual(len(result["records"]), 29)
        self.assertEqual([row["date"] for row in result["basket"]], [START, MID, END])
        self.assertIsNone(result["basket"][1]["benchmark_pct"])
        self.assertEqual(result["basket"][-1]["return_pct"], 10)
        self.assertEqual(result["basket"][-1]["benchmark_pct"], 1)
        self.assertEqual(result["records"]["7000"]["max_drawdown_pct"], -10)

    def test_no_loss_of_previous_day_or_stale_close(self):
        for bad in ("7001.T", "7010.T"):
            for day in (START, MID, END):
                def fetch(symbols, start, end, attempt):
                    for s in symbols:
                        yield s, {d: 100 for d in (START, MID, END) if s != bad or d != day}
                with self.assertRaises(RuntimeError):
                    calculate(MANIFEST, NOW, {"basket": [{"date": MID}]}, fetch)

    def test_missing_benchmark_never_zero_filled(self):
        def fetch(symbols, start, end, attempt):
            for s in symbols:
                yield s, {START: 100, MID: 99} if s=="1306.T" else {START: 100, END: 110}
        data = calculate(MANIFEST, NOW, {}, fetch, lambda *_: {})
        self.assertEqual(data["basket"][-1], {"date": END, "return_pct": 10, "benchmark_pct": None})
        recovered = calculate(MANIFEST, NOW, data, fetch, lambda *_: {END: 103})
        self.assertEqual(recovered["basket"][-1]["benchmark_pct"], 3)

    def test_secondary_history_rejects_bad_bars(self):
        from build_shikiho_spring_2027 import japan_closes
        head = "".join(f"<th>{s}</th>" for s in "日付 始値 高値 安値 終値 出来高 調整後終値".split())
        def parse(close):
            cols = "".join(f"<td>{s}</td>" for s in ["2026/12/21",408.7,411.7,408,close,101,close])
            return japan_closes(f"<title>1306</title><table><tr>{head}</tr><tr>{cols}</tr></table>")
        self.assertEqual(parse(411.1), {"2026-12-21": 411.1})
        self.assertEqual(parse(420), {})
