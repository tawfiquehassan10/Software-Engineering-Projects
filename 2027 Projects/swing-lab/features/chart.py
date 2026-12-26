"""Indicators and swing points for one ticker and timeframe.

Everything at bar i uses bars 0..i only, so one Chart can be read at any past bar.
"""
from bisect import bisect_right
from dataclasses import dataclass

import numpy as np
import pandas as pd

SWING_ATR = 2.0  # a swing point is confirmed once price closes this many ATRs away from it


@dataclass(frozen=True)
class Swing:
    kind: str    # "high" or "low"
    bar: int     # where the turn happened
    price: float
    known: int   # the later bar that confirmed it; before this bar nobody could have known


def wilder(series: pd.Series, n: int) -> pd.Series:
    return series.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def ema(series: pd.Series, n: int) -> pd.Series:
    return series.ewm(span=n, adjust=False, min_periods=n).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    change = close.diff()
    gain, loss = wilder(change.clip(lower=0), n), wilder(-change.clip(upper=0), n)
    return (100 * gain / (gain + loss)).where(gain + loss > 0, 50.0).where(gain.notna())


def atr(high: pd.Series, low: pd.Series, close: pd.Series, n: int = 14) -> pd.Series:
    before = close.shift()
    true_range = pd.concat([high - low, (high - before).abs(), (low - before).abs()], axis=1).max(axis=1)
    return wilder(true_range, n)


class Chart:
    def __init__(self, bars: pd.DataFrame):
        bars = bars.reset_index(drop=True)
        self.bars = bars
        close = bars["close"]
        self.open, self.high, self.low, self.close, self.volume = (
            bars[c].to_numpy(float) for c in ("open", "high", "low", "close", "volume"))
        self.day = bars["bar_start"].dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
        line = ema(close, 12) - ema(close, 26)
        columns = {
            "atr": atr(bars["high"], bars["low"], close), "rsi": rsi(close),
            "ema21": ema(close, 21), "sma50": close.rolling(50).mean(), "sma200": close.rolling(200).mean(),
            "macd": line, "signal": line.ewm(span=9, adjust=False, min_periods=9).mean(),
            "volume50": bars["volume"].rolling(50).mean(),
        }
        for name, values in columns.items():
            setattr(self, name, values.to_numpy(float))
        self.swings = self._find_swings()
        self._known = [s.known for s in self.swings]

    def __len__(self):
        return len(self.close)

    def swings_at(self, i: int, kind: str | None = None) -> list[Swing]:
        """Swing points already confirmed at bar i, oldest first."""
        found = self.swings[:bisect_right(self._known, i)]
        return [s for s in found if s.kind == kind] if kind else found

    def _find_swings(self) -> list[Swing]:
        out, ready = [], np.flatnonzero(np.isfinite(self.atr))
        if not len(ready):
            return out
        first = int(ready[0])
        top = bottom = first     # running extremes since the last swing
        seeking = None           # which kind of swing comes next; unknown at the start
        for i in range(first, len(self)):
            if self.high[i] >= self.high[top]:
                top = i
            if self.low[i] <= self.low[bottom]:
                bottom = i
            gap = SWING_ATR * self.atr[i]
            if seeking != "low" and self.high[top] - self.close[i] >= gap:
                out.append(Swing("high", top, float(self.high[top]), i))
                seeking, bottom = "low", top + int(np.argmin(self.low[top:i + 1]))
                top = i
            elif seeking != "high" and self.close[i] - self.low[bottom] >= gap:
                out.append(Swing("low", bottom, float(self.low[bottom]), i))
                seeking, top = "high", bottom + int(np.argmax(self.high[bottom:i + 1]))
                bottom = i
        return out
