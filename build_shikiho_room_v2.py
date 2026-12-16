from __future__ import annotations

"""Corrected entry point for the summer Shikiho observation room.

Yahoo Finance's historical ``Close`` series is already adjusted for stock
splits, while it is not adjusted for cash dividends.  The original builder
applied the split ratio a second time, which could create artificial returns
of several hundred percent around a split date.  This module keeps ``Close``
directly, preserves dividend and split events as separate fields, and then
runs the existing payload builder.
"""

import pandas as pd

import build_shikiho_room as room


def split_adjusted_history(frame: pd.DataFrame) -> pd.DataFrame:
    """Return Yahoo split-adjusted closes without dividend reinvestment."""
    work = room.normalize_frame(frame)
    if work.empty:
        return pd.DataFrame()
    result = pd.DataFrame(index=work.index)
    result["close"] = pd.to_numeric(work["Close"], errors="coerce")
    result["dividend"] = pd.to_numeric(work["Dividends"], errors="coerce").fillna(0.0)
    result["split"] = pd.to_numeric(work["Stock Splits"], errors="coerce").fillna(0.0)
    return result.dropna(subset=["close"])


def main() -> None:
    # Use Yahoo's already adjusted prices only for the v2 build.
    original = room.split_adjusted_history
    try:
        room.split_adjusted_history = split_adjusted_history
        room.main()
    finally:
        room.split_adjusted_history = original


if __name__ == "__main__":
    main()
