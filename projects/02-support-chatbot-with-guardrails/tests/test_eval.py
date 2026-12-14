"""Unit tests for evaluation helpers."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

from support_bot.evaluate import rate_with_ci  # noqa: E402

from core.stats import wilson_interval  # noqa: E402


def test_rate_with_ci_bounds():
    r = rate_with_ci(0, 10)
    assert 0.0 <= r["rate"] <= 1.0
    assert 0.0 <= r["wilson_lo"] <= r["wilson_hi"] <= 1.0

    r = rate_with_ci(10, 10)
    assert r["rate"] == 1.0
    assert r["wilson_lo"] > 0.5


def test_wilson_zero_is_not_zero_width():
    lo, hi = wilson_interval(0, 40)
    assert lo == 0.0
    assert hi > 0.0  # upper bound > 0 for "0 of 40"
