"""Alpaca market data: hourly history back to 2016 with real after-hours volume."""
import pandas as pd
import requests

from .. import DataError
from ..sessions import NY, hourly_grid, utc

URL = "https://data.alpaca.markets/v2/stocks/{}/bars"
FIRST_DAY = "2016-01-01T00:00:00Z"
FREE_PLAN_DELAY = pd.Timedelta(minutes=16)  # the free plan withholds the latest 15 minutes


class Alpaca:
    name = "alpaca"

    def __init__(self, key, secret, get=requests.get):
        self._headers = {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}
        self._get = get

    def bars(self, ticker, base, start, now):
        # Half hours, because Alpaca's own hours start on the hour and would straddle the 09:30 open.
        params = {"timeframe": "1Day" if base == "1d" else "30Min", "adjustment": "split", "feed": "sip",
                  "limit": 10000, "start": start.isoformat() if start is not None else FIRST_DAY,
                  "end": (pd.Timestamp(now) - FREE_PLAN_DELAY).isoformat()}
        rows = []
        while True:
            try:
                reply = self._get(URL.format(ticker.replace("-", ".")), headers=self._headers, params=params, timeout=30)
            except requests.RequestException as error:
                raise DataError(f"Could not reach Alpaca: {type(error).__name__}") from error
            if reply.status_code != 200:
                raise DataError(f"Alpaca refused the request for {ticker} (status {reply.status_code}).")
            body = reply.json()
            rows += body.get("bars") or []
            if not body.get("next_page_token"):
                break
            params["page_token"] = body["next_page_token"]
        if not rows:
            raise DataError(f"Alpaca returned no {base} data for {ticker}.")
        raw = pd.DataFrame(rows).rename(columns={"t": "ts", "o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})
        raw["ts"] = utc(raw["ts"])
        raw = raw[["ts", "open", "high", "low", "close", "volume"]].sort_values("ts", ignore_index=True)
        return (raw if base == "1d" else to_hours(raw, now)), None


def to_hours(half_hours: pd.DataFrame, now) -> pd.DataFrame:
    """Combine half hours into the platform's hourly grid. Hours not finished by `now` are left out."""
    days = half_hours["ts"].dt.tz_convert(NY).dt.tz_localize(None).dt.normalize()
    grid = hourly_grid(days.min(), days.max()).rename(columns={"ts": "hour"})
    # The feed lags, so an hour is complete only once its last half hour could have been served.
    grid = grid[grid["end_ts"] <= utc(pd.Series([pd.Timestamp(now) - FREE_PLAN_DELAY])).iloc[0]]
    if grid.empty:
        return half_hours.iloc[0:0]
    joined = pd.merge_asof(half_hours, grid[["hour", "end_ts"]], left_on="ts", right_on="hour")
    joined = joined[joined["ts"] < joined["end_ts"]]
    return joined.groupby("hour", as_index=False).agg(
        open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"),
        volume=("volume", "sum")).rename(columns={"hour": "ts"})
