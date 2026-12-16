"""Attach evidence-backed per-stock dates without changing prices or ranks."""
from datetime import date
from pathlib import Path
import json
import re
from quote_quality import valid_price


def reconcile(data):
    def read(path):
        return json.loads((data / path).read_text(encoding="utf-8"))

    def save(path, value):
        (data / path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    ranking = read("ranking.json")
    latest = read("latest.json")
    if ranking.get("signal_month") != latest.get("signal_month"):
        raise ValueError("Ranking and confirmed month disagree")
    dates = {}
    for row in ranking["rows"]:
        code = row["code"]
        if not re.fullmatch("[0-9A-Z]{4}", code):
            raise ValueError("Invalid ranking code")
        source = f"daily/{code}.json"
        if not (data / source).exists():
            source = f"charts/{code}.json"
        record = read(source)
        bars = record.get("daily") or []
        bar = bars[-1] if bars else {}
        close = bar.get("close")
        if record.get("code") == code and valid_price(close) and valid_price(row.get("current_price")) and abs(float(close)-float(row["current_price"])) <= 0.005:
            dates[code] = date.fromisoformat(bar["date"]).isoformat()
        row["price_date"] = dates.get(code)
    if not dates:
        raise ValueError("No verifiable prices for ranking")
    day = max(dates.values())
    ranking["price_date"] = day
    ranking["same_day_count"] = sum(d == day for d in dates.values())
    save("ranking.json", ranking)
    if not latest.get("daily_price_date"):
        latest["daily_price_date"] = day
        save("latest.json", latest)
    for name in ("daily-change.json", "daily-snapshot.json"):
        payload = read(name)
        if not payload.get("price_date"):
            payload["price_date"] = day
            save(name, payload)
    print("Ranking dates:", day, ranking["same_day_count"], "/", len(ranking["rows"]))


if __name__ == "__main__":
    reconcile(Path(__file__).resolve().parent / "data")
