"""The written report, in the analyst format. Every number comes from the evidence."""
import textwrap

from data.sessions import NY

DISCLAIMER = ("For information and educational research only. Not personalized financial advice. Confidence describes the "
              "evidence, not the chance of profit.")
PILLARS = {"chart": "Chart and structure (40%)", "momentum": "Momentum and volume (25%)",
           "catalysts": "Catalysts and risks (25%)", "reward": "Risk-to-reward (10%)"}


def money(x):
    return "missing" if x is None else f"${x:,.2f}"


def summary(e, r, g) -> list[str]:
    """Three plain bullets: the thesis, the pattern, the main catalyst or risk."""
    strongest = max(((abs(p), p, why) for x in g["pillars"].values() for p, why in x["reasons"]), default=None)
    trend, regime = e["trend"]["1d"]["label"], e["regime"]["label"] or "missing"
    lines = [f"Daily trend: {trend}. Market regime: {regime}." + (f" Biggest single factor: {strongest[2]}." if strongest else "")]
    main = e["patterns"][0] if e["patterns"] else None
    lines.append(f"Main pattern: {main.name}, {main.stage} (shape fit {main.fit}/100)." if main else "No clear chart pattern.")
    if g["flags"]:
        lines.append(g["flags"][0] + ".")
    elif r is None:
        lines.append("Catalysts were not checked, so this covers the technical side only.")
    elif g["pillars"]["catalysts"]["reasons"]:
        lines.append("Main catalyst: " + max(g["pillars"]["catalysts"]["reasons"], key=lambda x: abs(x[0]))[1] + ".")
    else:
        lines.append("No scored catalyst in the last 30 days.")
    return lines


