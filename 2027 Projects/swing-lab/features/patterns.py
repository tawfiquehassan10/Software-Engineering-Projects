"""Chart patterns, each defined in measurable terms.

Sizes are in ATRs, so the rules mean the same for a calm stock and a wild one. `fit` says how closely
the shape matches its definition. It is not a probability that the trade works.
"""
from dataclasses import dataclass

import numpy as np

from .chart import Chart
from .levels import TOLERANCE, cluster

MIN_FIT = 55
FRESH = 3          # bars for which a breakout counts as new
EXPIRES = 15       # bars after which a completed breakout is old news
VOLUME_SURGE = 1.3


@dataclass(frozen=True)
class Pattern:
    name: str
    direction: str              # bullish, bearish or neutral
    stage: str
    fit: int                    # 0 to 100
    trigger: float              # the close beyond this price completes the pattern
    invalidation: float         # beyond this price the pattern is wrong
    target: float | None        # measured move
    start: int                  # first bar of the shape
    points: tuple               # (bar, price) corners, for drawing and checking
    volume_confirmed: bool | None = None  # None while no breakout has happened


def _score(value, bad, good) -> float:
    """0 at `bad`, 1 at `good`, straight line between."""
    return float(np.clip((value - bad) / (good - bad), 0, 1))


def _fit(*parts) -> int:
    return round(100 * float(np.mean(parts)))


def _first_break(chart, i, start, line, up):
    side = 1 if up else -1
    for j in range(start, i + 1):
        if side * (chart.close[j] - line(j)) > 0.1 * chart.atr[j]:
            return j
    return None


def _finish(chart, i, *, name, up, line, stop, height, since, start, points, fit):
    """Work out the stage and reject patterns that are finished, failed or too old."""
    if fit < MIN_FIT:
        return None
    side, atr, close = (1 if up else -1), chart.atr[i], chart.close[i]
    if (side * (chart.close[since:i + 1] - stop) < 0).any():
        return None
    broke, trigger, surge = _first_break(chart, i, since, line, up), float(line(i)), None
    target = trigger + side * height
    if broke is None:
        stage = "forming"
    else:
        past = side * (close - trigger)
        after = chart.high[broke:i + 1] if up else chart.low[broke:i + 1]
        if i - broke > EXPIRES or past < -atr or (side * (after - target) >= 0).any():
            return None
        surge = bool(chart.volume[broke] >= VOLUME_SURGE * chart.volume50[broke - 1])
        if i - broke < FRESH:
            stage = "breaking out" if up else "breaking down"
        else:
            stage = "retesting" if past <= atr else "extended"
    return Pattern(name, "bullish" if up else "bearish", stage, fit, trigger, float(stop),
                   float(target) if target > 0 else None, start, tuple(points), surge)


def _best(found):
    found = [p for p in found if p]
    return max(found, key=lambda p: (p.fit, p.start)) if found else None


def bull_flag(chart: Chart, i: int):
    """A fast rise of at least 5 ATRs, then 3 to 20 quieter bars giving back less than half of it."""
    found = []
    for top in range(max(30, i - 20 - EXPIRES), i - 2):
        base = top - 15 + int(np.argmin(chart.low[top - 15:top + 1]))
        atr, height = chart.atr[base], chart.high[top] - chart.low[base]
        if not atr > 0 or top - base < 3 or height < 5 * atr or chart.high[top] < chart.high[base:top + 1].max():
            continue
        peak = float(chart.high[top])
        broke = _first_break(chart, i, top + 1, lambda j: peak, True)
        end = i + 1 if broke is None else broke
        length = end - top - 1
        if not 3 <= length <= 20 or chart.high[top + 1:end].max() > peak + 0.1 * chart.atr[top]:
            continue
        low = float(chart.low[top + 1:end].min())
        given_back = (peak - low) / height
        if given_back > 0.5:
            continue
        quiet = chart.volume[top + 1:end].mean() / max(chart.volume[base + 1:top + 1].mean(), 1)
        fit = _fit(_score(height / atr, 4, 9), _score(given_back, 0.55, 0.3), _score(quiet, 1.1, 0.75),
                   _score(length, 22, 12))
        found.append(_finish(chart, i, name="Bull flag", up=True, line=lambda j, p=peak: p, stop=low, height=height,
                             since=top + 1, start=base, fit=fit,
                             points=[(base, float(chart.low[base])), (top, peak), (top + 1 + int(np.argmin(chart.low[top + 1:end])), low)]))
    return _best(found)


