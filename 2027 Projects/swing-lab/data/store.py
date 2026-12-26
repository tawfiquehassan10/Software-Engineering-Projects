"""Local feature store: base bars in DuckDB, the eight timeframes in Parquet."""
import os
import time
from contextlib import contextmanager
from pathlib import Path

import duckdb
import pandas as pd

from . import DataError
from .quality import BASE_COLUMNS, rescale_factor
from .resample import BASE_OF, TIMEFRAMES, resample
from .sessions import utc

ROOT = Path(__file__).resolve().parent.parent / "storage"
SCHEMA = """
CREATE TABLE IF NOT EXISTS tickers (
    ticker TEXT PRIMARY KEY, name TEXT, exchange TEXT, kind TEXT, added_at TIMESTAMPTZ);
CREATE TABLE IF NOT EXISTS bars (
    ticker TEXT, base TEXT, ts TIMESTAMPTZ, end_ts TIMESTAMPTZ, available_at TIMESTAMPTZ,
    session TIMESTAMP, segment TEXT, open DOUBLE, high DOUBLE, low DOUBLE, close DOUBLE, volume DOUBLE,
    source TEXT, ingested_at TIMESTAMPTZ, PRIMARY KEY (ticker, base, ts));
CREATE TABLE IF NOT EXISTS actions (
    ticker TEXT, ex_date TIMESTAMP, kind TEXT, value DOUBLE, PRIMARY KEY (ticker, ex_date, kind));
CREATE TABLE IF NOT EXISTS ingests (
    ran_at TIMESTAMPTZ, ticker TEXT, base TEXT, source TEXT, added BIGINT, replaced BIGINT,
    rescaled DOUBLE, dropped TEXT);
CREATE TABLE IF NOT EXISTS grades (
    graded_at TIMESTAMPTZ, ticker TEXT, session DATE, rules TEXT, grade TEXT, score DOUBLE, confidence INTEGER,
    close DOUBLE, detail TEXT, PRIMARY KEY (ticker, graded_at));
"""


def _clean_times(df: pd.DataFrame) -> pd.DataFrame:
    for col in ("ts", "end_ts", "available_at", "bar_start", "bar_end"):
        if col in df:
            df[col] = utc(df[col])
    if "session" in df:
        df["session"] = df["session"].dt.as_unit("us")
    return df


