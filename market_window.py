"""Use date-bounded requests for Japanese daily bars after the session."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def daily_end(period, interval, now=None):
    # Yahoo's rolling ranges can lag the final session. Make the exclusive
    # end explicit in exchange time, without changing intraday requests.
    if interval != "1d" or period not in {"1mo", "1y"}:
        return None
    tokyo = ZoneInfo("Asia/Tokyo")
    local = (now or datetime.now(tokyo)).astimezone(tokyo)
    if local.weekday() < 5 and 9 <= local.hour < 16:
        return None
    return (local.date() + timedelta(days=int(local.hour >= 16))).isoformat()
