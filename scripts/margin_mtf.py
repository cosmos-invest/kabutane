"""Point-in-time margin observations. The experiment never changes live ranks."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from math import isfinite
import json

VERSION = "margin_mtf_v1"


def valid(x):
    return isinstance(x, (int, float)) and isfinite(x) and x >= 0


def change(now, before):
    return round(100 * (now / before - 1), 2) if valid(now) and valid(before) and before else None


def observe(history, prices, sessions, splits=()):
    """sessions includes only market sessions through the dated JPX report."""
    if not sessions:
        return None
    end = sessions[-1]
    latest_split = max((d for d in splits if d <= end), default="")
    hist = {r["date"]: r for r in history if r.get("frequency") == "daily"
            and latest_split <= r["date"] <= end and valid(r.get("buy_balance"))}
    if end not in hist:
        return None
    now = hist[end]
    buy = now["buy_balance"]
    out = {"date": end, "buy": buy, "sell": now.get("sell_balance"), "ratio": now.get("ratio")}
    points = {}
    for days in (1, 3, 5):
        span = sessions[-days-1:]
        if len(span) != days + 1 or not all(d in hist for d in span):
            continue
        first = hist[span[0]]
        out[f"buy_{days}d"] = change(buy, first["buy_balance"])
        if days == 5:
            out["sell_5d"] = change(now.get("sell_balance"), first.get("sell_balance"))
            out["ratio_5d"] = change(now.get("ratio"), first.get("ratio"))
            if out["buy_5d"] is not None:
                points["daily"] = sum(w for n, w in ((1, 1), (3, 3), (5, 4))
                                      if (out.get(f"buy_{n}d") or 0) < 0)
            bars = [prices.get(d) for d in span]
            if all(b and valid(b[4]) and b[4] > 0 for b in bars):
                out["price_5d"] = change(bars[-1][4], bars[0][4])
                if out["buy_5d"] is not None:
                    points["price"] = (3 if out["price_5d"] > 0 else 0) + (3 if out["buy_5d"] < 0 else 0)
            if all(b and valid(b[5]) for b in bars[1:]):
                volume = sum(b[5] for b in bars[1:]) / 5
                if volume:
                    out["volume_days"] = round(buy / volume, 2)
                    points["volume"] = sum(buy / volume <= limit for limit in (1, 3, 5, 10))
    weekly = {}
    for day in sessions:
        d = date.fromisoformat(day)
        weekly[d - timedelta(days=d.weekday())] = day
    dates = list(weekly.values())
    for weeks in (4, 13):
        span = dates[-weeks:]
        if len(span) < weeks or not all(d in hist for d in span):
            continue
        if (list(weekly)[-1] - list(weekly)[-weeks]).days != 7 * (weeks - 1):
            continue
        values = [hist[d]["buy_balance"] for d in span]
        delta = change(buy, values[0])
        out[f"buy_{weeks}w"] = delta
        if weeks == 4 and delta is not None:
            points["weekly"] = 2 * sum(a > b for a, b in zip(values, values[1:])) + 2 * (delta < 0)
    out["points"] = points
    out["available"] = sum(w for k, w in (("daily",8),("weekly",8),("price",6),("volume",4)) if k in points)
    return out


def attach(rows, root, margin_date):
    price_date = max((r.get("price_date") or "" for r in rows), default="")
    if not margin_date or not price_date or not 0 <= (date.fromisoformat(price_date) - date.fromisoformat(margin_date)).days <= 7:
        return
    groups = defaultdict(list)
    for row in rows:
        groups[row["code"][:2]].append(row)
    def read(path):
        return json.loads(path.read_text(encoding="utf-8"))["records"] if path.exists() else {}
    # Use the market calendar, not each stock's available observations.
    counts = Counter()
    for prefix in groups:
        base = read(root / "core/charts" / f"{prefix}.json")
        daily = read(root / "core/daily" / f"{prefix}.json")
        for row in groups[prefix]:
            sources = [base.get(row["code"]) or {}, daily.get(row["code"]) or {}]
            counts.update({b[0] for src in sources for b in src.get("daily", [])})
    sessions = sorted(d for d, count in counts.items() if count >= len(rows) / 2)
    if margin_date not in sessions or len([d for d in sessions if d > margin_date]) > 2:
        return
    sessions = [d for d in sessions if d <= margin_date][-70:]
    for prefix, group in groups.items():
        history = read(root / "margin" / f"{prefix}.json")
        base = read(root / "core/charts" / f"{prefix}.json")
        daily = read(root / "core/daily" / f"{prefix}.json")
        for row in group:
            code = row["code"]
            sources = [base.get(code) or {}, daily.get(code) or {}]
            bars = {b[0]: b for src in sources for b in src.get("daily", []) if len(b) >= 6}
            splits = [e["date"] for src in sources for e in src.get("corporate_events", []) if e.get("type") == "SPLIT"]
            row["margin_mtf"] = observe(history.get(code, []), bars, sessions, splits)
