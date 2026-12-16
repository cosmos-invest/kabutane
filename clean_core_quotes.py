"""Isolate impossible quote bars and retain the original evidence.
Never replace the quote with a guessed price or modify fixed research histories.
"""
from pathlib import Path
import json
from quote_quality import valid_price
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parent
def load(p): return json.loads(p.read_text(encoding="utf-8"))
def save(p,j):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(j,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n",encoding="utf-8")
def repair_chart_bars(core):
    """Keep original evidence and replace only from a matching daily observation."""
    from quote_quality import valid_bar
    def valid(row):
        return len(row) >= 5 and valid_bar(dict(zip(("Open","High","Low","Close"),row[1:5])))
    path = core/"quality"/"chart-bar-quarantine.json"
    audit = load(path) if path.exists() else {"records": {}}
    count = 0
    for shard in sorted((core/"charts").glob("*.json")):
        base = load(shard)
        overlay = None
        changed = False
        for code, record in base["records"].items():
            for i, row in enumerate(record.get("daily", [])):
                if valid(row):
                    continue
                if overlay is None:
                    overlay = load(core/"daily"/shard.name)["records"]
                matches = [x for x in overlay.get(code, {}).get("daily", [])
                           if x[0] == row[0] and valid(x)]
                if len(matches) != 1:
                    raise ValueError(f"Review required for {code} {row[0]}: no unique valid daily bar")
                audit["records"].setdefault(f"{code}:{row[0]}", {"original": row, "replacement": matches[0]})
                record["daily"][i] = matches[0]
                changed = True
                count += 1
        if changed:
            save(path, audit)
            save(shard, base)
    if count:
        manifest = core/"manifest.json"
        data = load(manifest)
        data["bytes"]["chart_base"] = sum(f.stat().st_size for f in (core/"charts").glob("*.json"))
        save(manifest, data)
    print("Reconciled historical OHLC bars:",count)


def main():
    d=ROOT/"data"/"core"
    repair_chart_bars(d)
    path=d/"radar.json"
    radar=load(path)
    bad=[r for r in radar["records"] if r.get("current_price") is not None and not valid_price(r.get("current_price"))]
    if not bad:
        print("Core price audit: no invalid current quotes")
        return
    audit=d/"quality"/"quote-quarantine.json"
    history=load(audit) if audit.exists() else {"records":{}}
    fields=("current_price","price_date","sma25","sma75","sma200","volume_ratio_5_30","high52_price","high52_distance_pct","monthly_rsi14","monthly_rsi_ma5","monthly_rsi_spread")
    for row in bad:
        code=str(row["code"])
        shard=d/"daily"/(code[:2]+".json")
        overlay=load(shard)
        old=overlay["records"].get(code,{})
        history["records"].setdefault(code,{"radar":row.copy(),"overlay":old,"detected_at":datetime.now(timezone.utc).isoformat()})
        for field in fields: row[field]=None
        row.update(quote_quality="review_required",provisional_status="UNKNOWN",above_sma25=False,above_sma75=False,above_sma200=False,perfect_order=False)
        if old:
            overlay["records"][code]={"code":code,"ticker":old.get("ticker"),"price_date":None,"daily":[r for r in old.get("daily",[]) if len(r)>=5 and all(valid_price(x) for x in r[1:5])],"technical":{"current_price":None,"price_date":None,"quote_quality":"review_required"},"provisional_signal":{"status":"UNKNOWN","is_provisional":True},"corporate_events":[r for r in old.get("corporate_events",[]) if r.get("type")!="SPLIT" or (r.get("ratio") or 0)>0]}
            save(shard,overlay)
    radar["daily_coverage"]=sum(valid_price(r.get("current_price")) for r in radar["records"])
    radar["status_counts"]={s:sum(r.get("provisional_status")==s for r in radar["records"]) for s in radar["status_counts"]}
    save(path,radar)
    save(audit,history)
    manifest=d/"manifest.json"
    m=load(manifest);m["daily_coverage"]=radar["daily_coverage"];save(manifest,m)
    p=ROOT/"data"/"premium"/"opportunity-radar.json"
    premium=load(p);codes={str(r["code"]) for r in bad}
    premium["records"]=[r for r in premium["records"] if str(r.get("code")) not in codes]
    for i,r in enumerate(premium["records"],1):r["priority_rank"]=i
    premium["daily_coverage"]=radar["daily_coverage"]
    premium["status_counts"]={s:sum(r.get("provisional_status")==s for r in premium["records"]) for s in premium["status_counts"]}
    premium["supply_candidate_count"]=sum(r.get("supply_score") is not None for r in premium["records"])
    premium["early_supply_combo_count"]=sum(r.get("supply_score") is not None and r.get("provisional_status") in {"GC","NEAR_GC"} for r in premium["records"])
    premium["large_holding_count"]=sum(r.get("large_holding") is not None for r in premium["records"])
    save(p,premium)
    print("Core quote quarantine:",sorted(codes))
if __name__=="__main__": main()
