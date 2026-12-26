"""Momentum, volume behaviour and relative strength."""
import numpy as np
import pandas as pd

from .chart import Chart

DIVERGENCE_BARS = 20  # a divergence older than this is stale


def divergence(chart: Chart, i: int) -> str | None:
    """Price makes a new extreme between two swings, but RSI does not follow."""
    found = []
    for kind, sign in (("low", 1), ("high", -1)):
        pair = chart.swings_at(i, kind)[-2:]
        if len(pair) < 2 or i - pair[1].bar > DIVERGENCE_BARS or pair[1].bar - pair[0].bar > 60:
            continue
        a, b = (chart.rsi[s.bar] for s in pair)
        further = sign * (pair[0].price - pair[1].price) > 0.25 * chart.atr[i]
        broken = sign * (pair[1].price - chart.close[i]) > 0
        if further and not broken and sign * (b - a) >= 3:
            found.append((pair[1].bar, "bullish" if kind == "low" else "bearish"))
    return max(found)[1] if found else None


def momentum(chart: Chart, i: int) -> dict:
    value = chart.rsi[i]
    gap = (chart.macd - chart.signal)[:i + 1]
    out = {"rsi": None, "rsi_state": None, "divergence": None, "macd": None, "macd_cross_bars_ago": None,
           "macd_widening": None}
    if np.isfinite(value):
        out["rsi"] = float(value)
        out["rsi_state"] = ("overbought" if value >= 70 else "oversold" if value <= 30 else
                            "strong" if value >= 55 else "weak" if value <= 45 else "neutral")
        out["divergence"] = divergence(chart, i)
    if np.isfinite(gap[-1]):
        side = gap > 0
        changes = np.flatnonzero((side[1:] != side[:-1]) & np.isfinite(gap[:-1])) + 1
        out["macd"] = "bullish" if side[-1] else "bearish"
        out["macd_cross_bars_ago"] = int(i - changes[-1]) if len(changes) else None
        out["macd_widening"] = bool(np.isfinite(gap[-2]) and abs(gap[-1]) > abs(gap[-2]))
    return out


def volume(chart: Chart, i: int, window: int = 25) -> dict:
    """Is volume heavier on up days (accumulation) or on down days (distribution)?"""
    empty = {"state": None, "up_down_ratio": None, "accumulation_days": None, "distribution_days": None,
             "relative_volume": None}
    if i < 50 or not chart.volume50[i] > 0:
        return empty
    part = slice(i - window + 1, i + 1)
    v, before = chart.volume[part], chart.volume[i - window:i]
    move = chart.close[part] / chart.close[i - window:i] - 1
    up, down = v[move > 0].sum(), v[move < 0].sum()
    ratio = float(up / down) if down > 0 else None
    # A day counts only if it moved a little and traded more than the day before.
    good, bad = int(((move > 0.002) & (v > before)).sum()), int(((move < -0.002) & (v > before)).sum())
    state = "mixed"
    if ratio is None or (ratio >= 1.25 and good >= bad):
        state = "accumulation"
    elif ratio <= 0.8 and bad >= good:
        state = "distribution"
    return {"state": state, "up_down_ratio": ratio, "accumulation_days": good, "distribution_days": bad,
            "relative_volume": float(chart.volume[i] / chart.volume50[i])}


def relative_strength(chart: Chart, i: int, other: Chart, spans=(21, 63)) -> dict:
    """Return minus the benchmark's over the same sessions, in percentage points. None if dates do not match."""
    mine = pd.Series(chart.close[:i + 1], index=chart.day[:i + 1])
    theirs = pd.Series(other.close, index=other.day)
    both = pd.concat([mine, theirs], axis=1, join="inner").to_numpy()
    if not len(both) or both.shape[0] <= max(spans) or mine.index[-1] not in theirs.index:
        return {f"{n}d": None for n in spans}
    return {f"{n}d": float(100 * ((both[-1] / both[-1 - n])[0] - (both[-1] / both[-1 - n])[1])) for n in spans}