def cup_and_handle(chart: Chart, i: int):
    """A rounded base of 25 to 130 bars back to the old high, then a shallow handle."""
    found = []
    for left in chart.swings_at(i, "high"):
        if left.bar < i - 130 - 25 - EXPIRES:
            continue
        for right in range(max(left.bar + 25, i - 25 - EXPIRES), min(left.bar + 130, i - 3) + 1):
            rim = float(chart.high[right])
            inside = chart.low[left.bar:right + 1]
            bottom = left.bar + int(np.argmin(inside))
            depth = left.price - chart.low[bottom]
            if depth < 4 * chart.atr[left.bar] or not 0.10 <= depth / left.price <= 0.50:
                continue
            if not -0.15 * depth <= rim - left.price <= 0.08 * depth or rim < chart.high[bottom:right + 1].max():
                continue
            if chart.high[left.bar + 1:right].max() > max(rim, left.price):
                continue
            if (chart.close[left.bar + 1:right - 4] > left.price).any():
                continue  # it already broke out earlier
            edge = max(rim, left.price)
            broke = _first_break(chart, i, right + 1, lambda j: edge, True)
            end = i + 1 if broke is None else broke
            length = end - right - 1
            if not 3 <= length <= 25:
                continue
            low = float(chart.low[right + 1:end].min())
            handle = (rim - low) / depth
            middle = (bottom - left.bar) / (right - left.bar)
            if handle > 0.5 or not 0.2 <= middle <= 0.8:
                continue
            # A V spends about half its time in its lower half. A rounded cup spends about 70%.
            rounded = float((chart.close[left.bar:right + 1] < left.price - depth / 2).mean())
            if rounded < 0.5:
                continue
            fit = _fit(_score(rounded, 0.45, 0.7), _score(handle, 0.55, 0.3), _score(abs(middle - 0.5), 0.35, 0.1),
                       _score(abs(rim - left.price) / depth, 0.2, 0.05))
            found.append(_finish(chart, i, name="Cup and handle", up=True, line=lambda j, e=edge: e, stop=low,
                                 height=depth, since=right + 1, start=left.bar, fit=fit,
                                 points=[(left.bar, left.price), (bottom, float(chart.low[bottom])), (right, rim),
                                         (right + 1 + int(np.argmin(chart.low[right + 1:end])), low)]))
    return _best(found)


def _runs(chart, i, kinds, count=6):
    """Recent consecutive swings matching a sequence of kinds, such as low, high, low."""
    swings = chart.swings_at(i)
    n = len(kinds)
    for k in range(max(0, len(swings) - n - count + 1), len(swings) - n + 1):
        run = swings[k:k + n]
        if [s.kind for s in run] == kinds:
            yield swings[k - 1] if k else None, run


def ascending_triangle(chart: Chart, i: int):
    """Two or more highs at the same price while the lows between them rise."""
    found = []
    for _, (l0, h1, l1, h2) in _runs(chart, i, ["low", "high", "low", "high"]):
        atr = chart.atr[h2.bar]
        length = i - l0.bar
        flat, rise = abs(h1.price - h2.price) / atr, (l1.price - l0.price) / atr
        top = max(h1.price, h2.price)
        if not 15 <= length <= 90 + EXPIRES or flat > 1 or rise < 0.75:
            continue
        broke = _first_break(chart, i, h2.bar + 1, lambda j: top, True)
        end = i + 1 if broke is None else broke
        if end <= h2.bar + 1:
            continue
        last_low = float(chart.low[h2.bar + 1:end].min())
        if last_low < l1.price:
            continue
        height = top - l0.price
        fit = _fit(_score(flat, 1.1, 0.3), _score(rise, 0.5, 2), _score((last_low - l1.price) / atr, -0.3, 0.75))
        found.append(_finish(chart, i, name="Ascending triangle", up=True, line=lambda j, t=top: t, stop=l1.price,
                             height=height, since=h2.bar + 1, start=l0.bar, fit=fit,
                             points=[(s.bar, s.price) for s in (l0, h1, l1, h2)]))
    return _best(found)


