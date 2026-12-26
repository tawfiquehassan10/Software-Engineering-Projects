import numpy as np
import pandas as pd
import pytest

from data import DataError
from data.quality import conform
from data.store import FeatureStore
from tests.conftest import make_base, ts

NOW = ts("2025-06-30 20:30")
VALUES = ["open", "high", "low", "close", "volume"]


@pytest.fixture
def store(tmp_path):
    return FeatureStore(tmp_path)


def write(store, bars, now=NOW, base="1d", source="fake", ticker="AMD"):
    return store.write_bars(ticker, base, bars, source, now)


def test_feeding_twice_adds_nothing(store):
    bars = make_base("1d", "2025-01-02", "2025-06-30")
    assert write(store, bars)["added"] == len(bars)
    assert write(store, bars) == {"added": 0, "replaced": len(bars), "rescaled": 1.0}
    assert len(store.base_bars("AMD", "1d")) == len(bars)


def test_overlapping_update_only_adds_the_new_part(store):
    bars = make_base("1d", "2025-01-02", "2025-06-30")
    write(store, bars.iloc[:100])
    assert write(store, bars.iloc[90:])["added"] == len(bars) - 100
    pd.testing.assert_frame_equal(store.base_bars("AMD", "1d")[["ts", *VALUES]], bars[["ts", *VALUES]])


def test_split_rescales_history(store):
    adjusted = make_base("1d", "2025-01-02", "2025-06-30")
    before = adjusted.copy()
    before[VALUES[:4]] *= 10
    before["volume"] /= 10
    write(store, before.iloc[:100])
    assert write(store, adjusted.iloc[90:])["rescaled"] == pytest.approx(10)
    np.testing.assert_allclose(store.base_bars("AMD", "1d")[VALUES], adjusted[VALUES])


def test_uneven_disagreement_is_refused_and_leaves_data_untouched(store):
    bars = make_base("1d", "2025-01-02", "2025-06-30")
    write(store, bars)
    odd = bars.iloc[-20:].copy()
    odd.iloc[::2, odd.columns.get_indexer(VALUES[:4])] *= 3
    with pytest.raises(DataError, match="--rebuild"):
        write(store, odd)
    np.testing.assert_allclose(store.base_bars("AMD", "1d")[VALUES], bars[VALUES])


def test_reading_in_the_past_hides_later_bars_and_rebuilds_the_forming_one(store):
    bars = make_base("1d", "2025-01-02", "2025-06-30")
    write(store, bars)
    write(store, make_base("1h", "2025-05-01", "2025-06-30"), base="1h")
    store.build_timeframes("AMD", NOW)
    then = ts("2025-03-12 18:00")
    assert (store.load("AMD", "1mo", as_of=then)["available_at"] <= then).all()
    forming = store.load("AMD", "1mo", as_of=then, include_forming=True).iloc[-1]
    march = bars[(bars["session"] >= "2025-03-01") & (bars["session"] <= "2025-03-12")]
    assert forming["high"] == march["high"].max() and forming["close"] == march["close"].iloc[-1]


def test_reserved_windows_names_can_be_stored(store):
    for ticker in ("CON", "PRN"):
        write(store, make_base("1d", "2025-01-02", "2025-06-30"), ticker=ticker)
        write(store, make_base("1h", "2025-06-02", "2025-06-30"), base="1h", ticker=ticker)
        store.build_timeframes(ticker, NOW)
        assert len(store.load(ticker, "1d", as_of=NOW))


def raw(rows):
    return pd.DataFrame(rows, columns=["ts", *VALUES])


def test_cleaning_rejects_what_it_should():
    bars, dropped = conform(raw([
        (ts("2025-06-10 09:30"), 100, 101, 99, 100, 5),
        (ts("2025-06-10 10:30"), 100, 101, 99, np.nan, 5),
        (ts("2025-06-10 11:30"), 100, 90, 80, 100, 5),
        (ts("2025-06-10 11:47"), 100, 101, 99, 100, 5),
        (ts("2025-06-10 12:30"), 100, 101, 99, 100, 5),
    ]), "1h", ts("2025-06-10 13:00"))
    assert len(bars) == 1 and sum(dropped.values()) == 4 and "still forming" in dropped


def test_after_hours_quotes_lose_wicks_and_unadjusted_prices():
    bars, dropped = conform(raw([
        (ts("2025-06-10 15:30"), 100, 101, 99, 100, 5),
        (ts("2025-06-10 16:00"), 100, 900, 1, 103, 0),
        (ts("2025-06-10 17:00"), 1000, 1010, 990, 1000, 0),
    ]), "1h", NOW)
    assert bars["high"].tolist() == [101, 103] and bars["low"].tolist() == [99, 100]
    assert dropped == {"unreliable after-hours price": 1}


def after_hours(rows):
    regular = (ts("2025-06-10 15:30"), 100, 101, 99, 100, 5)
    return conform(raw([regular] + [(ts(f"2025-06-10 {c}"), o, max(o, x), min(o, x), x, 0) for c, o, x in rows]), "1h", NOW)[0]


def test_one_hour_false_quote_never_gets_in():
    for rows in ([("16:00", 100, 71), ("17:00", 100, 101)], [("16:00", 100, 101), ("17:00", 101, 86), ("18:00", 86, 101)]):
        bars = after_hours(rows)
        assert bars[["open", "close", "low"]].min().min() >= 99


def test_real_after_hours_move_is_accepted_an_hour_later():
    bars = after_hours([("16:00", 100, 115), ("17:00", 115, 113), ("18:00", 113, 112)])
    assert bars["close"].tolist() == [100, 100, 113, 112]


def test_cleaning_does_not_look_ahead():
    rows = make_base("1h", "2025-05-01", "2025-06-10", seed=4)
    extended = rows["segment"] != "regular"
    rows.loc[extended, "volume"] = 0
    rows.loc[rows.index[extended][::7], "close"] *= 0.8
    full, _ = conform(rows, "1h", NOW)
    for when in rows["available_at"].iloc[40::37]:
        cut, _ = conform(rows[rows["available_at"] <= when], "1h", when)
        pd.testing.assert_frame_equal(cut, full[full["available_at"] <= when].reset_index(drop=True))
