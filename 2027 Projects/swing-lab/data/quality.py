"""Turn raw source rows into clean base bars that sit exactly on the calendar."""
import numpy as np
import pandas as pd

from . import DataError
from .sessions import GRIDS, NY, utc

PRICES = ["open", "high", "low", "close"]
MAX_ROUNDING = 0.005        # highs and lows may miss the open or close by this much
MAX_EXTENDED_MOVE = 0.35    # log move from the last regular close
MAX_EXTENDED_BODY = 0.04    # log move inside one after-hours hour that has no volume behind it
BASE_COLUMNS = ["ts", "end_ts", "available_at", "session", "segment", *PRICES, "volume"]


def conform(raw: pd.DataFrame, base: str, now) -> tuple[pd.DataFrame, dict]:
    """Clean `raw` (ts, OHLCV). Returns the bars and a count of rows dropped or corrected, by reason.

    Every decision about a row uses only that row and earlier ones.
    """
    dropped = {}

    def keep(df, mask, reason):
        n = int((~mask).sum())
        if n:
            dropped[reason] = dropped.get(reason, 0) + n
        return df[mask]

    df = raw[["ts", *PRICES, "volume"]].copy()
    if df.empty:
        return pd.DataFrame(columns=BASE_COLUMNS), dropped
    df["ts"] = utc(df["ts"])
    df["volume"] = df["volume"].fillna(0).astype(float)
    dates = df["ts"].dt.tz_convert(NY).dt.tz_localize(None).dt.normalize()
    grid = GRIDS[base](dates.min(), dates.max())
    if base == "1d":  # sources stamp daily bars at midnight; the calendar gives the real open
        df = df.assign(session=dates).drop(columns="ts").merge(grid, on="session", how="left")
    else:
        df = df.merge(grid, on="ts", how="left")
    df = keep(df, df["segment"].notna(), "outside the exchange calendar")
    df = keep(df, df["available_at"] <= utc(pd.Series([now])).iloc[0], "still forming")
    df = keep(df, ~df.duplicated("ts", keep="last"), "duplicate")
    df = keep(df, np.isfinite(df[PRICES]).all(axis=1) & (df[PRICES] > 0).all(axis=1) & (df["volume"] >= 0),
              "missing or impossible price")

    top, bottom = df[["open", "close"]].max(axis=1), df[["open", "close"]].min(axis=1)
    unverified = (df["segment"] != "regular") & (df["volume"] == 0)
    # Quotes with no volume behind them: trust the open and close, not the wicks.
    df["high"] = df["high"].where(~unverified, top)
    df["low"] = df["low"].where(~unverified, bottom)
    df = keep(df, (df["high"] >= top * (1 - MAX_ROUNDING)) & (df["low"] <= bottom * (1 + MAX_ROUNDING)),
              "high or low contradicts open or close")
    df["high"], df["low"] = df[PRICES].max(axis=1), df[PRICES].min(axis=1)

    df = df.sort_values("ts")
    unverified = (df["segment"] != "regular") & (df["volume"] == 0)
    last_regular = df["close"].where(df["segment"] == "regular").ffill()
    move = np.log(df[["open", "close"]].div(last_regular, axis=0)).abs().max(axis=1, skipna=False)
    checkable = ~unverified | move.notna()
    df = keep(df, checkable, "after-hours price before the first regular bar")
    df = keep(df, (~unverified | (move <= MAX_EXTENDED_MOVE))[checkable], "unreliable after-hours price")
    df = df.reset_index(drop=True)
    fixed = _settle_after_hours(df)
    if fixed:
        dropped["unconfirmed after-hours jump, held back"] = fixed
    return df[BASE_COLUMNS], dropped


def _settle_after_hours(df) -> int:
    """Hold back jumps inside a no-volume hour, in place, using only earlier rows.

    Bad quotes last one hour. A real move is still there when the next hour opens, so it is picked
    up then. When open and close disagree, both take the one nearer the last accepted price.
    """
    unverified = (df["segment"] != "regular") & (df["volume"] == 0)
    jumps = df.index[unverified & (np.log(df["close"] / df["open"]).abs() > MAX_EXTENDED_BODY)]
    for i in jumps:
        last = df.at[i - 1, "close"]  # a regular bar always comes first, so this exists
        price = min(df.at[i, "open"], df.at[i, "close"], key=lambda p: abs(np.log(p / last)))
        df.loc[i, PRICES] = price
    return len(jumps)


def rescale_factor(stored: pd.DataFrame, fresh: pd.DataFrame) -> float:
    """How far stored prices are from fresh ones after a split or spin-off. 1.0 means no change."""
    regular = fresh[fresh["segment"] == "regular"]
    both = stored.merge(regular[["ts", "close"]], on="ts", suffixes=("_old", "_new"))
    if len(both) < 3:
        return 1.0
    ratio = both["close_old"] / both["close_new"]
    factor = float(ratio.median())
    off = (ratio / factor - 1).abs() > 0.02
    changed = (ratio - 1).abs() > 0.015
    if off.mean() > 0.2 and changed.mean() > 0.2:
        raise DataError("Stored and new prices disagree in an uneven way. Run feed with --rebuild for this ticker.")
    return factor if abs(np.log(factor)) > 0.015 else 1.0
