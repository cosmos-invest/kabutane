"""Build a split-adjusted, fixed-cohort price study for 2027 Shikiho.
No paid API. Only completed sessions. No partial-cohort average.
"""
import json
import sys
from quote_quality import valid_bar
from pathlib import Path
from datetime import datetime, timedelta
from market_window import completed_session
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "data/curated/shikiho-2027-spring.json"
OUT = ROOT / "data/curated/shikiho-2027-spring-performance.json"
JST = ZoneInfo("Asia/Tokyo")

def series_metrics(prices, start):
    if start not in prices or prices[start] <= 0:
        return None
    base = prices[start]
    path = {d: round((p/base-1)*100, 4) for d,p in sorted(prices.items()) if d >= start}
    peak = base
    dd = 0.0
    for d in path:
        p = prices[d]
        peak = max(peak,p)
        dd = min(dd,(p/peak-1)*100)
    end = max(path)
    return {"baseline_price":base,"latest_price":prices[end],"latest_date":end,
            "return_pct":path[end],"max_drawdown_pct":round(dd,4),"path":path}


def session(now):
    return completed_session(now).isoformat()


BENCHMARK_URL = "https://finance.yahoo.co.jp/quote/1306.T/history"


def japan_closes(html):
    from bs4 import BeautifulSoup
    page = BeautifulSoup(html, "html.parser")
    result = {}
    if not page.title or "1306" not in page.title.get_text():
        return result
    for table in page.select("table"):
        rows = table.select("tr")
        if not rows or [c.get_text(strip=True) for c in rows[0].select("th")] != [
                "日付", "始値", "高値", "安値", "終値", "出来高", "調整後終値"]:
            continue
        for row in rows[1:]:
            cells = [c.get_text(strip=True).replace(",", "") for c in row.select("td,th")]
            if len(cells) != 7:
                continue
            try:
                day = datetime.strptime(cells[0], "%Y/%m/%d").date().isoformat()
                bar = dict(zip(["Open", "High", "Low", "Close"], map(float, cells[1:5])))
                if valid_bar(bar) and float(cells[5]) > 0 and float(cells[6]) == bar["Close"]:
                    result[day] = bar["Close"]
            except ValueError:
                continue
    return result


def benchmark_supplement(prices, start, end):
    import requests
    response = requests.get(BENCHMARK_URL, timeout=15)
    response.raise_for_status()
    verified = japan_closes(response.content)
    # Never splice series across different split bases.
    overlaps = prices.keys() & verified.keys()
    if not overlaps or any(abs(prices[d] - verified[d]) > 0.01 for d in overlaps):
        return {}
    return {d: p for d, p in verified.items() if start <= d <= end and d not in prices}


def fetch(tickers, start, end, attempt):
    import yfinance as yf
    first = datetime.fromisoformat(start).date() - timedelta(days=7 * attempt)
    until = datetime.fromisoformat(end).date() + timedelta(days=1)
    frame = yf.download(tickers, start=first.isoformat(), end=until.isoformat(),
                        group_by="ticker", auto_adjust=False, progress=False,
                        threads=4 if attempt == 0 else False, timeout=20,
                        multi_level_index=True)
    for symbol in tickers:
        if symbol not in frame.columns.get_level_values(0):
            continue
        prices = {}
        for stamp, row in frame[symbol].iterrows():
            day = stamp.date().isoformat()
            if start <= day <= end and valid_bar(row):
                prices[day] = float(row["Close"])
        yield symbol, prices


def calculate(manifest, now, previous, load=fetch, supplement=benchmark_supplement):
    start = manifest["baseline_date"]
    end = session(now)
    codes = [r["code"] for r in manifest["stocks"]]
    if len(codes) != 29 or len(set(codes)) != 29 or "1306" in codes:
        raise ValueError("Expected 29 distinct companies and one separate benchmark")
    tickers = [c + ".T" for c in codes] + ["1306.T"]
    required = {start, end, *(row["date"] for row in previous.get("basket", []))}
    series = {}
    etf = {}
    for attempt in range(3):
        pending = [s for s in tickers if s not in series]
        if not pending:
            break
        try:
            for ticker, prices in load(pending, start, end, attempt):
                if ticker == "1306.T":
                    if len(prices) > len(etf):
                        etf = prices
                    if start in prices and end in prices:
                        series[ticker] = series_metrics(prices, start)
                    continue
                if required.issubset(prices):
                    series[ticker] = series_metrics(prices, start)
        except Exception as exc:
            print(f"Attempt {attempt + 1} failed: {type(exc).__name__}", file=sys.stderr)
    missing = sorted(set(tickers[:-1]) - series.keys())
    if missing:
        raise RuntimeError(f"Missing required closes through {end}: {missing}. Keeping previous results.")
    supplemented = {}
    if not required.issubset(etf):
        try:
            supplemented = supplement(etf, start, end)
            etf.update(supplemented)
        except Exception as exc:
            print("Benchmark unavailable:", type(exc).__name__)
    benchmark = series_metrics(etf, start)
    old = previous.get("benchmark") or {}
    if old and (not benchmark or not old["path"].keys() <= benchmark["path"].keys()):
        benchmark = old
        supplemented = {}
    benchmark_path = (benchmark or {}).get("path", {})
    records = {c: series[c + ".T"] for c in codes}
    common = set(records[codes[0]]["path"])
    for row in records.values():
        common.intersection_update(row["path"])
    basket = [{"date": day,
               "return_pct": round(sum(row["path"][day] for row in records.values()) / len(codes), 4),
               "benchmark_pct": benchmark_path.get(day)} for day in sorted(common)]
    return {"baseline_date": start, "generated_at": now.isoformat(), "records": records,
            "benchmark": benchmark, "basket": basket, "status": "ok",
            "benchmark_supplement": {"url": BENCHMARK_URL, "dates": sorted(supplemented)}
            if supplemented else previous.get("benchmark_supplement") if benchmark is old else None,
            "source": "Yahoo Finance / yfinance; split-adjusted Close, no dividends"}


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    previous = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    result = calculate(manifest, datetime.now(JST), previous)
    print("Shikiho: 29/29 + 1306", result["basket"][-1])
    if dict(previous, generated_at=result["generated_at"]) == result:
        return
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(OUT)


if __name__ == "__main__":
    main()
