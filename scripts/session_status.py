"""Disambiguate missing quotes and recently delisted JPX stocks."""
from datetime import date, timedelta
from market_window import completed_session, TOKYO
from datetime import datetime
from bs4 import BeautifulSoup
import requests

SOURCE = "https://www.jpx.co.jp/listing/stocks/delisted/index.html"


def recent_delistings(html, day):
    found = {}
    for row in BeautifulSoup(html, "html.parser").select("tr"):
        cells = [cell.get_text(strip=True) for cell in row.select("td")]
        if len(cells) < 4 or cells[3] not in ("プライム", "グロース", "スタンダード"):
            continue
        try:
            effective = date.fromisoformat(cells[0].replace("/", "-"))
        except ValueError:
            continue
        if day - timedelta(days=60) <= effective <= day and len(cells[2]) == 4:
            found[cells[2]] = effective.isoformat()
    return found


def metadata(day, old):
    delisted = dict(old.get("delisted", {}))
    try:
        response = requests.get(SOURCE, timeout=20)
        response.raise_for_status()
        delisted.update(recent_delistings(response.content, day))
    except requests.RequestException as error:
        print("JPX delisting notice unavailable:", type(error).__name__)
    following = day + timedelta(days=1)
    while completed_session(datetime.combine(following, datetime.max.time(), TOKYO)) != following:
        following += timedelta(days=1)
    return dict(next_session=following.isoformat(), delisting_source=SOURCE,
                delisted={c:d for c,d in delisted.items() if 0 <= (day-date.fromisoformat(d)).days <= 60})
