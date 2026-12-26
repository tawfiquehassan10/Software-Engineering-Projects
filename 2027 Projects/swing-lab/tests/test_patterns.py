import numpy as np
import pytest

from features.chart import Chart
from features.patterns import (ascending_triangle, breakdown_retest, bull_flag, cup_and_handle, double_bottom,
                               head_and_shoulders, patterns, trading_range)
from tests.shapes import bars_from_close, path


def chart(*steps, start=100, surge=None):
    close = path(start, *steps)
    volume = np.full(len(close), 1e6)
    if surge:
        volume[-surge:] = 3e6
    return Chart(bars_from_close(close, volume))


def look(detect, c):
    return detect(c, len(c) - 1)


FLAG = [(8, 125), (8, 120)]
arc = [100 - 20 * np.sin(np.pi * k / 50) for k in range(1, 51)]
CUP = [(30, 100)] + [(1, p) for p in arc] + [(6, 95)]
TRIANGLE = [(20, 90), (10, 110), (8, 96), (8, 110), (8, 101)]
BOTTOM = [(20, 120), (25, 90), (12, 102), (12, 90), (6, 98)]
HEAD = [(30, 130), (8, 120), (10, 140), (10, 120), (8, 130), (5, 123)]
SHELF = [(10, 110), (8, 100), (8, 110), (8, 100), (8, 110)]

SHAPES = [
    ("Bull flag", bull_flag, FLAG, 100, 127),
    ("Cup and handle", cup_and_handle, CUP, 70, 103),
    ("Ascending triangle", ascending_triangle, TRIANGLE, 100, 113),
    ("Double bottom", double_bottom, BOTTOM, 100, 105),
    ("Head and shoulders", head_and_shoulders, HEAD, 100, 116),
]


@pytest.mark.parametrize("name, detect, steps, start, beyond", SHAPES, ids=[s[0] for s in SHAPES])
def test_shape_is_found_forming_then_breaking(name, detect, steps, start, beyond):
    forming = look(detect, chart(*steps, start=start))
    assert forming and (forming.name, forming.stage) == (name, "forming") and forming.volume_confirmed is None
    done = look(detect, chart(*steps, (2, beyond), start=start, surge=2))
    assert done and done.stage in ("breaking out", "breaking down") and done.volume_confirmed
    side = 1 if done.direction == "bullish" else -1
    assert side * (done.target - done.trigger) > 0 and side * (done.trigger - done.invalidation) > 0


@pytest.mark.parametrize("name, detect, steps, start, beyond", SHAPES, ids=[s[0] for s in SHAPES])
def test_shape_disappears_once_proven_wrong_or_old(name, detect, steps, start, beyond):
    bullish = name != "Head and shoulders"
    assert look(detect, chart(*steps, (6, 60 if bullish else 145), start=start)) is None
    assert look(detect, chart(*steps, (2, beyond), (25, beyond * (1.005 if bullish else 0.995)), start=start)) is None


def test_quiet_breakout_is_marked_unconfirmed():
    assert look(bull_flag, chart(*FLAG, (2, 127))).volume_confirmed is False


def test_breakout_then_pullback_is_a_retest():
    p = look(double_bottom, chart(*BOTTOM, (3, 106), (4, 102.5)))
    assert p.stage == "retesting"


def test_flag_levels_match_the_drawing():
    p = look(bull_flag, chart(*FLAG))
    assert p.trigger == pytest.approx(125, rel=0.01) and p.invalidation == pytest.approx(120, rel=0.01)
    assert p.target == pytest.approx(150, rel=0.03)


def test_near_misses_are_rejected():
    assert look(bull_flag, chart((8, 125), (8, 105))) is None                       # gives back too much
    assert look(bull_flag, chart((60, 125), (8, 122))) is None                      # rise too slow
    assert look(cup_and_handle, chart((30, 100), (25, 80), (25, 100), (6, 82), start=70)) is None  # handle too deep
    assert look(ascending_triangle, chart((20, 96), (10, 110), (8, 96), (8, 110), (8, 97))) is None  # flat lows
    assert look(double_bottom, chart((20, 120), (25, 90), (12, 102), (12, 80), (6, 88))) is None     # lower low
    assert look(double_bottom, chart((30, 130), (6, 124), (10, 136), (10, 124), (6, 130))) is None   # no prior fall
    assert look(head_and_shoulders, chart((30, 130), (8, 120), (10, 131), (10, 120), (8, 130), (5, 123))) is None


def test_range_and_its_breaks():
    p = look(trading_range, chart(*SHELF, (4, 105)))
    assert (p.direction, p.stage) == ("neutral", "forming")
    assert p.trigger == pytest.approx(110, rel=0.01) and p.invalidation == pytest.approx(100, rel=0.01)
    up = look(trading_range, chart(*SHELF, (8, 100), (9, 113)))
    down = look(trading_range, chart(*SHELF, (9, 97)))
    assert (up.direction, down.direction) == ("bullish", "bearish")


def test_breakdown_retest_and_failure():
    broken = [*SHELF, (8, 100), (8, 110), (10, 94)]
    assert look(breakdown_retest, chart(*broken)) is None                            # no retest yet
    assert look(breakdown_retest, chart(*broken, (4, 99.5))).stage == "retesting"
    assert look(breakdown_retest, chart(*broken, (4, 99.5), (3, 95))).stage == "retest failed"
    assert look(breakdown_retest, chart(*broken, (6, 106))) is None                  # support taken back


def test_steady_or_flat_prices_have_no_pattern():
    assert patterns(chart((150, 200)), 229) == []
    assert patterns(chart((100, 100.5)), 179) == []
