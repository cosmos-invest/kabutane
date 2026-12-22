"""Verified OHLC fallback when a ticker or close is missing from yfinance."""
from datetime import datetime
import math
import re
import requests
from bs4 import BeautifulSoup
from quote_quality import valid_bar

URL = "https://finance.yahoo.co.jp/quote/{}.T/history"


def parse_bars(html, code):
    page = BeautifulSoup(html, "html.parser")
    if not page.title or code not in page.title.get_text():
        return {}
    result = {}
    for table in page.select("table"):
        rows = table.select("tr")
        if not rows or [c.get_text(strip=True) for c in rows[0].select("th")][:7] != [
                "日付", "始値", "高値", "安値", "終値", "出来高", "調整後終値"]:
            continue
        for row in rows[1:]:
            cells = [c.get_text(strip=True).replace(",", "") for c in row.select("td,th")]
            if len(cells) < 7:
                continue
            try:
                day = datetime.strptime(cells[0], "%Y/%m/%d").date().isoformat()
                bar = dict(zip(["Open", "High", "Low", "Close", "Volume"], map(float, cells[1:6])))
                if not (valid_bar(bar) and math.isfinite(bar["Volume"]) and bar["Volume"] > 0):
                    continue
                if float(cells[6]) != bar["Close"]:
                    break  # don't splice two price bases across a split
                result[day] = bar
            except ValueError:
                continue
    return result


def history(code):
    if not re.fullmatch(r"[0-9]{3}[0-9A-Z]", code):
        raise ValueError("Invalid JPX code")
    response = requests.get(URL.format(code), timeout=15)
    response.raise_for_status()
    return parse_bars(response.content, code)
