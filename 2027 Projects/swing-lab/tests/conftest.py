import numpy as np
import pandas as pd
import pytest

from data.sessions import GRIDS


def ts(text):
    return pd.Timestamp(text, tz="America/New_York").tz_convert("UTC").as_unit("us")


def make_base(base, first, last, seed=0, drop=0.0):
    """Random-walk bars on the real exchange calendar, optionally with rows missing."""
    df = GRIDS[base](pd.Timestamp(first), pd.Timestamp(last))
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(df))))
    open_ = close * np.exp(rng.normal(0, 0.004, len(df)))
    df["open"], df["close"] = open_, close
    df["high"] = np.maximum(open_, close) * (1 + rng.uniform(0, 0.01, len(df)))
    df["low"] = np.minimum(open_, close) * (1 - rng.uniform(0, 0.01, len(df)))
    df["volume"] = rng.integers(1, 10_000, len(df)).astype(float)
    return df[rng.random(len(df)) >= drop].reset_index(drop=True) if drop else df


@pytest.fixture(scope="session")
def bases():
    # Covers clock changes, half days, year ends and the 2025-01-09 day of mourning. Some rows are missing.
    return {"1h": make_base("1h", "2024-10-01", "2025-04-15", seed=1, drop=0.03),
            "1d": make_base("1d", "2019-11-01", "2025-04-15", seed=2, drop=0.01)}
