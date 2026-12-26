"""Yahoo Finance: ticker checks, decades of daily bars, about three years of hourly bars."""
import logging

import pandas as pd
import yfinance as yf

from .. import DataError
from ..sessions import NY, utc

logging.getLogger("yfinance").setLevel(logging.CRITICAL)
US_EXCHANGES = {"NMS": "NASDAQ", "NGM": "NASDAQ", "NCM": "NASDAQ", "NYQ": "NYSE", "ASE": "NYSE American",
                "PCX": "NYSE Arca", "BTS": "Cboe BZX"}
HOURLY_DAYS = 729


class Yahoo:
    name = "yahoo"

    def describe(self, ticker) -> dict:
        """Confirm the ticker is a US-listed stock or ETF."""
        try:
            handle = yf.Ticker(ticker)
            recent = handle.history(period="1mo", interval="1d", auto_adjust=False)
            meta = handle.get_history_metadata() or {}
        except Exception as error:
            raise DataError(f"Could not check {ticker} with Yahoo: {error}") from error
        kind, exchange = meta.get("instrumentType"), meta.get("exchangeName")
        if recent.empty or not kind:
            raise DataError(f"{ticker} was not found, or has not traded in the last month.")
        if kind not in ("EQUITY", "ETF") or exchange not in US_EXCHANGES or meta.get("currency") != "USD":
            raise DataError(f"{ticker} is not a US-listed stock or ETF (it is {kind.lower()} on {exchange}).")
        return {"ticker": ticker, "name": meta.get("longName") or meta.get("shortName") or ticker,
                "exchange": US_EXCHANGES[exchange], "kind": "ETF" if kind == "ETF" else "Stock"}

    def bars(self, ticker, base, start, now):
        """Raw bars and corporate actions. Prices are split-adjusted, never dividend-adjusted."""
        options = {"interval": "1d"} if base == "1d" else {"interval": "60m", "prepost": True}
        oldest = pd.Timestamp(now) - pd.Timedelta(days=HOURLY_DAYS)
        if start is None or (base == "1h" and start < oldest):
            options["period"] = "max" if base == "1d" else "730d"
        else:
            options["start"] = start.tz_convert(NY).strftime("%Y-%m-%d")
        try:
            df = yf.Ticker(ticker).history(auto_adjust=False, actions=True, **options)
        except Exception as error:
            raise DataError(f"Yahoo failed for {ticker}: {error}") from error
        if df.empty:
            raise DataError(f"Yahoo returned no {base} data for {ticker}.")
        raw = pd.DataFrame({"ts": utc(df.index), **{c.lower(): df[c].to_numpy() for c in
                                                   ("Open", "High", "Low", "Close", "Volume")}})
        return raw, self._actions(df) if base == "1d" else None

    @staticmethod
    def _actions(df) -> pd.DataFrame:
        parts = []
        for column, kind in (("Dividends", "dividend"), ("Stock Splits", "split")):
            values = df.get(column)
            if values is not None and (values > 0).any():
                values = values[values > 0]
                dates = values.index.tz_convert(NY).tz_localize(None).normalize().as_unit("us")
                parts.append(pd.DataFrame({"ex_date": dates, "kind": kind, "value": values.to_numpy(float)}))
        return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["ex_date", "kind", "value"])
