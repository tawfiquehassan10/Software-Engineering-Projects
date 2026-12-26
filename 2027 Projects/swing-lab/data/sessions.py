"""NYSE sessions and the hourly grid that base bars must sit on."""
from functools import lru_cache

import exchange_calendars as xc
import pandas as pd

NY = "America/New_York"
EPOCH = "1980-01-01"  # fixed, so multi-session bars line up for every ticker
DAILY_DELAY = pd.Timedelta(minutes=15)  # daily bars settle shortly after the close


def utc(values):
    """Timestamps as UTC with one resolution, so joins never mix units."""
    out = pd.to_datetime(values, utc=True)
    return out.dt.as_unit("us") if isinstance(out, pd.Series) else out.as_unit("us")


@lru_cache(maxsize=2)
def _sessions(end: str) -> pd.DataFrame:
    schedule = xc.get_calendar("XNYS", start=EPOCH, end=end).schedule
    out = pd.DataFrame({
        "session": schedule.index.as_unit("us"),
        "open": utc(schedule["open"]).to_numpy(),
        "close": utc(schedule["close"]).to_numpy(),
    })
    out["open"], out["close"] = utc(out["open"]), utc(out["close"])
    out["ordinal"] = range(len(out))
    return out


def sessions() -> pd.DataFrame:
    """Every NYSE session from 1980 to about a year ahead."""
    return _sessions(str((pd.Timestamp.now() + pd.Timedelta(days=370)).date()))


def hourly_grid(first, last) -> pd.DataFrame:
    """Expected hourly bars, 04:00 to four hours after the close, for sessions first..last.

    Hours are anchored to the open and the close, so none of them crosses either.
    """
    s = sessions()
    s = s[(s["session"] >= first) & (s["session"] <= last)]
    hour = pd.Timedelta(hours=1)
    parts = []

    def add(start, end, segment, keep=None):
        part = pd.DataFrame({"ts": start, "end_ts": end, "session": s["session"], "segment": segment})
        parts.append(part if keep is None else part[keep])

    for k in range(5):  # 04:00 to 09:00
        start = s["open"] - pd.Timedelta(minutes=330) + k * hour
        add(start, start + hour, "pre")
    add(s["open"] - hour / 2, s["open"], "pre")  # 09:00 to 09:30
    for k in range(7):
        start = s["open"] + k * hour
        add(start, (start + hour).where(start + hour < s["close"], s["close"]), "regular", start < s["close"])
    for k in range(4):
        add(s["close"] + k * hour, s["close"] + (k + 1) * hour, "post")
    grid = pd.concat(parts, ignore_index=True).sort_values("ts", ignore_index=True)
    grid["ts"], grid["end_ts"] = utc(grid["ts"]), utc(grid["end_ts"])
    grid["available_at"] = grid["end_ts"]
    return grid


def daily_grid(first, last) -> pd.DataFrame:
    s = sessions()
    s = s[(s["session"] >= first) & (s["session"] <= last)]
    return pd.DataFrame({
        "ts": s["open"], "end_ts": s["close"], "session": s["session"], "segment": "regular",
        "available_at": s["close"] + DAILY_DELAY,
    }).reset_index(drop=True)


GRIDS = {"1h": hourly_grid, "1d": daily_grid}
