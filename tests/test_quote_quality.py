import unittest
from quote_quality import valid_price, valid_return, valid_bar, valid_rank_row

class QuoteQualityTest(unittest.TestCase):
    def test_invalid_quotes(self):
        for n in (861195520, 16280000512, 1688400000, 1886167168, 1164312064, 0, -1, None, float("nan")):
            self.assertFalse(valid_price(n))
        self.assertTrue(valid_price(3555))
        self.assertFalse(valid_return(562872788.89))
        self.assertTrue(valid_return(1100))
    def test_bar(self):
        self.assertTrue(valid_bar(dict(Open=100,High=105,Low=95,Close=102)))
        self.assertFalse(valid_bar(dict(Open=100,High=99,Low=95,Close=102)))
    def test_rank(self):
        self.assertFalse(valid_rank_row(dict(current_price=861195520,return_since_gc_pct=562872788.89)))
        self.assertTrue(valid_rank_row(dict(current_price=2000,return_since_gc_pct=30)))
