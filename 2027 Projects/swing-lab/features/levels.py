"""Support and resistance: prices where confirmed swing points cluster."""
from dataclasses import dataclass

import numpy as np

from .chart import Chart

LOOKBACK = 500      # about two years of daily bars
TOLERANCE = 0.75    # swing points within this many ATRs count as the same level
NEAR = 0.25


@dataclass(frozen=True)
class Level:
    price: float
    low: float
    high: float
    touches: int
    last_bar: int


def cluster(swings, width: float) -> list[Level]:
    """Group swing prices so that no group is wider than `width`."""
    groups = []
    for s in sorted(swings, key=lambda s: s.price):
        if groups and s.price - groups[-1][0].price <= width:
            groups[-1].append(s)
        else:
            groups.append([s])
    return [Level(float(np.mean([s.price for s in g])), g[0].price, g[-1].price, len(g), max(s.bar for s in g))
            for g in groups]


def key_levels(chart: Chart, i: int, count: int = 3) -> dict:
    """Nearest levels under and over the price at bar i. An empty list means none was found."""
    atr, close = chart.atr[i], chart.close[i]
    if not np.isfinite(atr):
        return {"support": [], "resistance": [], "at": None, "high_52w": None, "low_52w": None}
    recent = [s for s in chart.swings_at(i) if s.bar > i - LOOKBACK]
    levels = cluster(recent, TOLERANCE * atr)
    at = [x for x in levels if x.low - NEAR * atr <= close <= x.high + NEAR * atr]
    rest = [x for x in levels if x not in at]
    year = slice(max(0, i - 251), i + 1)
    full = i >= 251
    return {
        "support": sorted((x for x in rest if x.price < close), key=lambda x: -x.price)[:count],
        "resistance": sorted((x for x in rest if x.price > close), key=lambda x: x.price)[:count],
        "at": max(at, key=lambda x: x.touches) if at else None,
        "high_52w": float(chart.high[year].max()) if full else None,
        "low_52w": float(chart.low[year].min()) if full else None,
    }
