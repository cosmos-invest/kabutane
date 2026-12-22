"""Create a small, non-sensitive status payload for mobile pages.
Run after the spring performance build on the deployed copy.
"""
import json
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
from quote_quality import valid_price
ROOT=Path(__file__).resolve().parent
D=ROOT/"_site"/"data"
def read(path):
    try:return json.loads((D/path).read_text(encoding="utf-8"))
    except (OSError,ValueError):return {}
def public_radar(payload):
    """Drop retired metadata only in the published copy. Keep scores intact."""
    for key in ("large_holding_count", "large_holdings_generated_at"):
        payload.pop(key, None)
    payload["notice"] = payload.get("notice", "").split("EDINET大口保有")[0]
    for row in payload.get("records", []):
        row.pop("large_holding", None)
        row["tags"] = [t for t in row.get("tags", []) if not t.startswith(("大口", "重要提案"))]
        row["reasons"] = [r for r in row.get("reasons", []) if "保有割合報告" not in r]
    return payload


def main():
    core=read("core/manifest.json"); public=read("core/public-radar.json"); radar=read("premium/opportunity-radar.json")
    dates = read("daily-update-status.json")
    expired = dates.get("delisted", {})
    # Do not hide a relisted security or a security with a newer verified trade.
    excluded = {r["code"] for r in public.get("records", []) if r.get("code") in expired
                and (r.get("price_date") or "") <= expired[r["code"]] <= (radar.get("price_date") or "")}
    if radar:
        radar["records"] = [r for r in radar["records"] if r["code"] not in excluded]
        for rank, row in enumerate(radar["records"], 1):
            row["priority_rank"] = rank
        radar["core_count"] = len(radar["records"])
        radar["daily_coverage"] = sum(bool(r.get("price_date")) for r in radar["records"])
        radar["status_counts"] = dict(Counter(r["provisional_status"] for r in radar["records"]))
        (D/"premium/opportunity-radar.json").write_text(json.dumps(public_radar(radar), ensure_ascii=False, allow_nan=False, separators=(",", ":"))+"\n", encoding="utf-8")
    margin=read("margin/latest.json"); legacy=read("latest.json")
    etf=read("premium/etf-pcf/latest.json")
    summer=read("curated/shikiho-2026-summer-performance.json"); spring=read("curated/shikiho-2027-spring-performance.json")
    quality=read("quality/live-quarantine.json"); cq=read("core/quality/quote-quarantine.json"); ext=read("extended/latest.json")
    records=[r for r in public.get("records", []) if r["code"] not in excluded]
    ext_month=max((r.get("latest_month") for r in ext.get("records",[]) if r.get("latest_month")), default=ext.get("signal_month"))
    ext_count=sum(bool(ext_month) and r.get("latest_month")==ext_month for r in ext.get("records",[]))
    price_date=radar.get("price_date")
    same_day=sum(bool(price_date) and r.get("price_date")==price_date and valid_price(r.get("current_price")) for r in records)
    confirmed=Counter(r.get("confirmed_month") for r in records if r.get("confirmed_month"))
    stale=sum(r.get("fundamentals_stale") is True for r in records)
    basket=spring.get("basket") or []
    ef=etf.get("summary") or {}
    etf_errors=[str(x["code"]) for x in etf.get("errors",[]) if x.get("code")]
    repairs=read("core/quality/chart-bar-quarantine.json").get("records", {})
    total=(core.get("core_count") or 0) - len(excluded)
    margin_wait=radar.get("margin_eligible_codes")==0
    def item(name,date,limit,note="",**extra):return dict(name=name,date=date,limit=limit,note=note,**extra)
    rows=[
      item("全銘柄株価・観察レーダー",radar.get("price_date"),4,f"終値の日付が一致 {same_day}/{total}社（上場廃止{len(excluded)}社を除外）",partial=same_day!=total),
      item("全銘柄確定月足",max(confirmed,default=None),None,f"表示月の判定 {confirmed[max(confirmed,default=None)]}社",monthly=True),
      item("信用残高",margin.get("latest_date"),7,"連続4週の評価待ち" if margin_wait else "日次公表・週単位評価",waiting=margin_wait),
      item("旧月足ランキング",legacy.get("signal_month"),None,"旧判定月",monthly=True),
      item("ETF組入変化",ef.get("latest_fund_date"),4,
           f"{ef.get('available_count','—')}/{ef.get('active_target_count','—')}ファンド、取得エラー {ef.get('error_count','—')}件"
           + ("（" + "、".join(etf_errors[:5]) + "）" if etf_errors else ""),partial=bool(ef.get("error_count"))),
      item("四季報夏号",summer.get("latest_price_date"),4,f"{summer.get('complete_count','—')}/20社"),
      item("四季報新春号",basket[-1].get("date") if basket else None,4,"基準日終値待ち" if spring.get("status")=="waiting" else f"{len(spring.get('records') or {})}/29社" + ("・比較用ETFは確認中" if basket and basket[-1].get("benchmark_pct") is None else "")),
      item("拡張対象月足",ext_month,None,f"表示月 {ext_count}/{ext.get('requested','—')}件" if ext_month else "手動取得・未生成",monthly=bool(ext_month),manual=True),
    ]
    for row in rows:
        if row["name"] in ("全銘柄株価・観察レーダー", "四季報新春号", "ETF組入変化", "四季報夏号"):
            if row["date"] and row["date"] == dates.get("price_date"):
                row["next_session"] = dates.get("next_session")
            elif (row["date"] or "") < (dates.get("price_date") or ""):
                row["next_session"] = dates["price_date"]
    result={"repaired_bars":len(repairs),"generated_at":datetime.now(timezone.utc).isoformat(),"rows":rows,"legacy_quarantined":len(quality.get("records") or {}),"core_quarantined":len(cq.get("records") or {}),"core_invalid_current":sum(r.get("current_price") is not None and not valid_price(r.get("current_price")) for r in records),"fundamentals_stale":stale,"dividend_history_coverage":core.get("dividend_history_coverage"),"dividend_history_gap_records":core.get("dividend_history_gap_record_count")}
    (D/"site-health.json").write_text(json.dumps(result,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")
    print("Site health generated:",len(rows),"rows")
if __name__=="__main__":main()
