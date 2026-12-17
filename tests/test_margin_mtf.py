import unittest
from datetime import date, timedelta
from scripts.margin_mtf import observe, VERSION
from scripts.premium_research import compact_snapshot, observation_rows, paired_mtf


class MarginMTFTests(unittest.TestCase):
    def setUp(self):
        self.days = [(date(2026,9,28)+timedelta(days=i)).isoformat() for i in range(91) if i%7<5]
        self.hist = [dict(date=d, frequency="daily", buy_balance=100-i, sell_balance=0, ratio=None)
                     for i,d in enumerate(self.days)]
        self.bars = {d:[d,0,0,0,100+i,200] for i,d in enumerate(self.days)}

    def test_three_horizons(self):
        r = observe(self.hist, self.bars, self.days)
        self.assertEqual(r["buy_5d"],-12.2)
        self.assertEqual(r["buy_4w"],-29.41)
        self.assertEqual(r["buy_13w"],-62.5)
        self.assertIsNone(r["sell_5d"])
        self.assertEqual(sum(r["points"].values()),26)

    def test_wait_and_split(self):
        r = observe(self.hist, self.bars, self.days[-6:])
        self.assertEqual(r["available"],18)
        self.assertNotIn("weekly",r["points"])
        self.assertIsNone(observe(self.hist[:-1], self.bars, self.days))
        for row in (observe(self.hist[:-2]+self.hist[-1:], self.bars, self.days),
                    observe(self.hist, self.bars, self.days, [self.days[-3]])):
            self.assertNotIn("buy_5d",row)
        self.hist[-6]["buy_balance"] = 0
        self.assertIsNone(observe(self.hist,self.bars,self.days)["buy_5d"])

    def test_matched_top20_and_legacy(self):
        payload = dict(price_date=self.days[-1],margin_mtf_version=VERSION,
                       records=[dict(code=str(i), current_price=1, priority_score=30-i,
                                     score_components={"signal":30-i},
                                     margin_mtf=observe(self.hist,self.bars,self.days[-6:])) for i in range(21)])
        rows = observation_rows(compact_snapshot(payload))
        values = {r["code"]:1 for r in rows}
        self.assertEqual(paired_mtf(rows,values,False),(1,1))
        self.assertIsNone(paired_mtf(rows,values,True))
        del values["0"]
        self.assertIsNone(paired_mtf(rows,values,False))
        del payload["margin_mtf_version"]
        self.assertTrue(all(not r["mtf"] for r in observation_rows(compact_snapshot(payload))))

    def test_replaces_weekly_bonus_and_retains_comparator(self):
        from scripts.build_premium_lab import combine_priority
        item = dict(priority_score=83, score_components=dict(signal=41,trend_volume=12,finance=4,supply=26),
                    margin_mtf=dict(points=dict(daily=8,price=6,volume=4)))
        combine_priority(item)
        self.assertEqual(item["priority_score"],75)
        self.assertEqual(item["legacy_priority_score"],83)
        self.assertEqual(item["score_components"]["supply"],18)
