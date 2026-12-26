"""Command line: python -m data feed NVDA AMD | update [--watch 30] | health | show NVDA 6h"""
import argparse
import sys
import time

import pandas as pd

from . import DataError
from .feeder import Feeder, health, normalise
from .resample import TIMEFRAMES


def show_report(r):
    if r.error:
        print(f"{r.ticker}: FAILED. {r.error}")
        return
    print(f"{r.ticker} ({r.name})")
    for base in r.added:
        dropped = ", ".join(f"{n} {why}" for why, n in r.dropped[base].items()) or "none"
        print(f"  {base} from {r.source[base]}: {r.added[base]} added, {r.replaced[base]} refreshed; cleaned: {dropped}")
    print("  bars: " + ", ".join(f"{tf} {n}" for tf, n in r.timeframes.items()))
    for note in r.notes:
        print(f"  note: {note}")


def main():
    parser = argparse.ArgumentParser(prog="python -m data", description="Swing Lab data store")
    commands = parser.add_subparsers(dest="command", required=True)
    feed = commands.add_parser("feed", help="add tickers or bring them up to date")
    feed.add_argument("tickers", nargs="+")
    feed.add_argument("--rebuild", action="store_true", help="discard this ticker's stored bars and fetch again")
    update = commands.add_parser("update", help="refresh every stored ticker")
    update.add_argument("--watch", type=float, metavar="MINUTES", help="keep refreshing at this interval")
    commands.add_parser("health", help="check completeness")
    show = commands.add_parser("show", help="print the latest bars")
    show.add_argument("ticker")
    show.add_argument("timeframe", choices=TIMEFRAMES)
    args = parser.parse_args()
    pd.set_option("display.width", 200, "display.max_columns", 30)
    try:
        feeder = Feeder.from_env()
        if args.command == "feed":
            reports = [feeder.feed(t, rebuild=args.rebuild) for t in args.tickers]
        elif args.command == "update":
            while True:
                reports = feeder.update_all()
                if not args.watch:
                    break
                for r in reports:
                    show_report(r)
                time.sleep(max(1.0, args.watch) * 60)
        elif args.command == "health":
            print(health(feeder.store).to_string(index=False))
            return 0
        else:
            print(feeder.store.load(normalise(args.ticker), args.timeframe).tail(12).to_string(index=False))
            return 0
        for r in reports:
            show_report(r)
        return int(any(r.error for r in reports))
    except DataError as error:
        print(error)
        return 1
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
