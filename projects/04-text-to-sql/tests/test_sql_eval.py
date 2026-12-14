"""Unit tests for evaluation helpers."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

from text_to_sql.evaluate import rate_with_ci, result_hash  # noqa: E402


def test_rate_with_ci():
    r = rate_with_ci(0, 30)
    assert 0.0 <= r["rate"] <= 1.0
    assert 0.0 <= r["wilson_lo"] <= r["wilson_hi"] <= 1.0

    r = rate_with_ci(18, 30)
    assert r["rate"] == 0.6
    assert r["wilson_lo"] > 0.4


def test_result_hash_deterministic():
    h1 = result_hash([("a", 1), ("b", 2)], ["name", "pop"])
    h2 = result_hash([("a", 1), ("b", 2)], ["name", "pop"])
    assert h1 == h2

    h3 = result_hash([("a", 1)], ["name"])
    assert h1 != h3
