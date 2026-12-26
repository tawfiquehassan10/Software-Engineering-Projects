import json

import pandas as pd
import pytest

from data.store import FeatureStore
from research.catalysts import earnings_reaction, research, trading_days_until
from research.macro import fomc_dates, macro_events, parse_fomc
from tests.conftest import ts

NOW = ts("2027-01-08 12:00")
ROW = '<div class="x fomc-meeting__month y"><strong>{}</strong></div> <div class="fomc-meeting__date z">{}</div>'
FED = "<h4>2027 FOMC Meetings</h4>" + "".join(ROW.format(*x) for x in (
    ("January", "26-27"), ("March", "16-17*"), ("April/May", "30-1"), ("June", "9 (notation vote)")))


class Page:
    def __init__(self, text=FED, status=200):
        self.text, self.status_code = text, status


class Fake:
    """Shaped like the real answers."""
    fail = ()

    def _give(self, name, value):
        if name in self.fail:
            raise RuntimeError("blocked")
        return value

    def calendar(self, t):
        d = pd.Timestamp
        return self._give("calendar", {"Earnings Date": [d("2026-10-01").date(), d("2027-01-14").date()], "Is Earnings Date Estimate": True})

    def earnings(self, t):
        index = pd.DatetimeIndex(["2027-01-14 16:00", "2026-11-17 16:00"], tz="America/New_York")
        return self._give("earnings", pd.DataFrame({"Reported EPS": [None, 2.0], "Surprise(%)": [None, 5.0]}, index=index, dtype=float))

    def ratings(self, t):
        rows = [("2027-01-07", "A", "Buy", "up", 120, 100), ("2027-01-06", "B", "Hold", "down", 90, 100),
                ("2027-01-05", "A", "Hold", "down", 80, 100), ("2026-11-01", "C", "Sell", "down", 10, 100),
                ("2027-01-09", "D", "Sell", "down", 10, 100)]
        return self._give("ratings", pd.DataFrame([r[1:] for r in rows], index=pd.DatetimeIndex([r[0] for r in rows]),
                          columns=["Firm", "ToGrade", "Action", "currentPriceTarget", "priorPriceTarget"]))

    def news(self, t):
        def item(title, date, url="https://example.com/a"):
            return {"content": {"title": title, "pubDate": date, "provider": {"displayName": "Wire"}, "canonicalUrl": {"url": url}}}
        return self._give("news", [item("Other firm rises", "2027-01-08T01:00:00Z"), item("Test\n\x1b[31m wins contract", "2027-01-07T01:00:00Z"),
                                   item("Old Test story", "2026-12-01T01:00:00Z"), item("Test soon", "2027-01-20T01:00:00Z"),
                                   item("Test link", "2027-01-06T01:00:00Z", "javascript:alert(1)")])

    def filings(self, t):
        return self._give("filings", [{"date": pd.Timestamp("2027-01-04").date(), "type": "NT 10-Q", "title": "Late", "edgarUrl": "https://x.test/1"}])


@pytest.fixture
def store(tmp_path):
    s = FeatureStore(tmp_path)
    s.save_ticker({"ticker": "TST", "name": "Test Inc", "exchange": "NYSE", "kind": "Stock"}, NOW)
    s.save_ticker({"ticker": "FND", "name": "Fund", "exchange": "NYSE", "kind": "ETF"}, NOW)
    return s


def get(*a, **k):
    return Page()


def test_fed_calendar_uses_the_decision_day():
    assert parse_fomc(FED) == ["2027-01-27", "2027-03-17", "2027-05-01"]


def test_fed_dates_use_a_saved_copy_when_the_site_fails(tmp_path):
    cache, broken = tmp_path / "c" / "fomc.json", lambda *a, **k: Page("", 500)
    assert fomc_dates(cache, NOW, broken) is None
    dates = fomc_dates(cache, NOW, get)
    assert fomc_dates(cache, NOW + pd.Timedelta(days=9), broken) == dates
    assert fomc_dates(cache, NOW + pd.Timedelta(days=60), broken) is None
    cache.write_text("{broken")
    assert fomc_dates(cache, NOW, get) == dates


def test_macro_lists_the_next_30_days_and_admits_where_calendars_end(tmp_path):
    out = macro_events(tmp_path / "f.json", NOW, get=get)
    assert [(e["date"], e["title"][:2]) for e in out["events"]] == [("2027-01-13", "US"), ("2027-01-27", "Fe")]
    assert out["missing"] == []
    late = macro_events(tmp_path / "f.json", ts("2027-12-01 12:00"), get=get)
    assert len(late["missing"]) == 2


def test_company_facts(store):
    r = research(store, "TST", NOW, Fake(), get)
    assert r["next_earnings"] == {"date": "2027-01-14", "estimated": True, "trading_days": 4}
    assert r["last_earnings"]["date"] == "2026-11-17" and r["last_earnings"]["timing"] == "after close"
    # One voice per firm, nothing older than 30 days, nothing from the future.
    assert [(x["firm"], x["action"]) for x in r["ratings"]] == [("A", "upgrade"), ("B", "downgrade")]
    assert [h["title"] for h in r["news"]] == ["Test [31m wins contract", "Test link", "Other firm rises"]
    assert r["news"][1]["url"] is None  # only web links are kept
    assert r["missing"] == [] and json.dumps(r)


@pytest.mark.parametrize("part, key", [("calendar", "next_earnings"), ("earnings", "last_earnings"), ("ratings", "ratings"),
                                       ("news", "news"), ("filings", "filings")])
def test_one_failed_source_is_reported_and_the_rest_survive(store, part, key):
    source = Fake()
    source.fail = (part,)
    r = research(store, "TST", NOW, source, get)
    assert r[key] is None and len(r["missing"]) == 1
    assert all(r[k] is not None for k in ("next_earnings", "last_earnings", "ratings", "news", "filings") if k != key)


def test_funds_are_not_missing_earnings(store):
    r = research(store, "FND", NOW, Fake(), get)
    assert r["next_earnings"] is None and r["ratings"] is None and r["missing"] == []


def test_trading_days_skip_weekends_and_holidays():
    assert trading_days_until("2027-01-08", NOW) == 0
    assert trading_days_until("2027-01-11", NOW) == 1
    assert trading_days_until("2027-01-19", NOW) == 6  # the 18th is a market holiday


def test_earnings_reaction_uses_the_right_session():
    days = pd.to_datetime(["2026-11-16", "2026-11-17", "2026-11-18"])
    stock = pd.DataFrame({"session": days, "close": [100.0, 110.0, 99.0]})
    qqq = pd.DataFrame({"session": days, "close": [100.0, 101.0, 101.0]})
    last = {"date": "2026-11-17", "timing": "after close"}
    assert earnings_reaction(last, stock, qqq) == pytest.approx(-10)
    assert earnings_reaction(last | {"timing": "before open"}, stock, qqq) == pytest.approx(9)
    assert earnings_reaction(last | {"timing": None}, stock, qqq) is None
    assert earnings_reaction(last | {"date": "2026-11-18"}, stock, qqq) is None  # the reaction has not happened yet
