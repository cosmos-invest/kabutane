"""Guard live ordinary-share quotes; extreme values require review."""
import math

def finite(value):
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (ValueError, TypeError, OverflowError):
        return None

def valid_price(value):
    n = finite(value)
    return n is not None and 0 < n <= 1_000_000

def valid_return(value):
    n = finite(value)
    return n is not None and -100 < n <= 100_000

def valid_rank_row(row):
    return valid_price(row.get("current_price")) and valid_return(row.get("return_since_gc_pct"))

def valid_bar(row):
    values = [row.get(k) for k in ("Open", "High", "Low", "Close")]
    if not all(valid_price(v) for v in values):
        return False
    o,h,l,c = map(float, values)
    return l <= min(o,c) and max(o,c) <= h
