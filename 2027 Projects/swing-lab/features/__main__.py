"""Command line: python -m features NVDA [AMD ...] [--as-of 2026-06-30]"""
import argparse
import sys

import pandas as pd

from data import DataError
from data.feeder import normalise
from data.store import FeatureStore

from .evidence import VIEWS, gather


def money(x):
    return "missing" if x is None else f"${x:,.2f}"


def show(e):
    print(f"\n{e['ticker']}  {money(e['close'])} at the close of {e['session']}  (a normal day's range: {money(e['atr'])})")
    print("Trend")
    for tf, role in VIEWS.items():
        t = e["trend"][tf]
        print(f"  {tf:<3} {role:<15} " + ("missing" if t is None else f"{t['label']}, swings {t['structure']}"))
    a = e["trend"]["1d"]["averages"]
    print(f"  21 EMA {money(a['ema21'])}, 50 SMA {money(a['sma50'])}, 200 SMA {money(a['sma200'])}")
    print("Patterns (daily)")
    for p in e["patterns"]:
        confirmed = {True: ", on strong volume", False: ", without strong volume", None: ""}[p.volume_confirmed]
        print(f"  {p.name}, {p.stage}{confirmed}. Fit {p.fit}/100, since {e['days'][p.start].date()}")
        if p.direction == "neutral":
            print(f"    ceiling {money(p.trigger)}, floor {money(p.invalidation)}")
        else:
            print(f"    {p.direction}: trigger {money(p.trigger)}, wrong past {money(p.invalidation)}, measured move {money(p.target)}")
    if not e["patterns"]:
        print("  No clear pattern")
    lv = e["levels"]
    print("Key levels")
    for name in ("resistance", "support"):
        print(f"  {name}: " + (", ".join(f"{money(x.price)} ({x.touches}x)" for x in lv[name]) or "none found"))
    if lv["at"]:
        print(f"  price is sitting at {money(lv['at'].price)} ({lv['at'].touches}x)")
    print(f"  52-week high {money(lv['high_52w'])}, low {money(lv['low_52w'])}")
    m, v = e["momentum"], e["volume"]
    print("Momentum and volume")
    if m["rsi"] is not None:
        print(f"  RSI {m['rsi']:.0f} ({m['rsi_state']}), divergence: {m['divergence'] or 'none'}")
    if m["macd"]:
        print(f"  MACD {m['macd']}, crossed {m['macd_cross_bars_ago']} sessions ago")
    if v["state"]:
        ratio = "no down days" if v["up_down_ratio"] is None else f"{v['up_down_ratio']:.2f}"
        print(f"  Volume: {v['state']} (up/down {ratio}; {v['accumulation_days']} accumulation, "
              f"{v['distribution_days']} distribution days in 25), today {v['relative_volume']:.1f}x normal")
    for name, r in e["relative_strength"].items():
        print(f"  Against {name}: " + ", ".join(f"{k} " + ("missing" if x is None else f"{x:+.1f} points") for k, x in r.items()))
    r = e["regime"]
    parts = ", ".join(f"{t} {'missing' if p is None else p['state']}" for t, p in r["parts"].items())
    print(f"Market regime: {r['label'] or 'missing'} ({parts})" + (", unusually volatile" if r["high_volatility"] else ""))
    for note in e["missing"]:
        print(f"Missing: {note}")


def main():
    parser = argparse.ArgumentParser(prog="python -m features", description="Chart evidence. Research only, not advice.")
    parser.add_argument("tickers", nargs="+")
    parser.add_argument("--as-of", help="show what was known at the end of this date")
    args = parser.parse_args()
    failed = 0
    try:
        as_of = pd.Timestamp(args.as_of + " 23:59", tz="America/New_York") if args.as_of else None
    except ValueError:
        parser.error("--as-of must be a date such as 2026-06-30")
    store = FeatureStore()
    for text in args.tickers:
        try:
            show(gather(store, normalise(text), as_of))
        except DataError as error:
            failed = 1
            print(f"\n{text.upper()}: {error}")
    return failed


if __name__ == "__main__":
    sys.exit(main())