class FeatureStore:
    def __init__(self, root=ROOT):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "swing.duckdb"
        with self.connect() as db:
            db.execute(SCHEMA)

    @contextmanager
    def connect(self):
        """A short connection in one transaction. DuckDB allows one process at a time, so wait briefly."""
        for attempt in range(40):
            try:
                db = duckdb.connect(str(self.path))
                break
            except duckdb.IOException:
                if attempt == 39:
                    raise DataError("The database is in use by another program. Close it and try again.") from None
                time.sleep(0.25)
        try:
            db.execute("SET TimeZone='UTC'")
            db.execute("BEGIN")
            yield db
            db.execute("COMMIT")
        finally:
            db.close()  # an unfinished transaction is rolled back

    # ---- writing -------------------------------------------------------------------------------

    def write_bars(self, ticker, base, fresh, source, now, dropped=None, rebuild=False) -> dict:
        """Insert or replace base bars. Splits are detected and applied to history in the same step."""
        fresh = fresh[BASE_COLUMNS].copy()
        with self.connect() as db:
            if rebuild:
                db.execute("DELETE FROM bars WHERE ticker=? AND base=?", [ticker, base])
            db.register("fresh", fresh)
            stored = _clean_times(db.execute(
                "SELECT b.ts, b.close FROM bars b JOIN fresh f USING (ts) WHERE b.ticker=? AND b.base=? "
                "AND b.segment='regular'", [ticker, base]).df())
            factor = rescale_factor(stored, fresh)
            if factor != 1.0:
                db.execute("UPDATE bars SET open=open/$f, high=high/$f, low=low/$f, close=close/$f, "
                           "volume=volume*$f WHERE ticker=$t AND base=$b", {"f": factor, "t": ticker, "b": base})
            before = db.execute("SELECT count(*) FROM bars WHERE ticker=? AND base=?", [ticker, base]).fetchone()[0]
            db.execute(
                f"INSERT INTO bars BY NAME SELECT ? AS ticker, ? AS base, {', '.join(BASE_COLUMNS)}, "
                "? AS source, ?::TIMESTAMPTZ AS ingested_at FROM fresh ON CONFLICT DO UPDATE SET "
                "open=excluded.open, high=excluded.high, low=excluded.low, close=excluded.close, "
                "volume=excluded.volume, source=excluded.source, ingested_at=excluded.ingested_at",
                [ticker, base, source, now])
            after = db.execute("SELECT count(*) FROM bars WHERE ticker=? AND base=?", [ticker, base]).fetchone()[0]
            result = {"added": after - before, "replaced": len(fresh) - (after - before), "rescaled": factor}
            db.execute("INSERT INTO ingests VALUES (?::TIMESTAMPTZ,?,?,?,?,?,?,?)", [
                now, ticker, base, source, result["added"], result["replaced"], factor,
                "; ".join(f"{k}: {v}" for k, v in (dropped or {}).items())])
        return result

    def save_ticker(self, info, now):
        with self.connect() as db:
            db.execute("INSERT INTO tickers VALUES (?,?,?,?,?::TIMESTAMPTZ) ON CONFLICT DO UPDATE SET "
                       "name=excluded.name, exchange=excluded.exchange, kind=excluded.kind",
                       [info["ticker"], info["name"], info["exchange"], info["kind"], now])

    def write_actions(self, ticker, actions):
        if len(actions):
            with self.connect() as db:
                db.register("fresh", actions)
                db.execute("INSERT INTO actions SELECT ?, ex_date, kind, value FROM fresh "
                           "ON CONFLICT DO UPDATE SET value=excluded.value", [ticker])

    def save_grade(self, g, detail, now=None):
        """Add a grade to the track record. Saved grades are never changed."""
        now = now if now is not None else pd.Timestamp.now(tz="UTC")
        with self.connect() as db:
            db.execute("INSERT INTO grades VALUES (?::TIMESTAMPTZ,?,?::DATE,?,?,?,?,?,?)", [
                now, g["ticker"], g["session"], g["rules"], g["grade"], g["score"], g["confidence"], g["close"], detail])

    def grades(self) -> pd.DataFrame:
        with self.connect() as db:
            return db.execute("SELECT * FROM grades ORDER BY graded_at").df()

    def build_timeframes(self, ticker, now) -> dict:
        """Rebuild all eight Parquet files. Each is swapped in whole, so readers never see half a file."""
        bases = {base: self.base_bars(ticker, base) for base in set(BASE_OF.values())}
        counts = {}
        for tf in TIMEFRAMES:
            bars = resample(bases[BASE_OF[tf]], tf, now)
            path = self._parquet(ticker, tf)
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix(f".{os.getpid()}.tmp")
            bars.to_parquet(temp, index=False)
            os.replace(temp, path)
            counts[tf] = len(bars)
        return counts

    # ---- reading -------------------------------------------------------------------------------

    def _parquet(self, ticker, tf) -> Path:
        # The suffix matters: Windows cannot create files for tickers such as CON or PRN alone.
        return self.root / "bars" / tf / f"{ticker}_bars.parquet"

    def tickers(self) -> pd.DataFrame:
        with self.connect() as db:
            return db.execute("SELECT * FROM tickers ORDER BY ticker").df()

    def base_bars(self, ticker, base, as_of=None) -> pd.DataFrame:
        sql = f"SELECT {', '.join(BASE_COLUMNS)}, source FROM bars WHERE ticker=? AND base=?"
        args = [ticker, base]
        if as_of is not None:
            sql, args = sql + " AND available_at <= ?::TIMESTAMPTZ", args + [pd.Timestamp(as_of).isoformat()]
        with self.connect() as db:
            return _clean_times(db.execute(sql + " ORDER BY ts", args).df())

    def load(self, ticker, tf, as_of=None, include_forming=False) -> pd.DataFrame:
        """Bars known at `as_of` (default: now). A forming bar is rebuilt from what was known then."""
        as_of = utc(pd.Series([as_of if as_of is not None else pd.Timestamp.now(tz="UTC")])).iloc[0]
        if tf not in BASE_OF:
            raise DataError(f"Unknown timeframe {tf}. Choose from {', '.join(TIMEFRAMES)}.")
        if include_forming:
            return resample(self.base_bars(ticker, BASE_OF[tf], as_of), tf, as_of, include_forming=True)
        path = self._parquet(ticker, tf)
        if not path.exists():
            raise DataError(f"{ticker} is not in the store yet. Feed it first.")
        bars = _clean_times(pd.read_parquet(path))
        return bars[bars["available_at"] <= as_of].reset_index(drop=True)