def render(e, r, g) -> str:
    out = []

    def add(text="", bullet=False):
        lead = "  - " if bullet else ""
        out.append(textwrap.fill(text, 110, initial_indent=lead, subsequent_indent="    " if bullet else "",
                                 break_long_words=False, break_on_hyphens=False) if text else "")

    add(f"[{e['ticker']}] Swing Trade Grade: {g['grade']}")
    if g["grade"] == "NO GRADE":
        add(g["limits"][0] + ". Run: python -m data update", True)
        return "\n".join(out)
    add(f"Confidence {g['confidence']}/10 | Horizon: {g['horizon']} | Score {g['score']:+.0f} (from -100 to +100)")
    add(f"Prices: close of {e['session']}, {money(e['close'])}. " + (
        f"Catalysts checked {r['fetched_at'][:16].replace('T', ' ')} UTC." if r else "Catalysts not checked."))
    for limit in g["limits"]:
        add(limit, True)

    add(), add("1. Executive summary")
    for line in summary(e, r, g):
        add(line, True)

    add(), add("2. Technical and pattern breakdown")
    for p in e["patterns"][:3]:
        volume = {True: ", strong volume", False: ", weak volume", None: ""}[p.volume_confirmed]
        levels = (f"ceiling {money(p.trigger)}, floor {money(p.invalidation)}" if p.direction == "neutral" else
                  f"{p.direction}, trigger {money(p.trigger)}, wrong past {money(p.invalidation)}")
        add(f"Pattern: {p.name}, {p.stage}{volume}; {levels}", True)
    if not e["patterns"]:
        add("Pattern: no clear pattern", True)
    a = e["trend"]["1d"]["averages"]
    views = ", ".join(f"{tf} {t['label'] if t else 'missing'}" for tf, t in e["trend"].items())
    add(f"Trend: {views}. 21 EMA {money(a['ema21'])}, 50 SMA {money(a['sma50'])}, 200 SMA {money(a['sma200'])}", True)
    m, v = e["momentum"], e["volume"]
    add(f"Volume: {v['state'] or 'missing'}. RSI {'missing' if m['rsi'] is None else format(m['rsi'], '.0f')}, "
        f"MACD {m['macd'] or 'missing'}, divergence {m['divergence'] or 'none'}", True)
    for name in ("resistance", "support"):
        add(f"{name.capitalize()}: " + (", ".join(f"{money(x.price)} ({x.touches}x)" for x in e["levels"][name]) or "none found"), True)

    add(), add("3. Market research and catalysts")
    for flag in g["flags"]:
        add(flag, True)
    if r is None:
        add("Not checked", True)
    else:
        last, coming = r["last_earnings"], r["next_earnings"]
        if last:
            beat = "" if last["surprise_pct"] is None else f", {last['surprise_pct']:+.1f}% against estimates"
            move = "" if last["reaction_vs_qqq"] is None else f", then {last['reaction_vs_qqq']:+.1f} points against QQQ"
            add(f"Last earnings {last['date']}{beat}{move} (Yahoo Finance)", True)
        if coming:
            add(f"Next earnings {coming['date']}{' (estimated)' if coming['estimated'] else ''}, "
                f"{coming['trading_days']} trading days away (Yahoo Finance)", True)
        for x in [x for x in r["ratings"] or [] if x["action"] in ("upgrade", "downgrade")][:4]:
            add(f"{x['date']} {x['firm']}: {x['action']} to {x['to']}, target {money(x['target'])}", True)
        for f in [f for f in r["filings"] or [] if f["type"].upper().startswith("NT 10")][:1]:
            add(f"{f['date']} {f['type']}: notice of a late financial report. {f['url'] or ''}", True)
        for x in r["macro"]:
            add(f"{x['date']} {x['title']}, {x['trading_days']} trading days away ({x['source']})", True)
        news = [h for h in r["news"] or [] if h["about_company"]][:5]
        if news:
            add("Headlines, for reading only, never scored:")
            for h in news:
                add(f"{h['date']} {h['title']} ({h['source']})" + (f" {h['url']}" if h["url"] else ""), True)

    add(), add("4. Trade setup and risk management (educational model)")
    s = g["setup"]
    if s is None:
        add("No sensible setup: there is no support to place a stop under", True)
    else:
        if g["grade"] not in ("BUY", "STRONG BUY"):
            add(f"The grade is {g['grade']}, so this is only what a long trade would look like", True)
        add(f"Basis: {s.basis}. Status: {s.status}", True)
        add(f"Entry zone: {money(s.entry_low)} to {money(s.entry_high)}", True)
        add(f"Stop: {money(s.stop)} ({s.stop_reason})", True)
        add(f"Target 1: {money(s.target1)} ({s.target1_reason})", True)
        if s.target2:
            add(f"Target 2: {money(s.target2)} ({s.target2_reason})", True)
        add(f"Risk-to-reward: 1:{s.risk_reward:.1f} to target 1" + (f", 1:{s.risk_reward2:.1f} to target 2" if s.risk_reward2 else "")
            + ", from the top of the entry zone", True)

    add(), add("Why this grade")
    for key, pillar in g["pillars"].items():
        add(f"{PILLARS[key]}: {pillar['score']:+.0f}")
        for points, why in pillar["reasons"]:
            add(f"{points:+.0f}  {why}", True)
    missing = list(dict.fromkeys(e["missing"] + (r["missing"] if r else ["all catalysts"])))
    if missing:
        add("Missing: " + "; ".join(missing))
    add(), add(DISCLAIMER)
    return "\n".join(out)


def latest_note(hourly, e, setup) -> str | None:
    """Say so when a newer hourly price has moved away from the close the grade is based on."""
    if hourly.empty or hourly["end_ts"].iloc[-1] <= e["data_time"]:
        return None
    price, when = float(hourly["close"].iloc[-1]), hourly["end_ts"].iloc[-1].tz_convert(NY)
    note = f"Latest price {money(price)} at {when:%Y-%m-%d %H:%M} New York ({100 * (price / e['close'] - 1):+.1f}% from that close)."
    if setup and price <= setup.stop:
        note += " It is already below the stop, so the setup no longer holds."
    return note