def double_bottom(chart: Chart, i: int):
    """After a fall, two lows at about the same price with a clear bounce between them."""
    found = []
    for before, (l1, h1, l2) in _runs(chart, i, ["low", "high", "low"]):
        atr = chart.atr[l2.bar]
        gap, bounce = abs(l1.price - l2.price) / atr, (h1.price - max(l1.price, l2.price)) / atr
        if before is None or not 10 <= l2.bar - l1.bar <= 90 or gap > 1.25 or bounce < 3:
            continue
        fall = (before.price - l1.price) / atr
        if fall < bounce:  # it has to reverse a decline, not sit inside an advance
            continue
        low = min(l1.price, l2.price)
        fit = _fit(_score(gap, 1.4, 0.3), _score(bounce, 2, 5), _score(fall / bounce, 0.8, 1.6))
        found.append(_finish(chart, i, name="Double bottom", up=True, line=lambda j, h=h1.price: h, stop=low,
                             height=h1.price - low, since=l2.bar + 1, start=before.bar, fit=fit,
                             points=[(s.bar, s.price) for s in (before, l1, h1, l2)]))
    return _best(found)


def head_and_shoulders(chart: Chart, i: int):
    """After a rise, three highs with the middle one highest, over a fairly level neckline."""
    found = []
    for before, (h1, l1, h2, l2, h3) in _runs(chart, i, ["high", "low", "high", "low", "high"]):
        atr = chart.atr[h3.bar]
        neck = (l1.price + l2.price) / 2
        head = h2.price - neck
        shoulders = abs(h1.price - h3.price) / head
        over = (h2.price - max(h1.price, h3.price)) / head
        tilt = abs(l1.price - l2.price) / head
        if before is None or not 15 <= h3.bar - h1.bar <= 130 or head < 4 * atr:
            continue
        if over < 0.15 or shoulders > 0.35 or tilt > 0.35 or min(h1.price, h3.price) - neck < 0.3 * head:
            continue
        if l1.price - before.price < 0.5 * head:  # it has to end an advance
            continue
        slope = (l2.price - l1.price) / (l2.bar - l1.bar)
        fit = _fit(_score(over, 0.1, 0.35), _score(shoulders, 0.4, 0.1), _score(tilt, 0.4, 0.1),
                   _score((l1.price - before.price) / head, 0.4, 1.2))
        found.append(_finish(chart, i, name="Head and shoulders", up=False,
                             line=lambda j, a=l1, m=slope: a.price + m * (j - a.bar), stop=h3.price, height=head,
                             since=h3.bar + 1, start=before.bar, fit=fit,
                             points=[(s.bar, s.price) for s in (before, h1, l1, h2, l2, h3)]))
    return _best(found)


