"""Indicators against slow hand versions, lookahead checks, and the evidence report."""
import dataclasses

import numpy as np
import pandas as pd
import pytest

import features.chart as chart_module
from data.store import FeatureStore
from features.chart import Chart, Swing
from features.evidence import gather
from features.levels import cluster, key_levels
from features.momentum import momentum, relative_strength, volume
from features.patterns import patterns
from features.regime import combine, index_states, regime
from features.trend import trend
from tests.conftest import make_base, ts
from tests.shapes import bars_from_close, path, random_walk


def everything(chart, i):
    return repr((trend(chart, i), key_levels(chart, i), momentum(chart, i), volume(chart, i), patterns(chart, i),
                 chart.swings_at(i)))


@pytest.mark.parametrize("seed", range(4))
def test_nothing_changes_when_the_future_is_cut_off_or_poisoned(seed):
    bars = random_walk(seed=seed)
    full = Chart(bars)
    poisoned = bars.copy()
    for i in np.random.default_rng(seed).integers(60, len(bars) - 1, 45):
        assert everything(full, i) == everything(Chart(bars.iloc[:i + 1]), i)
    cut = 600
    poisoned.loc[cut + 1:, ["open", "high", "low", "close", "volume"]] *= 50
    assert everything(full, cut) == everything(Chart(poisoned), cut)


def test_the_check_catches_the_classic_swing_leak(monkeypatch):
    """Using a swing point on the day it happened, before anything confirmed it."""
    original = Chart._find_swings
    monkeypatch.setattr(chart_module.Chart, "_find_swings",
                        lambda self: [dataclasses.replace(s, known=s.bar) for s in original(self)])
    with pytest.raises(AssertionError):
        test_nothing_changes_when_the_future_is_cut_off_or_poisoned(0)


def test_swings_alternate_and_are_confirmed_later():
    c = Chart(random_walk(seed=9))
    assert len(c.swings) > 20
    for a, b in zip(c.swings, c.swings[1:]):
        assert a.kind != b.kind and a.bar <= b.bar and a.known < b.known
    for s in c.swings:
        assert s.bar <= s.known
        assert s.price == (c.high if s.kind == "high" else c.low)[s.bar]


def test_a_stock_split_changes_no_conclusion():
    bars = random_walk(seed=5)
    split = bars.assign(**{k: bars[k] / 8 for k in ("open", "high", "low", "close")}, volume=bars["volume"] * 8)
    a, b = Chart(bars), Chart(split)
    for i in range(300, 900, 40):
        assert trend(a, i)["checks"] == trend(b, i)["checks"]
        assert [(p.name, p.stage, p.fit) for p in patterns(a, i)] == [(p.name, p.stage, p.fit) for p in patterns(b, i)]
        assert volume(a, i)["state"] == volume(b, i)["state"]


def test_indicators_match_slow_versions():
    c = Chart(random_walk(n=300, seed=3))
    change = np.diff(c.close)
    gain, loss = max(change[0], 0), max(-change[0], 0)
    tr = c.high[0] - c.low[0]
    ema = c.close[0]
    for k in range(1, 300):
        if k > 1:
            gain, loss = gain + (max(change[k - 1], 0) - gain) / 14, loss + (max(-change[k - 1], 0) - loss) / 14
        tr += (max(c.high[k], c.close[k - 1]) - min(c.low[k], c.close[k - 1]) - tr) / 14
        ema += (c.close[k] - ema) * 2 / 22
    assert c.rsi[-1] == pytest.approx(100 * gain / (gain + loss))
    assert c.atr[-1] == pytest.approx(tr)
    assert c.ema21[-1] == pytest.approx(ema)
    assert c.sma200[-1] == pytest.approx(c.close[-200:].mean())


def test_trend_labels_and_missing_history():
    up, down = Chart(bars_from_close(path(100, (200, 200)))), Chart(bars_from_close(path(100, (200, 50))))
    assert trend(up, len(up) - 1)["label"] == "Up" and trend(down, len(down) - 1)["label"] == "Down"
    young = trend(up, 100)
    assert young["averages"]["sma200"] is None and young["checks"]["price above 200 SMA"] is None
    assert trend(up, 10)["label"] == "Unknown"


