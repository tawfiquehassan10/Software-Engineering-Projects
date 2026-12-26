"""Market regime from QQQ, SMH and XLE: Bull, Bear or Sideways."""
import numpy as np
import pandas as pd

from .chart import Chart

WEIGHTS = {"QQQ": 2, "SMH": 1, "XLE": 1}
HOLD = 5  # a new state must last this many sessions before it counts, which prevents flip-flopping


def index_states(chart: Chart) -> pd.DataFrame:
    """State of one index at every bar, each from that bar and earlier ones only."""
    close = pd.Series(chart.close)
    peak = close.rolling(252, min_periods=200).max()
    drawdown = close / peak - 1
    returns = np.log(close).diff()
    vol = returns.rolling(21).std() * np.sqrt(252)
    above, rising = close > chart.sma200, pd.Series(chart.sma50 > chart.sma200)
    raw = pd.Series("Sideways", index=close.index)
    raw[above & rising & (drawdown > -0.10)] = "Bull"
    raw[~above & (~rising | (drawdown <= -0.20))] = "Bear"
    raw[np.isnan(chart.sma200)] = None

    states, current, run = [], None, 0
    for k, state in enumerate(raw):
        run = run + 1 if k and state == raw[k - 1] else 1
        if state is not None and state == state and (current is None or run >= HOLD):
            current = state
        states.append(current)
    states = pd.Series(states, dtype=object)  # keeps "unknown" as None
    return pd.DataFrame({"day": chart.day, "state": states, "drawdown": drawdown, "volatility": vol,
                         "volatility_rank": vol.rolling(756, min_periods=252).rank(pct=True)})


def combine(states: dict) -> str | None:
    """Overall regime. QQQ counts double. Unknown if QQQ is missing."""
    if not states.get("QQQ"):
        return None
    value = {"Bull": 1, "Bear": -1}
    total = sum(w * value.get(states.get(t), 0) for t, w in WEIGHTS.items())
    return "Bull" if total >= 2 else "Bear" if total <= -2 else "Sideways"


def regime(charts: dict, day) -> dict:
    """Regime on `day`, using each index's latest session up to it."""
    parts = {}
    for ticker in WEIGHTS:
        chart = charts.get(ticker)
        table = index_states(chart) if chart is not None else pd.DataFrame(columns=["day"])
        table = table[table["day"] <= day]
        if table.empty or table["state"].iloc[-1] is None:
            parts[ticker] = None
            continue
        row = table.iloc[-1]
        parts[ticker] = {"state": row["state"], "drawdown": float(row["drawdown"]),
                         "volatility": float(row["volatility"]),
                         "volatility_rank": None if np.isnan(row["volatility_rank"]) else float(row["volatility_rank"])}
    qqq = parts["QQQ"] or {}
    return {"label": combine({t: p["state"] for t, p in parts.items() if p}), "parts": parts,
            "high_volatility": None if qqq.get("volatility_rank") is None else qqq["volatility_rank"] >= 0.8}