def breakdown_retest(chart: Chart, i: int):
    """Support with two or more touches gives way, then price climbs back to it from below."""
    found = []
    for broke in range(max(60, i - 20), i):
        atr = chart.atr[broke]
        lows = [s for s in chart.swings_at(broke - 1, "low") if s.bar > broke - 120]
        for level in cluster(lows, TOLERANCE * atr):
            edge = level.low - 0.25 * atr  # a decisive close below, the first one
            if level.touches < 2 or chart.close[broke] >= edge or chart.close[broke - 1] < edge:
                continue
            if (chart.close[broke:i + 1] > level.high + 0.25 * atr).any():
                continue  # price took the level back
            after = chart.high[broke + 1:i + 1]
            back = broke + 1 + int(np.argmax(after))
            trough = broke + int(np.argmin(chart.close[broke:back + 1]))
            deepest = chart.low[broke:back + 1].min()
            if level.low - deepest < 0.75 * atr or chart.high[back] < level.low - 0.25 * chart.atr[back]:
                continue
            if back - trough < 2 or chart.high[back] - chart.close[trough] < atr:
                continue  # still falling, not climbing back
            stop = max(level.high + 0.5 * atr, float(chart.high[back]))
            stage = "retest failed" if chart.close[i] < chart.high[back] - atr and i > back else "retesting"
            surge = bool(chart.volume[broke] >= VOLUME_SURGE * chart.volume50[broke - 1])
            fit = _fit(_score(level.touches, 1, 3), _score((level.low - deepest) / atr, 0.5, 2),
                       _score(abs(chart.high[back] - level.price) / atr, 1, 0.2))
            tops = [s.price for s in chart.swings_at(broke, "high") if s.bar > broke - 120]
            target = level.price - (max(tops) - level.price) if tops else None
            if fit >= MIN_FIT:
                found.append(Pattern("Breakdown retest", "bearish", stage, fit, level.price, stop,
                                     target if target and target > 0 else None, level.last_bar,
                                     ((level.last_bar, level.price), (broke, float(chart.close[broke])),
                                      (back, float(chart.high[back]))), surge))
    return _best(found)


def trading_range(chart: Chart, i: int):
    """At least two highs and two lows holding the same ceiling and floor."""
    found = []
    for _, run in _runs(chart, i, ["low", "high", "low", "high"]):
        found.append(_range(chart, i, run))
    for _, run in _runs(chart, i, ["high", "low", "high", "low"]):
        found.append(_range(chart, i, run))
    return _best(found)


def _range(chart, i, run):
    highs, lows = [s for s in run if s.kind == "high"], [s for s in run if s.kind == "low"]
    atr, last = chart.atr[run[-1].bar], run[-1].bar
    top, floor = max(s.price for s in highs), min(s.price for s in lows)
    height = top - floor
    loose = max(abs(highs[0].price - highs[1].price), abs(lows[0].price - lows[1].price)) / height
    if not 15 <= last - run[0].bar <= 130 or height < 3 * atr or loose > 0.25:
        return None
    fit = _fit(_score(loose, 0.3, 0.08), _score(last - run[0].bar, 10, 35))
    shape = dict(name="Range", since=last + 1, start=run[0].bar, height=height, fit=fit, points=[(s.bar, s.price) for s in run])
    if last == i or fit < MIN_FIT:
        return None
    up = _first_break(chart, i, last + 1, lambda j: top, True)
    down = _first_break(chart, i, last + 1, lambda j: floor, False)
    if up is None and down is None:
        return Pattern("Range", "neutral", "forming", fit, top, floor, None, run[0].bar, tuple(shape["points"]))
    rising = down is None or (up is not None and up < down)
    return _finish(chart, i, up=rising, line=(lambda j: top) if rising else (lambda j: floor),
                   stop=floor if rising else top, **shape)


DETECTORS = (bull_flag, cup_and_handle, ascending_triangle, double_bottom, head_and_shoulders, breakdown_retest,
             trading_range)
ACTIVE = {"breaking out", "breaking down", "retesting", "retest failed"}


def patterns(chart: Chart, i: int) -> list[Pattern]:
    """Every pattern present at bar i, most relevant first. An empty list means no clear pattern."""
    if i < 60 or not np.isfinite(chart.atr[i]):
        return []
    found = [p for p in (detect(chart, i) for detect in DETECTORS) if p]
    # A pattern in play matters more than one still forming; a plain range explains the least.
    return sorted(found, key=lambda p: -(p.fit + 15 * (p.stage in ACTIVE) - 20 * (p.name == "Range")))
