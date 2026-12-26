"""Dates of Federal Reserve decisions and US inflation reports."""
import json
import re
from pathlib import Path

import pandas as pd
import requests

FED_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
CPI_URL = "https://www.bls.gov/schedule/news_release/cpi.htm"
CPI_FILE = Path(__file__).with_name("cpi_dates.csv")
CACHE_DAYS, STALE_DAYS = 1, 45  # meeting dates rarely change, so an older copy beats none
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def parse_fomc(html: str) -> list[str]:
    """Decision days, the last day of each meeting, from the Fed's calendar page."""
    dates = []
    sections = re.split(r"(\d{4}) FOMC Meetings", html)
    for year, body in zip(sections[1::2], sections[2::2]):
        rows = re.findall(r"fomc-meeting__month[^>]*>(.*?)</div>\s*<div[^>]*fomc-meeting__date[^>]*>(.*?)</div>", body, re.S)
        for month, days in rows:
            month, days = re.sub(r"<[^>]+>", "", month), re.sub(r"<[^>]+>", "", days)
            numbers = re.findall(r"\d+", days)
            if not numbers or "notation" in days or "cancel" in days:
                continue
            name = month.split("/")[-1].strip().lower()[:3]
            if name in MONTHS:
                dates.append(f"{year}-{MONTHS.index(name) + 1:02d}-{int(numbers[-1]):02d}")
    return sorted(set(dates))


def fomc_dates(cache: Path, now, get=requests.get) -> list[str] | None:
    """Decision days, or None if they cannot be had."""
    saved = None
    if cache.exists():
        try:
            saved = json.loads(cache.read_text())
            age = (now - pd.Timestamp(saved["fetched_at"])).days
            if age < CACHE_DAYS:
                return saved["dates"]
        except (ValueError, KeyError, TypeError):
            saved = None
    try:
        reply = get(FED_URL, headers={"User-Agent": "swing-lab research tool"}, timeout=20)
        dates = parse_fomc(reply.text) if reply.status_code == 200 else []
    except requests.RequestException:
        dates = []
    if dates:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"fetched_at": now.isoformat(), "dates": dates}))
        return dates
    return saved["dates"] if saved and age <= STALE_DAYS else None


def macro_events(cache: Path, now, days=30, get=requests.get) -> dict:
    """Events in the next `days`, and which calendars do not reach that far."""
    today = now.tz_convert("America/New_York").tz_localize(None).normalize()
    end = today + pd.Timedelta(days=days)
    cpi = pd.read_csv(CPI_FILE)["date"].tolist()
    events, missing = [], []
    for title, dates, source, url in (("Fed rate decision (FOMC)", fomc_dates(cache, now, get), "Federal Reserve", FED_URL),
                                      ("US inflation report (CPI)", cpi, "BLS schedule, saved copy", CPI_URL)):
        if not dates or pd.Timestamp(max(dates)) < end:
            missing.append(f"{title}: no dates that far ahead. See {url}")
        events += [{"date": d, "title": title, "source": source, "url": url}
                   for d in dates or [] if today <= pd.Timestamp(d) <= end]
    return {"events": sorted(events, key=lambda e: e["date"]), "missing": missing}