def test_levels_count_touches():
    swings = [Swing("low", b, p, b + 3) for b, p in ((10, 99.8), (30, 100.2), (50, 100.0), (70, 110.0))]
    levels = cluster(swings, 1.0)
    assert [(round(x.price, 1), x.touches, x.last_bar) for x in levels] == [(100.0, 3, 50), (110.0, 1, 70)]
    c = Chart(random_walk(seed=2))
    found = key_levels(c, 800)
    assert all(x.price < c.close[800] for x in found["support"])
    assert all(x.price > c.close[800] for x in found["resistance"])


def test_volume_state_follows_heavy_days():
    close = 100 + np.arange(200) * 0.1 + np.where(np.arange(200) % 2, 1.0, 0.0)
    rising = np.r_[False, np.diff(close) > 0]
    for heavy, state in ((rising, "accumulation"), (~rising, "distribution")):
        c = Chart(bars_from_close(close, np.where(heavy, 3e6, 1e6)))
        assert volume(c, 199)["state"] == state


def test_bullish_divergence():
    c = Chart(bars_from_close(path(100, (4, 80), (10, 90), (25, 78), (4, 83))))
    assert momentum(c, len(c) - 1)["divergence"] == "bullish"


def test_relative_strength_by_hand_and_when_dates_do_not_match():
    a, b = Chart(random_walk(seed=1)), Chart(random_walk(seed=2))
    got = relative_strength(a, 899, b)["21d"]
    assert got == pytest.approx(100 * (a.close[899] / a.close[878] - b.close[899] / b.close[878]))
    late = Chart(random_walk(seed=2).iloc[:-1])
    assert relative_strength(a, 899, late) == {"21d": None, "63d": None}


def test_regime_rules():
    c = Chart(bars_from_close(path(100, (250, 200), (120, 110), (5, 112))))
    states = index_states(c)["state"]
    assert states.iloc[0] is None and states.iloc[300] == "Bull" and states.iloc[-1] == "Bear"
    raw = Chart(random_walk(seed=7))
    full = index_states(raw)
    for i in (250, 400, 777):
        pd.testing.assert_series_equal(full.iloc[i], index_states(Chart(raw.bars.iloc[:i + 1])).iloc[i])
    assert combine({"QQQ": "Bull", "SMH": "Bear", "XLE": "Sideways"}) == "Sideways"
    assert combine({"QQQ": "Bear", "SMH": "Sideways", "XLE": "Sideways"}) == "Bear"
    assert combine({"SMH": "Bull"}) is None
    assert regime({}, pd.Timestamp("2025-01-02"))["label"] is None
    young = Chart(raw.bars.iloc[:150])  # too short for a 200-day average
    assert regime({"QQQ": young}, young.day.iloc[-1])["parts"]["QQQ"] is None


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    store = FeatureStore(tmp_path_factory.mktemp("features"))
    now = ts("2025-06-30 21:45")
    for seed, ticker in enumerate(("AMD", "QQQ", "XLK", "SMH")):
        store.write_bars(ticker, "1d", make_base("1d", "2023-01-03", "2025-06-30", seed), "fake", now)
        store.write_bars(ticker, "1h", make_base("1h", "2025-01-02", "2025-06-30", seed), "fake", now)
        store.build_timeframes(ticker, now)
    return store


def test_evidence_in_the_past_ignores_what_came_later(store, tmp_path):
    then = ts("2025-04-10 13:00")
    early = FeatureStore(tmp_path)
    for ticker in ("AMD", "QQQ", "XLK", "SMH"):
        for base in ("1d", "1h"):
            early.write_bars(ticker, base, store.base_bars(ticker, base, as_of=then), "fake", then)
        early.build_timeframes(ticker, then)
    a, b = gather(store, "AMD", then), gather(early, "AMD", then)
    assert str(a["session"]) == "2025-04-09" and a["sessions_behind"] == 0
    a.pop("days"), b.pop("days")
    assert repr(a) == repr(b)


def test_missing_and_stale_data_is_reported(store):
    e = gather(store, "AMD", ts("2025-07-03 20:00"))
    assert e["sessions_behind"] == 3 and "out of date" in e["missing"][0]
    assert e["regime"]["parts"]["XLE"] is None and any("XLE" in m for m in e["missing"])
