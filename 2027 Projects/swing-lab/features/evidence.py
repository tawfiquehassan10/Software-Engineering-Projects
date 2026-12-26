"""Collect all chart evidence for one ticker at one moment."""
import pandas as pd

from data import DataError
from data.sessions import DAILY_DELAY, sessions, utc
from data.store import FeatureStore

from .chart import Chart
from .levels import key_levels
from .momentum import momentum, relative_strength, volume
from .patterns import patterns
from .regime import WEIGHTS, regime
from .trend import trend

BENCHMARKS = ("QQQ", "XLK")
VIEWS = {"5d": "bigger picture", "1d": "main", "6h": "entry"}
MIN_BARS = 60


def _chart(store, ticker, tf, as_of):
    try:
        bars = store.load(ticker, tf, as_of=as_of)
    except DataError:
        return None
    return Chart(bars) if len(bars) >= MIN_BARS else None


def gather(store: FeatureStore, ticker: str, as_of=None) -> dict:
    """Everything the chart says about `ticker` at `as_of`, plus a list of what is missing."""
    as_of = utc(pd.Series([as_of if as_of is not None else pd.Timestamp.now(tz="UTC")])).iloc[0]
    bars = store.load(ticker, "1d", as_of=as_of)
    if len(bars) < MIN_BARS:
        raise DataError(f"{ticker} has only {len(bars)} daily bars at that time. At least {MIN_BARS} are needed.")
    chart = Chart(bars)
    i, day = len(chart) - 1, chart.day.iloc[-1]
    s = sessions()
    behind = int(((s["close"] + DAILY_DELAY <= as_of) & (s["session"] > day)).sum())
    missing = []
    if behind:
        missing.append(f"The latest {behind} trading day(s). Prices are out of date: run python -m data update.")

    trends = {}
    for tf in VIEWS:
        view = chart if tf == "1d" else _chart(store, ticker, tf, as_of)
        trends[tf] = trend(view, len(view) - 1) if view is not None else None
        if trends[tf] is None or trends[tf]["label"] == "Unknown":
            missing.append(f"{tf} trend: not enough history.")
    others = {t: _chart(store, t, "1d", as_of) for t in {*BENCHMARKS, *WEIGHTS}}
    strength = {}
    for name in BENCHMARKS:
        if name == ticker:
            continue
        strength[name] = relative_strength(chart, i, others[name]) if others[name] is not None else {"21d": None, "63d": None}
        if None in strength[name].values():
            missing.append(f"Strength against {name}: feed it and bring both up to date.")
    market = regime(others, day)
    missing += [f"Regime input {t}: feed it first." for t, part in market["parts"].items() if part is None]
    return {
        "ticker": ticker, "session": day.date(), "data_time": bars["available_at"].iloc[-1], "sessions_behind": behind,
        "close": float(chart.close[i]), "atr": float(chart.atr[i]), "trend": trends, "patterns": patterns(chart, i),
        "levels": key_levels(chart, i), "momentum": momentum(chart, i), "volume": volume(chart, i),
        "relative_strength": strength, "regime": market, "missing": missing, "days": chart.day,
    }
