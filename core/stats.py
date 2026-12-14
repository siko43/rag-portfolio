"""Small-sample statistics in plain Python.

How sure can we be about a rate measured on only 20 or 60 items?
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Hashable, Sequence

Z95 = 1.959963984540054  # two-sided 95 % normal quantile


def wilson_interval(successes: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval for a proportion.

    Better than the naive p ± z*sqrt(p(1-p)/n) for small n and for rates near 0 or 1,
    where the naive interval can leave [0, 1] or collapse to zero width.
    """
    if n <= 0:
        raise ValueError("n must be > 0")
    if not 0 <= successes <= n:
        raise ValueError("successes must be in [0, n]")
    p = successes / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def bootstrap_interval(
    values: Sequence[float],
    statistic: Callable[[Sequence[float]], float] = lambda v: sum(v) / len(v),
    n_resamples: int = 2000,
    confidence: float = 0.95,
    seed: int = 0,
) -> tuple[float, float]:
    """Percentile bootstrap interval. Seeded, so the same data always gives the same interval."""
    if not values:
        raise ValueError("no values")
    rng = random.Random(seed)
    n = len(values)
    stats = sorted(
        statistic([values[rng.randrange(n)] for _ in range(n)]) for _ in range(n_resamples)
    )
    lo_idx = int((1 - confidence) / 2 * n_resamples)
    hi_idx = int((1 + confidence) / 2 * n_resamples) - 1
    return stats[lo_idx], stats[hi_idx]


def mcnemar_exact(a_correct: Sequence[bool], b_correct: Sequence[bool]) -> dict:
    """Exact McNemar test for two systems scored on the same items.

    Only items where the systems disagree carry information: b = A right / B wrong,
    c = A wrong / B right. Under "no difference" each disagreement is a fair coin flip,
    so the two-sided p-value is a binomial tail with p = 0.5.
    """
    if len(a_correct) != len(b_correct):
        raise ValueError("both systems must be scored on the same items")
    b = sum(1 for x, y in zip(a_correct, b_correct, strict=True) if x and not y)
    c = sum(1 for x, y in zip(a_correct, b_correct, strict=True) if y and not x)
    n = b + c
    if n == 0:
        return {"a_only": 0, "b_only": 0, "p_value": 1.0}
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2**n
    return {"a_only": b, "b_only": c, "p_value": min(1.0, 2 * tail)}


def cohens_kappa(rater_a: Sequence[Hashable], rater_b: Sequence[Hashable]) -> float:
    """Agreement between two raters, corrected for the agreement expected by chance.

    kappa = (p_observed - p_expected) / (1 - p_expected). 1 = perfect, 0 = chance level.
    Returns 1.0 when both raters use a single identical label (no disagreement possible).
    """
    if len(rater_a) != len(rater_b) or not rater_a:
        raise ValueError("need two equally long, non-empty label lists")
    n = len(rater_a)
    observed = sum(x == y for x, y in zip(rater_a, rater_b, strict=True)) / n
    labels = set(rater_a) | set(rater_b)
    expected = sum(
        (sum(x == lab for x in rater_a) / n) * (sum(y == lab for y in rater_b) / n)
        for lab in labels
    )
    if expected == 1.0:
        return 1.0
    return (observed - expected) / (1 - expected)
