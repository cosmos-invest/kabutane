"""Last completed Tokyo stock-market session for daily production feeds."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TOKYO = ZoneInfo("Asia/Tokyo")


def completed_session(now=None):
    import jpholiday
    local = (now or datetime.now(TOKYO)).astimezone(TOKYO)
    day = local.date() - timedelta(days=int(local.hour < 16))
    while (day.weekday() >= 5 or jpholiday.is_holiday(day)
           or (day.month == 1 and day.day <= 3) or (day.month, day.day) == (12, 31)):
        day -= timedelta(days=1)
    return day


def daily_end(period, interval, now=None):
    # end is exclusive. A retry during trading must not publish a partial bar.
    if interval != "1d" or period not in {"1mo", "1y"}:
        return None
    return (completed_session(now) + timedelta(days=1)).isoformat()


def require_closes(frames, target_count, day):
    from math import ceil
    count = sum(not frame.empty and frame.index[-1].date() == day for frame in frames.values())
    print(f"Completed session {day}: {count}/{target_count} closes")
    if count < ceil(target_count * 0.90):
        raise RuntimeError(f"Missing closing prices for {day}: {count}/{target_count}")
