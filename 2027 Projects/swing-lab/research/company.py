"""Company facts from Yahoo Finance. Each section is fetched alone, so one failure does not hide the rest."""
import re
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import yfinance as yf

from data.sessions import NY

NEWS_DAYS, RATING_DAYS, FILING_DAYS = 14, 30, 45
TOPICS = {  # labels for reading, never used in the score
    "earnings": r"earnings|results|revenue|guidance|quarter|profit", "analyst": r"analyst|upgrade|downgrade|price target|rating",
    "AI and chips": r"\bai\b|chip|semiconductor|\bgpu|data cent", "trade and rules": r"tariff|export|ban\b|regulat|antitrust|probe|lawsuit",
    "supply": r"supply|shortage|capacity|factory|\bfab\b", "deal": r"acqui|merger|partner|contract|\bdeal\b",
    "product": r"launch|unveil|new product|release",
}


def clean(text) -> str:
    """Headlines come from outside: keep them to one plain line."""
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", str(text or ""))).strip()[:220]


def link(url) -> str | None:
    return url if isinstance(url, str) and re.match(r"https?://[^\s]+$", url) else None


class Company:
    """Fetches raw sections. Tests replace this class."""

    def calendar(self, t):
        return yf.Ticker(t).calendar

    def earnings(self, t):
        return yf.Ticker(t).get_earnings_dates(limit=8)

    def ratings(self, t):
        return yf.Ticker(t).upgrades_downgrades

    def news(self, t):
        return yf.Ticker(t).get_news(count=30)

    def filings(self, t):
        return yf.Ticker(t).sec_filings


def next_earnings(raw, today):
    if not raw or not raw.get("Earnings Date"):
        return None
    ahead = sorted(d for d in map(pd.Timestamp, raw["Earnings Date"]) if d >= today)
    if not ahead:
        return None
    # When Yahoo does not say whether the date is confirmed, treat it as an estimate.
    return {"date": str(ahead[0].date()), "estimated": bool(raw.get("Is Earnings Date Estimate", True))}


def last_earnings(raw, now):
    if raw is None or raw.empty:
        return None
    done = raw[(raw.index <= now) & raw["Reported EPS"].notna()].sort_index()
    if done.empty:
        return None
    when, row = done.index[-1].tz_convert(NY), done.iloc[-1]
    clock = when.hour * 60 + when.minute
    surprise = row["Surprise(%)"]
    return {"date": str(when.date()), "timing": "after close" if clock >= 960 else "before open" if 0 < clock < 570 else None,
            "eps": float(row["Reported EPS"]), "surprise_pct": None if pd.isna(surprise) else float(surprise)}


def rating_changes(raw, now):
    if raw is None or raw.empty:
        return None
    when = pd.DatetimeIndex(raw.index)
    when = when.tz_localize("UTC") if when.tz is None else when.tz_convert("UTC")
    rows = raw.assign(when=when)
    rows = rows[(rows["when"] <= now) & (rows["when"] > now - pd.Timedelta(days=RATING_DAYS))]
    rows = rows.sort_values("when").drop_duplicates("Firm", keep="last")  # one voice per firm
    out = []
    for r in rows.iloc[::-1].to_dict("records"):
        new, old = r.get("currentPriceTarget"), r.get("priorPriceTarget")
        out.append({"date": str(r["when"].date()), "firm": clean(r["Firm"]), "to": clean(r["ToGrade"]),
                    "action": {"up": "upgrade", "down": "downgrade", "init": "new coverage"}.get(r["Action"], "kept"),
                    "target": float(new) if new and new == new else None,
                    "prior_target": float(old) if old and old == old else None})
    return out


def headlines(raw, now, ticker, name):
    if raw is None:
        return None
    word = re.escape(clean(name).split(" ")[0].strip(",."))
    about = re.compile(rf"\b({word}|{re.escape(ticker)})\b", re.I)
    out = []
    for item in raw:
        c = item.get("content") or {}
        when = pd.to_datetime(c.get("pubDate"), utc=True, errors="coerce")
        title = clean(c.get("title"))
        if not title or pd.isna(when) or not now - pd.Timedelta(days=NEWS_DAYS) <= when <= now:
            continue
        out.append({"date": str(when.date()), "title": title, "source": clean((c.get("provider") or {}).get("displayName")) or "unknown",
                    "url": link((c.get("canonicalUrl") or {}).get("url")), "about_company": bool(about.search(title)),
                    "topics": [k for k, v in TOPICS.items() if re.search(v, title, re.I)]})
    return sorted(out, key=lambda h: (h["about_company"], h["date"]), reverse=True)


def recent_filings(raw, today):
    if not raw:
        return None
    rows = [{"date": str(f["date"]), "type": clean(f["type"]), "title": clean(f["title"]), "url": link(f.get("edgarUrl"))}
            for f in raw if today - pd.Timedelta(days=FILING_DAYS) <= pd.Timestamp(f["date"]) <= today]
    return sorted(rows, key=lambda f: f["date"], reverse=True)


def company_facts(ticker, name, kind, now, source=None) -> dict:
    """Every section, or None where the data could not be had. Funds have no earnings or ratings."""
    source = source or Company()
    today = now.tz_convert(NY).tz_localize(None).normalize()
    steps = {"news": (source.news, lambda r: headlines(r, now, ticker, name))}
    if kind != "ETF":
        steps |= {"next_earnings": (source.calendar, lambda r: next_earnings(r, today)),
                  "last_earnings": (source.earnings, lambda r: last_earnings(r, now)),
                  "ratings": (source.ratings, lambda r: rating_changes(r, now)),
                  "filings": (source.filings, lambda r: recent_filings(r, today))}

    def run(step):
        fetch, read = step
        try:
            return read(fetch(ticker))
        except Exception:  # an unofficial source can fail in any way; the report then says "missing"
            return None

    with ThreadPoolExecutor(5) as pool:
        return dict(zip(steps, pool.map(run, steps.values())))
