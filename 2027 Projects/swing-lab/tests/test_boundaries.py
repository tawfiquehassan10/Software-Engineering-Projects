"""Hand-checked bar windows on ordinary and awkward days."""
import pandas as pd
import pytest

from data.resample import resample
from data.sessions import NY
from tests.conftest import make_base, ts


def windows(tf, first, last, base="1h"):
    bars = resample(make_base(base, first, last), tf, pd.Timestamp("2026-06-30", tz="UTC"))
    show = lambda c: bars[c].dt.tz_convert(NY).dt.strftime("%m-%d %H:%M").tolist()
    return list(zip(show("bar_start"), show("bar_end"), show("available_at"), bars["n_base"].tolist()))


def test_6h_normal_day():
    assert windows("6h", "2025-06-10", "2025-06-10") == [
        ("06-10 03:30", "06-10 09:30", "06-10 09:30", 6),
        ("06-10 09:30", "06-10 15:30", "06-10 15:30", 6),
        ("06-10 15:30", "06-10 21:30", "06-10 21:30", 5)]


def test_12h_normal_day():
    assert windows("12h", "2025-06-10", "2025-06-10") == [
        ("06-09 21:30", "06-10 09:30", "06-10 09:30", 6),
        ("06-10 09:30", "06-10 21:30", "06-10 21:30", 11)]


def test_6h_early_close_waits_for_the_overrunning_hour():
    # The 15:00 after-hours hour ends at 16:00, half an hour past the window.
    assert windows("6h", "2025-11-28", "2025-11-28")[1] == ("11-28 09:30", "11-28 15:30", "11-28 16:00", 7)


@pytest.mark.parametrize("tf", ["6h", "12h"])
@pytest.mark.parametrize("friday, monday", [("2025-03-07", "2025-03-10"), ("2025-10-31", "2025-11-03")])
def test_weekends_and_clock_changes_never_share_a_bar(tf, friday, monday):
    got = windows(tf, friday, monday)
    assert len(got) == (6 if tf == "6h" else 4)
    assert all(w[2][-5:] in ("09:30", "15:30", "21:30") for w in got)


def test_daily_is_available_after_the_close_including_half_days():
    assert [w[2] for w in windows("1d", "2025-11-26", "2025-12-01", "1d")] == ["11-26 16:15", "11-28 13:15", "12-01 16:15"]


def test_month_and_half_year_close_on_their_last_session():
    assert windows("1mo", "2025-05-01", "2025-05-30", "1d")[0][1] == "05-30 16:00"
    assert windows("6mo", "2025-01-02", "2025-06-30", "1d")[0][1] == "06-30 16:00"


def test_session_bars_do_not_move_when_more_history_is_loaded():
    now = pd.Timestamp("2026-06-30", tz="UTC")
    for tf in ("3d", "5d", "12d"):
        long = resample(make_base("1d", "2020-01-02", "2025-06-30"), tf, now)
        short = resample(make_base("1d", "2024-02-07", "2025-06-30"), tf, now)
        assert set(short["bar_start"]) <= set(long["bar_start"])


def test_forming_bar_is_hidden_unless_asked_for():
    base, now = make_base("1h", "2025-06-10", "2025-06-10"), ts("2025-06-10 12:30")
    assert len(resample(base, "6h", now)) == 1
    forming = resample(base, "6h", now, include_forming=True).iloc[-1]
    assert not forming["is_closed"] and forming["n_base"] == 3
