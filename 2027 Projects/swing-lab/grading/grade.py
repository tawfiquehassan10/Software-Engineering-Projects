"""Weigh the pillars, apply the hard limits and state the confidence."""
from . import RULES_VERSION
from .score import catalyst_pillar, chart_pillar, momentum_pillar, reward_pillar
from .setup import bullish_pattern, horizon, trade_setup

WEIGHTS = {"chart": 0.40, "momentum": 0.25, "catalysts": 0.25, "reward": 0.10}
ORDER = ["STRONG SELL", "SELL", "HOLD", "BUY", "STRONG BUY"]
STRONG, CLEAR = 45, 20  # score needed for a strong and for an ordinary grade, either way
EARNINGS_DAYS = 7
MACRO_DAYS = 2


def _raw(score):
    if score >= CLEAR:
        return "STRONG BUY" if score >= STRONG else "BUY"
    if score <= -CLEAR:
        return "STRONG SELL" if score <= -STRONG else "SELL"
    return "HOLD"


def ceilings(e, r, setup, pillars):
    """Hard limits on how good a grade can be, whatever the score."""
    out = []
    if setup is None:
        out.append(("HOLD", "no sensible place for a stop"))
    elif setup.risk_reward < 2:
        out.append(("HOLD", f"risk-to-reward is 1:{setup.risk_reward:.1f}, below 1:2"))
    elif setup.risk_reward < 2.5:
        out.append(("BUY", f"risk-to-reward is 1:{setup.risk_reward:.1f}, below 1:2.5"))
    daily = e["trend"]["1d"]["label"]
    if daily == "Down":
        out.append(("HOLD", "the daily trend is down"))
    elif daily != "Up":
        out.append(("BUY", f"the daily trend is {daily.lower()}, not up"))
    pattern = bullish_pattern(e)
    if pattern is None:
        out.append(("BUY", "no clear bullish pattern"))
    elif not pattern.volume_confirmed:
        out.append(("BUY", "the pattern has no volume confirmation"))
    if e["regime"]["label"] == "Bear":
        out.append(("BUY", "the market regime is Bear"))
    if setup and setup.status != "ready":
        out.append(("BUY", f"entry not ready: {setup.status}"))
    if pillars["catalysts"]["missing"]:
        out.append(("BUY", "missing: " + ", ".join(pillars["catalysts"]["missing"])))
    coming = r and r["next_earnings"]
    if coming and coming["trading_days"] <= EARNINGS_DAYS:
        out.append(("BUY", f"earnings in {coming['trading_days']} trading days, gap risk"))
    return out


def strong_sell_gaps(e, pillars):
    """What is still missing for a Strong Sell. All three are required."""
    gaps = []
    if e["trend"]["1d"]["label"] != "Down":
        gaps.append("a confirmed downtrend")
    if not any(p.name == "Breakdown retest" and p.stage == "retest failed" for p in e["patterns"]):
        gaps.append("a failed retest of broken support")
    if pillars["catalysts"]["score"] > -20:
        gaps.append("a negative catalyst")
    return gaps


def confidence(pillars) -> int:
    """1 to 10: how complete the evidence is and how well it agrees. Not a chance of profit."""
    known = sum(len(p["reasons"]) for p in pillars.values())
    absent = sum(len(p["missing"]) for p in pillars.values())
    parts = [WEIGHTS[k] * p["score"] for k, p in pillars.items()]
    size = sum(map(abs, parts))
    agree = abs(sum(parts)) / size if size else 0
    complete = known / (known + absent) if known + absent else 0
    if pillars["catalysts"]["missing"] == ["all catalysts"]:
        complete *= 0.6
    return max(1, min(10, round(1 + 9 * complete * (0.3 + 0.7 * agree))))


def grade(e: dict, r: dict | None) -> dict:
    """Grade chart evidence `e` and catalysts `r`. Without `r` only the technical side is judged."""
    base = {"ticker": e["ticker"], "session": str(e["session"]), "close": e["close"], "rules": RULES_VERSION}
    if e["sessions_behind"]:
        return base | {"grade": "NO GRADE", "score": None, "confidence": None, "setup": None, "horizon": "none",
                       "pillars": {}, "limits": [f"prices are {e['sessions_behind']} trading day(s) out of date"], "flags": []}
    setup = trade_setup(e)
    pillars = {"chart": chart_pillar(e), "momentum": momentum_pillar(e), "catalysts": catalyst_pillar(r), "reward": reward_pillar(setup)}
    # A poor long setup is a reason not to buy, not a reason to sell.
    without = sum(WEIGHTS[k] * p["score"] for k, p in pillars.items() if k != "reward")
    score = without + WEIGHTS["reward"] * pillars["reward"]["score"]
    result = _raw(score)
    if result.endswith("SELL"):
        result = _raw(max(score, without))
    limits = []
    if ORDER.index(result) > ORDER.index("HOLD"):
        caps = ceilings(e, r, setup, pillars)
        lowest = min((ORDER.index(g) for g, _ in caps), default=len(ORDER))
        if lowest < ORDER.index(result):
            limits = [f"held at {ORDER[lowest]}: {why}" for g, why in caps if ORDER.index(g) == lowest]
            result = ORDER[lowest]
    elif result == "STRONG SELL":
        gaps = strong_sell_gaps(e, pillars)
        if gaps:
            result, limits = "SELL", ["not a STRONG SELL without " + " and ".join(gaps)]
    flags = []
    coming = r and r["next_earnings"]
    if coming:
        about = " (estimated date)" if coming["estimated"] else ""
        if coming["trading_days"] <= EARNINGS_DAYS:
            flags.append(f"HIGH GAP RISK: earnings {coming['date']}{about}, {coming['trading_days']} trading days away")
        elif coming["trading_days"] <= 30:
            flags.append(f"Earnings {coming['date']}{about} fall inside a 30-day trade")
    for event in (r or {}).get("macro", []):
        if event["trading_days"] <= MACRO_DAYS:
            flags.append(f"{event['title']} on {event['date']}, {event['trading_days']} trading days away")
    return base | {"grade": result, "score": round(score, 1), "confidence": confidence(pillars), "setup": setup,
                   "horizon": horizon(e, setup), "pillars": pillars, "limits": limits, "flags": flags}
