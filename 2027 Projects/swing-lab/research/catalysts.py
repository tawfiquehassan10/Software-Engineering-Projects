"""Collect catalysts for one ticker and measure what happened around the last earnings."""
import pandas as pd

from data.sessions import NY, sessions

from .company import company_facts
from .macro import macro_events

NAMES = {"next_earnings": "next earnings date", "last_earnings": "last earnings result", "ratings": "analyst changes",
         "news": "headlines", "filings": "company filings"}


def trading_days_until(date, now) -> int:
    """Sessions from today up to and including `date`. 0 means today."""
    today = now.tz_convert(NY).tz_localize(None).normalize()
    s = sessions()["session"]
    return int(((s > today) & (s <= pd.Timestamp(date))).sum())


def earnings_reaction(last, daily, benchmark) -> float | None:
    """Move of the first session after the report, minus QQQ's, in percentage points."""
    if not last or not last["timing"]:
        return None
    moves = []
    for bars in (daily, benchmark):
        if bars is None or bars.empty:
            return None
        close = bars.set_index("session")["close"]
        day = pd.Timestamp(last["date"])
        after = close[close.index > day] if last["timing"] == "after close" else close[close.index >= day]
        before = close[close.index <= day] if last["timing"] == "after close" else close[close.index < day]
        if after.empty or before.empty:
            return None
        moves.append((after.index[0], 100 * (after.iloc[0] / before.iloc[-1] - 1)))
    return float(moves[0][1] - moves[1][1]) if moves[0][0] == moves[1][0] else None


def research(store, ticker, now=None, source=None, get=None) -> dict:
    """All catalysts as known now. There is no past version: old news was never recorded."""
    now = pd.Timestamp(now) if now is not None else pd.Timestamp.now(tz="UTC")
    known = store.tickers().set_index("ticker")
    kind, name = (known.loc[ticker, c] if ticker in known.index else d for c, d in (("kind", "Stock"), ("name", ticker)))
    facts = company_facts(ticker, name, kind, now, source)
    macro = macro_events(store.root / "cache" / "fomc.json", now, **({"get": get} if get else {}))
    out = {"fetched_at": now.isoformat(), "kind": kind, "name": name, **{k: facts.get(k) for k in NAMES}, "macro": macro["events"],
           "missing": [f"{NAMES[k]} (Yahoo gave nothing)" for k in facts if facts[k] is None] + macro["missing"]}
    if out["next_earnings"]:
        out["next_earnings"]["trading_days"] = trading_days_until(out["next_earnings"]["date"], now)
    for event in out["macro"]:
        event["trading_days"] = trading_days_until(event["date"], now)
    if out["last_earnings"]:
        out["last_earnings"]["reaction_vs_qqq"] = earnings_reaction(
            out["last_earnings"], store.base_bars(ticker, "1d"), store.base_bars("QQQ", "1d"))
        out["last_earnings"]["age_days"] = (now.tz_convert(NY).tz_localize(None) - pd.Timestamp(out["last_earnings"]["date"])).days
    return out
