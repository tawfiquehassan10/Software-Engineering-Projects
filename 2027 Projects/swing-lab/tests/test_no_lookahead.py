"""The core promise: a bar known at time t is built only from what existed at time t."""
import numpy as np
import pandas as pd
import pytest

from data.resample import BASE_OF, TIMEFRAMES, align, resample
from data.sessions import NY, sessions

FAR = pd.Timestamp("2026-06-30", tz="UTC")
TICK = pd.Timedelta(microseconds=1)
VALUES = ["open", "high", "low", "close", "volume"]


def moments(bars, n=14, seed=0):
    """Random times, plus the instants just before, at and after bars become available."""
    rng = np.random.default_rng(seed)
    low, high = bars["available_at"].iloc[0], bars["available_at"].iloc[-1]
    span = (high - low) / TICK
    random = [low + pd.Timedelta(microseconds=int(x)) for x in rng.uniform(0, span, n)]
    edges = bars["available_at"].iloc[rng.integers(0, len(bars), min(n, len(bars)))]
    return random + [e + d for e in edges for d in (-TICK, 0 * TICK, TICK)]


def known(bars, t):
    return bars[bars["available_at"] <= t].reset_index(drop=True)


def check_truncation(build, base, tf):
    full = build(base, tf, FAR)
    for t in moments(full):
        cut = build(base[base["available_at"] <= t], tf, t)
        pd.testing.assert_frame_equal(cut, known(full, t), check_dtype=False)


@pytest.mark.parametrize("tf", TIMEFRAMES)
def test_truncating_the_future_changes_nothing(tf, bases):
    check_truncation(resample, bases[BASE_OF[tf]], tf)


@pytest.mark.parametrize("tf", TIMEFRAMES)
def test_poisoning_the_future_changes_nothing(tf, bases):
    base = bases[BASE_OF[tf]]
    full = resample(base, tf, FAR)
    for t in moments(full, n=8, seed=1):
        poisoned = base.copy()
        poisoned.loc[poisoned["available_at"] > t, VALUES] = 1e9
        pd.testing.assert_frame_equal(known(resample(poisoned, tf, FAR), t), known(full, t))


@pytest.mark.parametrize("tf", TIMEFRAMES)
def test_no_bar_is_available_before_its_last_ingredient(tf, bases):
    base = bases[BASE_OF[tf]]
    bars = resample(base, tf, FAR)
    owner = pd.merge_asof(base[["ts", "available_at"]], bars[["bar_start", "available_at"]],
                          left_on="ts", right_on="bar_start", suffixes=("_base", "_bar"))
    assert (owner["available_at_base"] <= owner["available_at_bar"]).all()
    assert bars["available_at"].is_monotonic_increasing and bars["bar_start"].is_unique
    assert bars["volume"].sum() == pytest.approx(base["volume"].sum())  # nothing lost or counted twice


def bucket_by_hand(row, tf):
    """A slow, separately written rule for which bar a base row belongs to."""
    day = row.session
    if tf in ("6h", "12h"):
        local = row.ts.tz_convert(NY)
        minutes = local.hour * 60 + local.minute
        if tf == "12h":
            return (day, minutes >= 570)
        return (day, 0 if minutes < 570 else 1 if minutes < 930 else 2)
    if tf == "1mo":
        return (day.year, day.month)
    if tf == "6mo":
        return (day.year, day.month > 6)
    return SESSION_NUMBER[day] // int(tf[:-1])


SESSION_NUMBER = {d: i for i, d in enumerate(sessions()["session"])}


@pytest.mark.parametrize("tf", TIMEFRAMES)
def test_matches_a_rebuild_by_hand(tf, bases):
    groups = {}
    for row in bases[BASE_OF[tf]].itertuples():
        groups.setdefault(bucket_by_hand(row, tf), []).append(row)
    expected = [(g[0].open, max(r.high for r in g), min(r.low for r in g), g[-1].close, sum(r.volume for r in g))
                for g in groups.values()]
    bars = resample(bases[BASE_OF[tf]], tf, FAR)
    assert len(bars) == len(expected)
    np.testing.assert_allclose(bars[VALUES].to_numpy(), expected)


def stamped_at_open(base, tf, now):
    return known(resample(base, tf, FAR).assign(available_at=lambda b: b["bar_start"]), now)


def forming_bar_shown_as_final(base, tf, now):
    return resample(base, tf, now, include_forming=True).assign(is_closed=True)


def scaled_by_whole_history(base, tf, now):
    bars = resample(base, tf, now)
    return bars.assign(close=bars["close"] / bars["close"].mean())


@pytest.mark.parametrize("leaky", [stamped_at_open, forming_bar_shown_as_final, scaled_by_whole_history])
@pytest.mark.parametrize("tf", TIMEFRAMES)
def test_the_tests_catch_real_leaks(tf, leaky, bases):
    """Three classic mistakes. Each must fail the truncation check."""
    if tf == "1d" and leaky is forming_bar_shown_as_final:
        # Unfinished daily rows are never available, so a forming daily bar cannot exist.
        during = pd.Timestamp("2025-03-12 18:00", tz="UTC")
        assert resample(bases["1d"], "1d", during, include_forming=True)["is_closed"].all()
        return
    with pytest.raises(AssertionError):
        check_truncation(leaky, bases[BASE_OF[tf]], tf)


@pytest.mark.parametrize("tf", TIMEFRAMES)
def test_align_never_returns_a_future_bar(tf, bases):
    bars = resample(bases[BASE_OF[tf]], tf, FAR)
    joined = align(moments(bars, n=40, seed=3), bars).dropna(subset=["available_at"])
    assert len(joined) and (joined["available_at"] <= joined["decision_time"]).all()
    for row in joined.itertuples():
        assert row.available_at == known(bars, row.decision_time)["available_at"].iloc[-1]
