"""Build the eight timeframes from base bars without looking ahead.

A bar's window and `available_at` come only from the exchange calendar, which is published in
advance. Nothing about them depends on which rows happen to have arrived.
"""
import pandas as pd

from . import DataError
from .sessions import DAILY_DELAY, NY, hourly_grid, sessions, utc

BASE_OF = {"6h": "1h", "12h": "1h", "1d": "1d", "3d": "1d", "5d": "1d", "12d": "1d", "1mo": "1d", "6mo": "1d"}
TIMEFRAMES = tuple(BASE_OF)
OPEN_OFFSET = pd.Timedelta(hours=9, minutes=30)
COLUMNS = ["bar_start", "bar_end", "available_at", "open", "high", "low", "close", "volume",
           "n_base", "n_expected", "is_closed"]


def _intraday_windows(ts: pd.Series, hours: int) -> pd.DataFrame:
    """Window for each timestamp on a New York clock grid anchored at 09:30."""
    local = ts.dt.tz_convert(NY).dt.tz_localize(None) - OPEN_OFFSET
    step = pd.Timedelta(hours=hours)
    start = local.dt.normalize() + ((local - local.dt.normalize()) // step) * step + OPEN_OFFSET
    # Boundaries are 03:30, 09:30, 15:30 and 21:30, so they never fall in a clock change.
    return pd.DataFrame({"bar_start": utc(start.dt.tz_localize(NY)), "bar_end": utc((start + step).dt.tz_localize(NY))})


def _intraday_plan(base: pd.DataFrame, hours: int) -> pd.DataFrame:
    grid = hourly_grid(base["session"].min(), base["session"].max())
    grid = pd.concat([grid, _intraday_windows(grid["ts"], hours)], axis=1)
    plan = grid.groupby("bar_start", as_index=False).agg(
        bar_end=("bar_end", "first"), last_base=("available_at", "max"), n_expected=("ts", "size"))
    # An after-hours hour on an early-close day can overrun its window.
    plan["available_at"] = plan[["bar_end", "last_base"]].max(axis=1)
    keys = grid[["ts", "bar_start"]]
    return keys.merge(plan.drop(columns="last_base"), on="bar_start")


def _daily_plan(tf: str) -> pd.DataFrame:
    s = sessions()
    if tf.endswith("mo"):
        months = s["session"].dt.year * 12 + s["session"].dt.month - 1
        bucket = months // int(tf[:-2])
    else:
        bucket = s["ordinal"] // int(tf[:-1])
    s = s.assign(bucket=bucket)
    plan = s.groupby("bucket", as_index=False).agg(
        bar_start=("open", "first"), bar_end=("close", "last"), n_expected=("session", "size"))
    plan["available_at"] = plan["bar_end"] + DAILY_DELAY
    return s[["open", "bucket"]].rename(columns={"open": "ts"}).merge(plan, on="bucket").drop(columns="bucket")


def resample(base: pd.DataFrame, tf: str, now, include_forming: bool = False) -> pd.DataFrame:
    """Bars of timeframe `tf` as they could be known at `now`.

    `base` needs ts, session, available_at and OHLCV. Rows not yet available at `now` are ignored.
    """
    if tf not in BASE_OF:
        raise DataError(f"Unknown timeframe {tf}. Choose from {', '.join(TIMEFRAMES)}.")
    now = utc(pd.Series([now])).iloc[0]
    base = base[base["available_at"] <= now].sort_values("ts")
    if base.empty:
        return pd.DataFrame(columns=COLUMNS)
    plan = _intraday_plan(base, int(tf[:-1])) if BASE_OF[tf] == "1h" else _daily_plan(tf)
    rows = base[["ts", "open", "high", "low", "close", "volume"]].merge(plan, on="ts", how="left", validate="one_to_one")
    if rows["bar_start"].isna().any():
        raise DataError("Base bars found outside the exchange calendar.")
    bars = rows.groupby("bar_start", as_index=False).agg(
        bar_end=("bar_end", "first"), available_at=("available_at", "first"),
        open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"),
        volume=("volume", "sum"), n_base=("ts", "size"), n_expected=("n_expected", "first"))
    bars["is_closed"] = bars["available_at"] <= now
    if not include_forming:
        bars = bars[bars["is_closed"]]
    return bars[COLUMNS].reset_index(drop=True)


def align(times, bars: pd.DataFrame) -> pd.DataFrame:
    """For each decision time, the latest bar already available. The only safe way to join timeframes."""
    left = pd.DataFrame({"decision_time": utc(pd.Series(times))}).sort_values("decision_time")
    return pd.merge_asof(left, bars.sort_values("available_at"), left_on="decision_time", right_on="available_at")
