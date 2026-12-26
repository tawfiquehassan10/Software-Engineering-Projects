"""Command line: python -m grading NVDA [AMD ...] [--brief] [--offline] [--as-of 2025-04-10]"""
import argparse
import json
import sys
from dataclasses import asdict, is_dataclass

import pandas as pd

from data import DataError
from data.feeder import Feeder, normalise
from data.sessions import NY
from features.evidence import BENCHMARKS, gather
from features.regime import WEIGHTS
from research.catalysts import research

from .grade import grade
from .report import latest_note, render


def as_json(e, r, g) -> str:
    """Everything behind a grade, so it can be checked later."""
    evidence = {k: v for k, v in e.items() if k != "days"}
    return json.dumps({"evidence": evidence, "research": r, "result": g},
                      default=lambda x: asdict(x) if is_dataclass(x) else str(x))


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="python -m grading", description="Swing setup grades. Research only, not advice.")
    parser.add_argument("tickers", nargs="+")
    parser.add_argument("--brief", action="store_true", help="one line per ticker, best first")
    parser.add_argument("--offline", action="store_true", help="use stored prices and skip catalysts")
    parser.add_argument("--as-of", help="technical grade as it stood at the end of this date")
    args = parser.parse_args()
    try:
        as_of = pd.Timestamp(args.as_of + " 23:59", tz=NY) if args.as_of else None
    except ValueError:
        parser.error("--as-of must be a date such as 2026-06-30")
    live = not args.offline and as_of is None
    feeder = Feeder.from_env()
    store, failed, rows = feeder.store, 0, []
    names = []
    for text in args.tickers:
        try:
            names.append(normalise(text))
        except DataError as error:
            failed = 1
            print(error)
    if live and names:
        for t in dict.fromkeys([*names, *BENCHMARKS, *WEIGHTS]):
            report = feeder.feed(t)
            if report.error:
                print(f"{t}: could not refresh. {report.error}")
    for ticker in dict.fromkeys(names):
        try:
            e = gather(store, ticker, as_of)
            r = research(store, ticker) if live else None
            g = grade(e, r)
            if live and g["score"] is not None:
                store.save_grade(g, as_json(e, r, g))
            rows.append((g, e))
            if not args.brief:
                print("\n" + "=" * 110 + "\n" + render(e, r, g))
                note = latest_note(store.base_bars(ticker, "1h"), e, g["setup"]) if live else None
                if note:
                    print("\n" + note)
        except DataError as error:
            failed = 1
            print(f"{ticker}: {error}")
    if args.brief:
        for g, e in sorted(rows, key=lambda x: -(x[0]["score"] if x[0]["score"] is not None else -999)):
            s = g["setup"]
            ratio = f"1:{s.risk_reward:.1f}" if s else "none"
            score = "" if g["score"] is None else f"{g['score']:+.0f}"
            print(f"{g['ticker']:<6} {g['grade']:<12} score {score:>4}  confidence {g['confidence'] or '-'}/10  "
                  f"close {e['close']:>9,.2f}  risk-to-reward {ratio:<6} {g['limits'][0] if g['limits'] else ''}")
    return failed


if __name__ == "__main__":
    sys.exit(main())
