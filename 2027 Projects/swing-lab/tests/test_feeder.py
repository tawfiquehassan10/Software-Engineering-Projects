import pandas as pd
import pytest

from data import DataError
from data.feeder import Feeder, health, normalise
from data.sources.alpaca import Alpaca, to_hours
from data.store import FeatureStore
from tests.conftest import make_base, ts

COLUMNS = ["ts", "open", "high", "low", "close", "volume"]


class Fake:
    def __init__(self, name="yahoo", fail=False):
        self.name, self.fail, self.starts = name, fail, []
        self.full = {"1d": make_base("1d", "2024-01-02", "2025-06-30"), "1h": make_base("1h", "2025-03-03", "2025-06-30")}

    def describe(self, ticker):
        if ticker == "ZZZZ":
            raise DataError("ZZZZ was not found.")
        return {"ticker": ticker, "name": "Test Inc", "exchange": "NYSE", "kind": "Stock"}

    def bars(self, ticker, base, start, now):
        self.starts.append((base, start))
        if self.fail:
            raise DataError(f"{self.name} is down.")
        df = self.full[base]
        df = df[(df["ts"] <= now) & ((df["ts"] >= start) if start is not None else True)]
        return df[COLUMNS], None


@pytest.fixture
def store(tmp_path):
    return FeatureStore(tmp_path)


def test_first_feed_then_update_without_duplicates(store):
    yahoo = Fake()
    feeder = Feeder(store, yahoo)
    first = feeder.feed(" amd ", now=ts("2025-06-10 12:00"))
    assert not first.error and first.ticker == "AMD" and all(first.timeframes.values())
    # Neither today's daily bar nor the unfinished hour may be stored.
    assert store.base_bars("AMD", "1d")["session"].max() == pd.Timestamp("2025-06-09")
    assert store.base_bars("AMD", "1h")["end_ts"].max() <= ts("2025-06-10 12:00")
    second = feeder.feed("AMD", now=ts("2025-06-11 20:30"))
    assert second.added["1d"] == 2
    assert all(start is not None for _, start in yahoo.starts[2:])  # only the recent part was fetched
    for base in ("1d", "1h"):
        assert store.base_bars("AMD", base)["ts"].is_unique
    assert feeder.feed("AMD", now=ts("2025-06-11 20:30")).added == {"1h": 0, "1d": 0}


def test_gradual_updates_equal_one_big_fetch(tmp_path):
    slow, fast = (Feeder(FeatureStore(tmp_path / n), Fake()) for n in ("slow", "fast"))
    end = ts("2025-06-20 21:45")
    for day in ("2025-06-02 11:07", "2025-06-06 16:05", "2025-06-13 19:59"):
        slow.feed("AMD", now=ts(day))
    slow.feed("AMD", now=end), fast.feed("AMD", now=end)
    for tf in ("6h", "12h", "1d", "5d", "1mo"):
        pd.testing.assert_frame_equal(slow.store.load("AMD", tf, as_of=end), fast.store.load("AMD", tf, as_of=end))


def test_bad_tickers_are_not_stored(store):
    feeder = Feeder(store, Fake())
    assert "not found" in feeder.feed("ZZZZ").error
    for text in ("", "../etc", "AMD;DROP", "TOOLONG", "123"):
        assert "does not look like" in feeder.feed(text).error
    assert store.tickers().empty
    assert normalise("brk.b") == "BRK-B"


def test_falls_back_to_yahoo_then_upgrades_when_alpaca_returns(store):
    alpaca, now = Fake("alpaca", fail=True), ts("2025-06-10 20:30")
    feeder = Feeder(store, Fake(), alpaca)
    report = feeder.feed("AMD", now=now)
    assert report.source["1h"] == "yahoo" and "alpaca is down." in report.notes
    alpaca.fail = False
    assert feeder.feed("AMD", now=now).source["1h"] == "alpaca"
    assert alpaca.starts[-1] == ("1h", None)
    assert set(store.base_bars("AMD", "1h")["source"]) == {"alpaca"}


def test_all_sources_down_is_reported_and_keeps_old_data(store):
    yahoo, now = Fake(), ts("2025-06-10 20:30")
    feeder = Feeder(store, yahoo)
    feeder.feed("AMD", now=now)
    before = len(store.base_bars("AMD", "1d"))
    yahoo.fail = True
    assert "down" in feeder.feed("AMD", now=now).error
    assert len(store.base_bars("AMD", "1d")) == before


def test_health_counts_gaps(store):
    yahoo = Fake()
    yahoo.full["1d"] = yahoo.full["1d"].drop(index=[50, 51])
    now = ts("2025-06-10 20:30")
    Feeder(store, yahoo).feed("AMD", now=now)
    row = health(store, now).iloc[0]
    assert (row["missing_days"], row["days_behind"], row["missing_hours"]) == (2, 0, 0)


class Reply:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def json(self):
        return self.body


def half_hour(clock, price, volume=10):
    return {"t": ts(f"2025-06-10 {clock}").isoformat(), "o": price, "h": price + 1, "l": price - 1, "c": price, "v": volume}


def test_alpaca_pages_and_combines_half_hours_on_the_open():
    pages = [Reply({"bars": [half_hour("09:00", 1), half_hour("09:30", 2)], "next_page_token": "x"}),
             Reply({"bars": [half_hour("10:00", 3), half_hour("10:30", 4)], "next_page_token": None})]
    calls = []

    def get(url, headers, params, timeout):
        calls.append(dict(params))
        return pages[len(calls) - 1]

    raw, _ = Alpaca("k", "s", get).bars("AMD", "1h", None, ts("2025-06-10 20:00"))
    assert calls[1]["page_token"] == "x" and calls[0]["adjustment"] == "split"
    assert raw["ts"].tolist()[:2] == [ts("2025-06-10 09:00"), ts("2025-06-10 09:30")]
    assert raw["open"].tolist() == [1, 2, 4] and raw["close"].tolist() == [1, 3, 4] and raw["volume"].tolist() == [10, 20, 10]


def test_alpaca_leaves_out_an_hour_the_delayed_feed_cannot_have_finished():
    rows = pd.DataFrame({"ts": [ts("2025-06-10 09:30"), ts("2025-06-10 10:00")], "open": 1.0, "high": 1.0,
                         "low": 1.0, "close": 1.0, "volume": 1.0})
    assert to_hours(rows, ts("2025-06-10 10:40")).empty
    assert len(to_hours(rows, ts("2025-06-10 10:46"))) == 1


def test_alpaca_errors_do_not_reveal_keys():
    with pytest.raises(DataError) as error:
        Alpaca("KEY123", "SECRET456", lambda *a, **k: Reply({}, 403)).bars("AMD", "1h", None, ts("2025-06-10 20:00"))
    assert "KEY123" not in str(error.value) and "SECRET456" not in str(error.value)
