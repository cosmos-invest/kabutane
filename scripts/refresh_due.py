"""Skip redundant scheduled processing, but retry stale completed sessions."""
import json
import os
from pathlib import Path
from market_window import completed_session


def due(target, daily, radar, etf, summer):
    stocks = daily.get("price_date") != target or summer.get("latest_price_date") != target
    funds = (bool(etf.get("error_count")) or (etf.get("latest_fund_date") or "") < target
             or not etf.get("active_target_count") or etf.get("available_count") != etf.get("active_target_count"))
    return {"daily": stocks, "etf": funds, "core": radar.get("price_date") != target}


def main():
    def read(path):
        file = Path("data") / path
        return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}

    target = completed_session().isoformat()
    state = due(target, read("daily-update-status.json"), read("premium/opportunity-radar.json"),
                read("premium/etf-pcf/status.json"), read("curated/shikiho-2026-summer-performance.json"))
    print(f"Through {target}: {state}")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        for key, value in state.items():
            print(f"{key}={str(value).lower()}", file=out)


if __name__ == "__main__":
    main()
