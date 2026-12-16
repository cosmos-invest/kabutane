"""Quarantine outdated and implausible live records, without inventing prices.
Past monthly observations and fixed Shikiho lists are not modified.
"""
from pathlib import Path
import csv
from collections import Counter
from datetime import datetime, timezone
import build_market_reports as reports
import build_daily_snapshot as snapshots
from quote_quality import finite, valid_price, valid_return, valid_rank_row

ROOT = Path(__file__).resolve().parent

def load(path, default):
    return reports.read_json(path, default) or default

def save(path, value):
    reports.write_json(path, value)

def current_codes(root):
    with (root / "stocks.csv").open(encoding="utf-8-sig", newline="") as f:
        codes = {str(r["code"]).strip().upper() for r in csv.DictReader(f) if r.get("code")}
    if len(codes) < 1000:
        raise RuntimeError("Current universe incomplete; refusing cleanup")
    return codes

def clean(root=ROOT):
    data = root / "data"
    latest = load(data / "latest.json", {})
    if not latest.get("records"):
        raise RuntimeError("Current candidate data missing")
    codes = current_codes(root)
    quality_path = data / "quality" / "live-quarantine.json"
    audit = load(quality_path, {"records": {}})
    quarantined = audit.setdefault("records", {})
    removed, flagged = set(), set()
    clean_rows = []
    for row in latest["records"]:
        code = str(row.get("code") or "").upper()
        reasons = []
        if code not in codes:
            reasons.append("not_in_current_stock_universe")
            removed.add(code)
        if (row.get("current_price") is not None and not valid_price(row.get("current_price"))) or (row.get("return_since_gc_pct") is not None and not valid_return(row.get("return_since_gc_pct"))):
            reasons.append("quote_requires_review")
            flagged.add(code)
        if reasons:
            quarantined.setdefault(code, {"record": row.copy(), "reasons": reasons,
                "detected_at": datetime.now(timezone.utc).isoformat()})
            overlay = data / "daily" / (code + ".json")
            if overlay.is_file():
                archive = root / "history" / "quality" / (code + ".json")
                if not archive.exists():
                    save(archive, load(overlay, {}))
                overlay.unlink()
            if code in removed:
                continue
            row = dict(row)
            for k in ("current_price", "return_since_gc_pct", "change_from_signal_month_pct", "daily_change_pct", "gc_return_rank", "previous_gc_return_rank", "gc_rank_change"):
                row[k] = None
            row["quote_quality"] = "review_required"
        clean_rows.append(row)
    affected = removed | flagged
    if not affected:
        print("Live data clean; no changes")
        return
    if not clean_rows:
        raise RuntimeError("Cleanup would remove all records")
    latest["records"] = clean_rows
    summary = latest["summary"]
    summary.update(active_count=len(clean_rows),
                   new_count=sum(r.get("status")=="NEW" for r in clean_rows),
                   up_count=sum(finite(r.get("return_since_gc_pct")) is not None and finite(r.get("return_since_gc_pct"))>=0 for r in clean_rows),
                   down_count=sum(finite(r.get("return_since_gc_pct")) is not None and finite(r.get("return_since_gc_pct"))<0 for r in clean_rows),
                   cosmos_focus_count=sum(r.get("cosmos_focus") is True for r in clean_rows))
    old_rank = load(data / "ranking.json", {})
    for key in ("rows", "comparison_rows"):
        original = old_rank.get(key) or []
        valid = [r for r in original if str(r.get("code")) not in affected and str(r.get("code")) in codes and valid_rank_row(r)]
        if len(valid) != len(original):
            for i,r in enumerate(valid,1):
                r["rank"] = i
        old_rank[key] = valid
    rank = reports.build_ranking(latest, old_rank, latest.get("daily_price_date"))
    change = reports.build_daily_change(rank, old_rank)
    save(data / "latest.json", latest)
    save(data / "ranking.json", rank)
    save(data / "daily-change.json", change)
    snapshot = snapshots.build_snapshot(root)
    save(data / "daily-snapshot.json", snapshot)
    feed_path = data / "daily-events.json"
    feed = load(feed_path, {})
    if feed:
        events = [r for r in feed.get("events", []) if str(r.get("code")) not in affected and r.get("category") not in {"ranking","performance"}]
        feed["events"] = events
        cats = Counter(r.get("category") for r in events)
        severity = Counter(r.get("severity") for r in events)
        feed["summary"] = {"event_count":len(events), "high_count":severity["high"], "medium_count":severity["medium"], "low_count":severity["low"],
                           "signal_count":cats["signal"],"ranking_count":cats["ranking"],"price_count":cats["price"],"performance_count":cats["performance"]}
        save(feed_path, feed)
    csv_path = root / "result.csv"
    if csv_path.exists():
        with csv_path.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f)
            fields=reader.fieldnames
            rows=list(reader)
        if fields:
            with csv_path.open("w",encoding="utf-8-sig",newline="") as f:
                writer=csv.DictWriter(f,fieldnames=fields)
                writer.writeheader()
                for row in rows:
                    code=str(row.get("code"))
                    if code in removed:
                        continue
                    if code in flagged:
                        for key in ("current_price","return_since_gc_pct","change_from_signal_month_pct"):
                            if key in row: row[key]=""
                    writer.writerow(row)
    audit.update({"current_removed_count":len(removed),"current_flagged_count":len(flagged),"last_cleanup":datetime.now(timezone.utc).isoformat(),"universe_source":"stocks.csv"})
    save(quality_path,audit)
    print(f"Quarantined: {len(removed)} out-of-universe, {len(flagged)} quotes requiring review; live candidates {len(clean_rows)}; ranking {rank['count']}")

if __name__ == "__main__":
    clean()
