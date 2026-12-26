"""Draw price paths by hand, as (sessions, price) steps, on real trading days."""
import numpy as np
import pandas as pd

from data.resample import resample
from data.sessions import daily_grid, sessions

FAR = pd.Timestamp("2026-06-30", tz="UTC")


def bars_from_close(close, volume=None, wick=0.006, seed=0):
    days = sessions()["session"]
    days = days[days <= "2025-12-31"].iloc[-len(close):]
    df = daily_grid(days.iloc[0], days.iloc[-1])
    close = np.asarray(close, float)
    open_ = np.r_[close[0], close[:-1]]
    rng = np.random.default_rng(seed)
    df["open"], df["close"] = open_, close
    df["high"] = np.maximum(open_, close) * (1 + wick * rng.uniform(0.6, 1, len(close)))
    df["low"] = np.minimum(open_, close) * (1 - wick * rng.uniform(0.6, 1, len(close)))
    df["volume"] = np.full(len(close), 1e6) if volume is None else np.asarray(volume, float)
    return resample(df, "1d", FAR)


def path(start, *steps):
    """Straight lines between prices. `start` holds flat-ish for 80 sessions so indicators settle."""
    out = [start * (1 + 0.002 * (-1) ** k) for k in range(80)]
    for n, price in steps:
        out += list(np.linspace(out[-1], price, n + 1)[1:])
    return np.array(out)


def random_walk(n=900, seed=0, vol=0.02):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.standard_t(4, n) * vol / 1.4))
    return bars_from_close(close, rng.lognormal(14, 0.4, n), wick=0.01, seed=seed)
