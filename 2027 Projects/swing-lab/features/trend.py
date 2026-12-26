"""Primary trend from moving averages and the sequence of swing points."""
from .chart import Chart


def structure(chart: Chart, i: int) -> str:
    """Are the last two swing highs and lows rising, falling, or mixed?"""
    highs, lows = chart.swings_at(i, "high")[-2:], chart.swings_at(i, "low")[-2:]
    if len(highs) < 2 or len(lows) < 2:
        return "unknown"
    up = (highs[1].price > highs[0].price, lows[1].price > lows[0].price)
    if chart.close[i] < lows[1].price:       # the latest low has already given way
        return "falling" if not any(up) else "mixed"
    if chart.close[i] > highs[1].price:
        return "rising" if up[1] else "mixed"
    return "rising" if all(up) else "falling" if not any(up) else "mixed"


def trend(chart: Chart, i: int) -> dict:
    """Up, Down or Sideways, with each check that led there. Checks without enough history are None."""
    close, e21, s50, s200 = (float(a[i]) for a in (chart.close, chart.ema21, chart.sma50, chart.sma200))

    def above(a, b):
        return None if a != a or b != b else a > b  # NaN means not enough history

    shape = structure(chart, i)
    checks = {
        "price above 21 EMA": above(close, e21), "price above 50 SMA": above(close, s50),
        "price above 200 SMA": above(close, s200), "21 EMA above 50 SMA": above(e21, s50),
        "50 SMA above 200 SMA": above(s50, s200),
        "rising swing highs and lows": {"rising": True, "falling": False}.get(shape),
    }
    votes = [v for v in checks.values() if v is not None]
    share = sum(votes) / len(votes) if votes else None
    known_averages = [v is not None for v in list(checks.values())[:5]]
    if share is None or sum(known_averages) < 3:
        label = "Unknown"
    elif share >= 0.75 and shape != "falling":
        label = "Up"
    elif share <= 0.25 and shape != "rising":
        label = "Down"
    else:
        label = "Sideways"
    levels = {"ema21": e21, "sma50": s50, "sma200": s200}
    return {"label": label, "structure": shape, "checks": checks,
            "averages": {k: (v if v == v else None) for k, v in levels.items()}}
