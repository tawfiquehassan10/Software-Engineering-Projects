"""The ticker feeder: check a ticker, fetch what is missing, store it, rebuild its timeframes."""
import os
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import pandas as pd
from dotenv import load_dotenv

from . import DataError
from .quality import conform
from .sessions import GRIDS, sessions
from .sources.alpaca import Alpaca
from .sources.yahoo import Yahoo
from .store import FeatureStore

OVERLAP = {"1d": pd.Timedelta(days=20), "1h": pd.Timedelta(days=10)}  # refetched to catch splits and corrections
TICKER = re.compile(r"[A-Z]{1,5}(-[A-Z]{1,2})?")


@dataclass
class Report:
    ticker: str
    name: str = ""
    added: dict = field(default_factory=dict)
    replaced: dict = field(default_factory=dict)
    source: dict = field(default_factory=dict)
    dropped: dict = field(default_factory=dict)
    timeframes: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)
    error: str = ""


def normalise(text: str) -> str:
    ticker = text.strip().upper().replace(".", "-").replace("/", "-")
    if not TICKER.fullmatch(ticker):
        raise DataError(f"'{text.strip()}' does not look like a US ticker.")
    return ticker


class Feeder:
    def __init__(self, store: FeatureStore, yahoo=None, alpaca=None):
        self.store = store
        self.yahoo = yahoo or Yahoo()
        self.alpaca = alpaca

    @classmethod
    def from_env(cls, store=None):
        load_dotenv()
        key, secret = os.getenv("ALPACA_API_KEY"), os.getenv("ALPACA_API_SECRET")
        return cls(store or FeatureStore(), alpaca=Alpaca(key, secret) if key and secret else None)

    def _sources(self, base):
        # Yahoo's daily history goes back decades and Alpaca's to 2016. For hourly bars Alpaca is better.
        order = [self.yahoo, self.alpaca] if base == "1d" else [self.alpaca, self.yahoo]
        return [s for s in order if s is not None]

    def _start(self, stored, base, source):
        if stored.empty:
            return None
        if base == "1h" and source.name == "alpaca" and (stored["source"] != "alpaca").any():
            return None  # upgrade everything that came from Yahoo
        return stored["ts"].max() - OVERLAP[base]

    def _fetch(self, ticker, base, now, rebuild):
        stored = self.store.base_bars(ticker, base)
        notes = []
        for source in self._sources(base):
            try:
                start = None if rebuild else self._start(stored, base, source)
                raw, actions = source.bars(ticker, base, start, now)
                bars, dropped = conform(raw, base, now)
                return source.name, bars, dropped, actions, notes
            except DataError as error:
                notes.append(str(error))
        raise DataError(" ".join(notes))

    def feed(self, text, now=None, rebuild=False) -> Report:
        """Add a ticker or bring it up to date. Safe to repeat."""
        now = pd.Timestamp(now) if now is not None else pd.Timestamp.now(tz="UTC")
        report = Report(ticker=text.strip().upper())
        try:
            ticker = report.ticker = normalise(text)
            known = self.store.tickers().set_index("ticker")
            info = None if ticker in known.index else self.yahoo.describe(ticker)
            report.name = info["name"] if info else known.loc[ticker, "name"]
            with ThreadPoolExecutor(2) as pool:  # download both series before writing either
                jobs = {base: pool.submit(self._fetch, ticker, base, now, rebuild) for base in GRIDS}
                fetched = {base: job.result() for base, job in jobs.items()}
            for base, (source, bars, dropped, actions, notes) in fetched.items():
                result = self.store.write_bars(ticker, base, bars, source, now, dropped, rebuild)
                report.added[base], report.replaced[base] = result["added"], result["replaced"]
                report.source[base], report.dropped[base] = source, dropped
                report.notes += notes
                if result["rescaled"] != 1.0:
                    report.notes.append(f"{base}: split or spin-off found, history rescaled by {result['rescaled']:.4g}.")
                if actions is not None:
                    self.store.write_actions(ticker, actions)
            report.timeframes = self.store.build_timeframes(ticker, now)
            if info:
                self.store.save_ticker(info, now)
        except DataError as error:
            report.error = str(error)
        return report

    def update_all(self, now=None) -> list[Report]:
        return [self.feed(t, now) for t in self.store.tickers()["ticker"]]


def health(store: FeatureStore, now=None) -> pd.DataFrame:
    """How complete each ticker is, measured against the exchange calendar."""
    now = pd.Timestamp(now) if now is not None else pd.Timestamp.now(tz="UTC")
    s = sessions()
    done = s[s["close"] + pd.Timedelta(minutes=15) <= now]["session"]
    rows = []
    for ticker in store.tickers()["ticker"]:
        daily, hourly = store.base_bars(ticker, "1d"), store.base_bars(ticker, "1h")
        row = {"ticker": ticker, "daily_from": daily["session"].min().date(), "daily_bars": len(daily),
               "missing_days": int((done >= daily["session"].min()).sum() - len(daily)),
               "days_behind": int((done > daily["session"].max()).sum())}
        if len(hourly):
            regular = hourly[hourly["segment"] == "regular"]
            grid = GRIDS["1h"](regular["session"].min(), regular["session"].max())
            expected = grid[(grid["segment"] == "regular") & (grid["ts"] >= regular["ts"].min()) & (grid["available_at"] <= now)]
            last = regular.groupby("session")["close"].last().rename("hourly_close")
            both = daily.set_index("session").join(last, how="inner")
            gap = (both["hourly_close"] / both["close"] - 1).abs()
            row |= {"hourly_from": hourly["session"].min().date(), "hourly_bars": len(hourly),
                    "missing_hours": len(expected) - len(regular), "close_mismatch_days": int((gap > 0.01).sum())}
        rows.append(row)
    return pd.DataFrame(rows)
