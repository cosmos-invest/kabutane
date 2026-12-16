"""Build a split-adjusted, fixed-cohort price study for 2027 Shikiho.
No paid API. Only completed sessions. No partial-cohort average.
"""
import json
import math
from pathlib import Path
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "data/curated/shikiho-2027-spring.json"
OUT = ROOT / "_site/data/curated/shikiho-2027-spring-performance.json"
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

def main():
    m=json.loads(MANIFEST.read_text(encoding="utf-8"))
    codes=[r["code"] for r in m["stocks"]]
    assert len(codes)==len(set(codes))==29
    start=m["baseline_date"]
    now=datetime.now(JST)
    cutoff=(now.date() if now.time()>=time(16,0) else now.date()-timedelta(days=1)).isoformat()
    result={"baseline_date":start,"generated_at":now.isoformat(),"records":{},
            "benchmark":None,"basket":[],"status":"waiting","source":"Yahoo Finance / yfinance; split-adjusted Close, no dividends"}
    if cutoff >= start:
        try:
            import yfinance as yf
            import pandas as pd
            tickers=[c+".T" for c in codes]+["1306.T"]
            data=yf.download(tickers,start=start,end=(datetime.fromisoformat(cutoff).date()+timedelta(days=1)).isoformat(),
                             auto_adjust=False,progress=False,threads=4,timeout=20)
            closes=data["Close"]
            for ticker in tickers:
                if ticker not in closes: continue
                prices={d.date().isoformat():float(p) for d,p in closes[ticker].items()
                        if pd.notna(p) and math.isfinite(float(p)) and float(p)>0 and d.date().isoformat()<=cutoff}
                r=series_metrics(prices,start)
                if ticker=="1306.T": result["benchmark"]=r
                elif r: result["records"][ticker[:-2]]=r
            bench=result["benchmark"]
            if len(result["records"])==29 and bench:
                common=set(bench["path"])
                for r in result["records"].values(): common.intersection_update(r["path"])
                for d in sorted(common):
                    avg=sum(r["path"][d] for r in result["records"].values())/29
                    result["basket"].append({"date":d,"return_pct":round(avg,4),"benchmark_pct":bench["path"][d]})
            result["status"]="ok" if len(result["records"])==29 and bench else "partial"
        except Exception as exc:
            result["status"]="error"
            print("Shikiho performance unavailable:",type(exc).__name__,str(exc)[:300])
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding="utf-8")

if __name__=="__main__":
    main()
