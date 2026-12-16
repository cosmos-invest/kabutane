from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest

from scripts.update_margin_balance import (
    JPX_PAGE,
    archive_reports,
    discover_recent_pdfs,
    merge_history,
    normalize_code,
    parse_report_text,
    recent_friday_pdf_candidates,
    write_shards,
)

ROOT = Path(__file__).resolve().parents[1]


class MarginBalanceTests(unittest.TestCase):
    def test_discovers_and_sorts_weekly_pdf_links(self):
        html = '''
        <a href="/common/pdf/syumatsu2026072400.pdf">7/24</a>
        <a href="/common/pdf/not-margin.pdf">other</a>
        <a href="/common/pdf/syumatsu2026073100.pdf">7/31</a>
        '''
        result = discover_recent_pdfs(html, "https://www.jpx.co.jp/markets/statistics-equities/margin/05.html")
        self.assertEqual([item[0] for item in result], ["2026-07-24", "2026-07-31"])
        self.assertTrue(result[-1][1].endswith("syumatsu2026073100.pdf"))

    def test_builds_direct_recent_friday_candidates_when_listing_lags(self):
        listed = [
            (
                "2026-07-31",
                "https://www.jpx.co.jp/markets/statistics-equities/margin/tvdivq0000001rnl-att/syumatsu2026073100.pdf",
            )
        ]
        candidates = recent_friday_pdf_candidates(listed, today=dt.date(2026, 8, 19))
        self.assertEqual([item[0] for item in candidates], ["2026-08-07", "2026-08-14"])
        self.assertTrue(candidates[0][1].endswith("syumatsu2026080700.pdf"))
        self.assertTrue(candidates[1][1].endswith("syumatsu2026081400.pdf"))

    def test_direct_candidate_waits_until_normal_publication_window(self):
        listed = [
            (
                "2026-08-07",
                "https://www.jpx.co.jp/sample/syumatsu2026080700.pdf",
            )
        ]
        monday = recent_friday_pdf_candidates(listed, today=dt.date(2026, 8, 17))
        tuesday = recent_friday_pdf_candidates(listed, today=dt.date(2026, 8, 18))
        self.assertEqual(monday, [])
        self.assertEqual([item[0] for item in tuesday], ["2026-08-14"])

    def test_parses_total_sell_buy_and_negative_weekly_changes(self):
        text = (
            "日本フイルコン 59420 JP3756200005 0 0 198,500 ▲ 16,300 0 0 0 0 0 0 198,500 ▲ 16,300\n"
            "テスト銘柄 12340 JP0000000001 300 ▲ 100 87,400 6,500 0 0 300 ▲ 100 0 0 87,400 6,500\n"
        )
        records = parse_report_text(text, "2026-07-17")
        self.assertEqual(records["5942"]["sell_balance"], 0)
        self.assertEqual(records["5942"]["buy_balance"], 198500)
        self.assertEqual(records["5942"]["buy_change"], -16300)
        self.assertIsNone(records["5942"]["ratio"])
        self.assertEqual(records["1234"]["sell_change"], -100)
        self.assertEqual(records["1234"]["ratio"], 291.33)

    def test_daily_source_and_wrapped_name(self):
        self.assertTrue(JPX_PAGE.endswith("/margin/01.html"))
        text = ("JP3152640003 株数 Shs. 0 0 0.0% 465,400 ▲ 100 9.7%\n"
                "42650 JP3152640003 金額 Val. 0 0 - 150,234,100 ▲ 234,200 -")
        self.assertEqual(parse_report_text(text, "2026-12-14")["4265"]["buy_balance"], 465400)

    def test_daily_share_rows_skip_ratios_and_yen_rows(self):
        html = '<a href="/sample/20261214_mtall.pdf">12/14</a>'
        self.assertEqual(discover_recent_pdfs(html)[0][0], "2026-12-14")
        txt = ("極洋 プライム 貸 13010 JP3257200000 株数 Shs. 1,600 300 0.0% 105,100 1,200 0.9% 0 0 1,600 300\n"
               "KYOKUYO Prime Loan 13010 JP3257200000 金額 Val. 7,206,000 1,394,000 - 477,186,500 5,578,000 -\n"
               "ETF 13060 JP3027630007 株数 Shs. 3,609,180 45,170 * 14,199,480 ▲ 353,530 * 35,900 ▲ 2,100")
        rows = parse_report_text(txt, "2026-12-14")
        self.assertEqual(rows["1301"]["buy_balance"], 105100)
        self.assertEqual(rows["1301"]["sell_change"], 300)
        self.assertEqual(rows["1306"]["buy_change"], -353530)
        self.assertEqual(len(rows), 2)

    def test_normalizes_five_character_legacy_code(self):
        self.assertEqual(normalize_code("59420"), "5942")
        self.assertEqual(normalize_code("130A"), "130A")

    def test_merge_history_deduplicates_and_limits(self):
        existing = [{"date": "2026-07-03", "buy_balance": 1}, {"date": "2026-07-10", "buy_balance": 2}]
        incoming = [{"date": "2026-07-10", "buy_balance": 3}, {"date": "2026-07-17", "buy_balance": 4}]
        merged = merge_history(existing, incoming)
        self.assertEqual([item["date"] for item in merged], ["2026-07-03", "2026-07-10", "2026-07-17"])
        self.assertEqual(merged[1]["buy_balance"], 3)

    def test_archive_retains_revisions_and_rejects_rollback(self):
        def sample(day, balance):
            return [(day, "source", {"7203": {"date": day, "buy_balance": balance}})]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            first = sample("2026-12-14", 100)
            second = sample("2026-12-15", 120)
            for batch in (first, second, second, sample("2026-12-15", 125)):
                archive_reports(batch, root)
                index = write_shards(batch, root)
            self.assertEqual(len(list(root.rglob("*.json.gz"))), 3)
            self.assertEqual(len(index["reports"]), 2)
            with self.assertRaises(ValueError):
                write_shards(first, root)
            self.assertEqual(json.loads((root / "latest.json").read_text())["latest_date"], "2026-12-15")

    def test_writes_prefix_shards_and_latest_index(self):
        snapshots = [
            (
                "2026-07-31",
                "https://www.jpx.co.jp/sample/syumatsu2026073100.pdf",
                {
                    "5942": {"date": "2026-07-31", "sell_balance": 0, "sell_change": 0, "buy_balance": 200000, "buy_change": 1500, "ratio": None},
                    "5243": {"date": "2026-07-31", "sell_balance": 10000, "sell_change": 500, "buy_balance": 50000, "buy_change": -1000, "ratio": 5.0},
                },
            )
        ]
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            index = write_shards(snapshots, output)
            self.assertEqual(index["latest_date"], "2026-07-31")
            self.assertTrue((output / "59.json").exists())
            shard = json.loads((output / "59.json").read_text(encoding="utf-8"))
            self.assertEqual(shard["records"]["5942"][0]["buy_balance"], 200000)
            self.assertIsNone(shard["records"]["5942"][0]["ratio"])

    def test_detail_page_exposes_margin_supply_demand_panel(self):
        html = (ROOT / "detail.html").read_text(encoding="utf-8")
        for marker in (
            'id="marginBalancePanel"',
            'id="marginBalanceStats"',
            'id="marginBalanceChart"',
            'id="marginBalanceSummary"',
            'id="marginBalanceStatus"',
            "信用買い残",
            "信用売り残",
            "信用倍率",
            "日足チャートの表示期間と同期します",
            "learn.html#margin-balance",
            "assets/detail-margin-balance.css?v=2",
            "assets/detail-margin-balance.js?v=2",
            "assets/detail-chart-viewport.js?v=14",
        ):
            self.assertIn(marker, html)

    def test_margin_ui_handles_zero_sell_balance_without_infinity(self):
        script = (ROOT / "assets/detail-margin-balance.js").read_text(encoding="utf-8")
        for marker in (
            'return "—（売り残0）"',
            "data/margin/",
            "buy_balance",
            "sell_balance",
            "buy_change",
            "sell_change",
            "yRatio",
        ):
            self.assertIn(marker, script)
        self.assertNotIn("Infinity", script)

    def test_margin_chart_uses_same_daily_range_without_fabricating_daily_balances(self):
        margin = (ROOT / "assets/detail-margin-balance.js").read_text(encoding="utf-8")
        viewport = (ROOT / "assets/detail-chart-viewport.js").read_text(encoding="utf-8")
        for marker in (
            'Chart?.getChart?.("priceChart")',
            "alignRecordsToLabels",
            "nearestPriorLabelIndex",
            'new Array(labels.length).fill(null)',
            "spanGaps: true",
            'window.addEventListener("kabutane:detail-range-change"',
            "表示中${aligned.count}件・日足同期",
        ):
            self.assertIn(marker, margin)
        for marker in (
            'new CustomEvent("kabutane:detail-range-change"',
            'bindCanvas(document.getElementById("marginBalanceChart"))',
            "getVisibleDates",
        ):
            self.assertIn(marker, viewport)

    def test_learning_page_stays_in_sync_with_margin_source_and_interpretation(self):
        learn = (ROOT / "learn.html").read_text(encoding="utf-8")
        self.assertIn('id="margin-balance"', learn)
        self.assertIn("JPX", learn)
        self.assertIn("売り残0", learn)
        self.assertIn("基準日", learn)
        self.assertIn("倍率だけで良し悪しは決めません", learn)
        self.assertIn("日足チャートと表示期間を同期します", learn)
        self.assertIn("欠損日を補間しません", learn)


if __name__ == "__main__":
    unittest.main()
