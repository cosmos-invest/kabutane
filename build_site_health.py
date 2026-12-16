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
def main():
    core=read("core/manifest.json"); public=read("core/public-radar.json"); radar=read("premium/opportunity-radar.json")
    margin=read("margin/latest.json"); holder=read("large-holdings/latest.json"); legacy=read("latest.json")
    etf=read("premium/etf-pcf/latest.json"); research=read("premium/research/summary.json")
    summer=read("curated/shikiho-2026-summer-performance.json"); spring=read("curated/shikiho-2027-spring-performance.json")
    quality=read("quality/live-quarantine.json"); cq=read("core/quality/quote-quarantine.json"); ext=read("extended/latest.json")
    records=public.get("records") or []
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
    total=core.get("core_count")
    margin_wait=radar.get("margin_eligible_codes")==0
    def item(name,date,limit,note="",**extra):return dict(name=name,date=date,limit=limit,note=note,**extra)
    rows=[
      item("全銘柄株価・観察レーダー",radar.get("price_date"),4,f"基準日一致 {same_day}/{core.get('core_count','—')}社（取引中は速報）",partial=same_day!=total),
      item("全銘柄確定月足",max(confirmed,default=None),None,f"表示月の判定 {confirmed[max(confirmed,default=None)]}社",monthly=True),
      item("信用残高",margin.get("latest_date"),7,"連続4週の評価待ち" if margin_wait else "日次公表・週単位評価",waiting=margin_wait),
      item("大口保有",str(holder.get("generated_at") or "")[:10] or None,10,"収集日。提出日とは別"),
      item("旧月足ランキング",legacy.get("signal_month"),None,"旧判定月",monthly=True),
      item("ETF組入変化",str(etf.get("generated_at") or "")[:10] or None,4,
           f"{ef.get('available_count','—')}/{ef.get('active_target_count','—')}ファンド、取得エラー {ef.get('error_count','—')}件"
           + ("（" + "、".join(etf_errors[:5]) + "）" if etf_errors else ""),partial=bool(ef.get("error_count"))),
      item("観察エンジン研究",research.get("latest_snapshot"),4,f"観測 {research.get('snapshot_day_count','—')}日"),
      item("四季報夏号",summer.get("latest_price_date"),4,f"{summer.get('complete_count','—')}/20社"),
      item("四季報新春号",basket[-1].get("date") if basket else None,4,"基準日終値待ち" if spring.get("status")=="waiting" else f"{len(spring.get('records') or {})}/29社"),
      item("拡張対象月足",ext_month,None,f"表示月 {ext_count}/{ext.get('requested','—')}件" if ext_month else "手動取得・未生成",monthly=bool(ext_month),manual=True),
    ]
    result={"repaired_bars":len(repairs),"generated_at":datetime.now(timezone.utc).isoformat(),"rows":rows,"legacy_quarantined":len(quality.get("records") or {}),"core_quarantined":len(cq.get("records") or {}),"core_invalid_current":sum(r.get("current_price") is not None and not valid_price(r.get("current_price")) for r in records),"fundamentals_stale":stale,"dividend_history_coverage":core.get("dividend_history_coverage"),"dividend_history_gap_records":core.get("dividend_history_gap_record_count")}
    (D/"site-health.json").write_text(json.dumps(result,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")
    print("Site health generated:",len(rows),"rows")
if __name__=="__main__":main()
