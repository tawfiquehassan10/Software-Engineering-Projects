"""Trade setup: entry zone, stop, targets and risk-to-reward, from chart evidence only."""
from dataclasses import dataclass

REACH = 6.0        # ATRs. Farther than a stock normally travels in 30 sessions
NOISE = 1.0        # a stop closer than this many ATRs is hit by ordinary movement
IN_PLAY = ("breaking out", "retesting")


@dataclass(frozen=True)
class Setup:
    basis: str
    status: str                  # "ready" or what has to happen first
    entry_low: float
    entry_high: float
    stop: float
    stop_reason: str
    target1: float
    target1_reason: str
    target2: float | None
    target2_reason: str | None
    risk_reward: float           # to target 1, from the top of the entry zone
    risk_reward2: float | None


def bullish_pattern(evidence):
    """The bullish pattern worth trading now: in play, or forming with its trigger close by."""
    for p in evidence["patterns"]:
        near = p.trigger - evidence["close"] <= 1.5 * evidence["atr"]
        if p.direction == "bullish" and (p.stage in IN_PLAY or (p.stage == "forming" and near)):
            return p
    return None


def touches(level) -> str:
    return f"{level.touches} touch" + ("" if level.touches == 1 else "es")


def _targets(evidence, entry, pattern):
    """Places where price may stall, nearest first, no farther than it can reasonably get."""
    atr, levels = evidence["atr"], evidence["levels"]
    found = [(x.price, f"resistance, {touches(x)}") for x in levels["resistance"] if x.touches >= 2]
    if levels["high_52w"]:
        found.append((levels["high_52w"], "52-week high"))
    if pattern and pattern.target:
        found.append((pattern.target, "measured move of the pattern"))
    ahead = sorted((price, why) for price, why in found if price >= entry + atr)
    reach = entry + REACH * atr
    near = [x for x in ahead if x[0] <= reach]
    if not near:  # nothing in the way: use the distance limit itself
        return [(reach, f"{REACH:.0f} ATRs, about as far as 30 sessions normally allow")]
    second = next((x for x in near[1:] if x[0] >= near[0][0] + atr), None)
    return [near[0]] + ([second] if second else [])


def trade_setup(evidence) -> Setup | None:
    """A long setup, or None if the chart offers no sensible place for a stop."""
    close, atr = evidence["close"], evidence["atr"]
    pattern = bullish_pattern(evidence)
    if pattern:
        low, high = pattern.trigger, pattern.trigger + 0.5 * atr
        basis = f"{pattern.name}, {pattern.stage}"
        if pattern.stage == "forming":
            status = "wait for a close above the entry zone's lower edge, on strong volume"
        elif close > high:
            status = "wait for a pullback into the entry zone"
        elif close < low - 0.25 * atr:
            status = "wait for a close back above the trigger"
        else:
            status = "ready"
        # Falling 2 ATRs back under the trigger means the breakout has failed, even if the shape has not.
        shape, failed = pattern.invalidation - 0.25 * atr, pattern.trigger - 2 * atr
        stop, reason = (shape, "below the pattern's low") if shape >= failed else (failed, "breakout has failed")
    else:
        levels = evidence["levels"]
        floors = [x for x in [levels["at"], *levels["support"]] if x and x.low <= close]
        if not floors:
            return None
        floor = max(floors, key=lambda x: x.price)
        low, high = floor.price, floor.price + 0.75 * atr
        basis, stop = f"Support at {floor.price:,.2f}, {touches(floor)}", floor.low - 0.75 * atr
        reason = "support has given way"
        status = "ready" if close <= high else "wait for a pullback into the entry zone"
    stop = min(stop, low - NOISE * atr)
    if stop <= 0:
        return None
    targets = _targets(evidence, high, pattern)
    ratio = [(price - high) / (high - stop) for price, _ in targets]
    second = targets[1] if len(targets) > 1 else (None, None)
    return Setup(basis, status, low, high, stop, reason, *targets[0], *second, ratio[0], ratio[1] if len(ratio) > 1 else None)


def horizon(evidence, setup) -> str:
    """Rough time to target 1, from how many normal days' movement away it is."""
    if not setup:
        return "none"
    distance = (setup.target1 - setup.entry_high) / evidence["atr"]
    return "3 to 10 trading days" if distance <= 2 else "5 to 20 trading days" if distance <= 4 else "10 to 30 trading days"
