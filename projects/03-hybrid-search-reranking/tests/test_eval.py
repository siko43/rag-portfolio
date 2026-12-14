"""Unit tests for evaluation helpers."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

from hybrid_search.evaluate import hit_rate_at_k, mean_reciprocal_rank, ndcg_at_k, rate_with_ci  # noqa: E402


def test_hit_rate_at_k():
    retrieved = [["a", "b", "c"], ["d", "e"], ["f", "g", "h"]]
    relevant = [{"b"}, {"x"}, {"h"}]
    assert hit_rate_at_k(retrieved, relevant, k=1) == 0.0  # none at rank 1
    assert hit_rate_at_k(retrieved, relevant, k=2) == 1 / 3  # only "b" in top-2
    assert hit_rate_at_k(retrieved, relevant, k=3) == 2 / 3  # "b" and "h" in top-3


def test_mrr():
    retrieved = [["a", "b"], ["b", "a"], ["c", "d"]]
    relevant = [{"a"}, {"a"}, {"d"}]
    # Query 1: "a" at rank 1 -> 1/1 = 1.0
    # Query 2: "a" at rank 2 -> 1/2 = 0.5
    # Query 3: "d" at rank 2 -> 1/2 = 0.5
    assert mean_reciprocal_rank(retrieved, relevant) == (1.0 + 0.5 + 0.5) / 3


def test_ndcg_at_k():
    retrieved = [["a", "b", "c"], ["d", "e"]]
    relevant = [{"a", "c"}, {"e"}]
    result = ndcg_at_k(retrieved, relevant, k=3)
    assert 0.0 <= result <= 1.0


def test_rate_with_ci():
    r = rate_with_ci(0, 10)
    assert 0.0 <= r["wilson_lo"] <= r["rate"] <= r["wilson_hi"] <= 1.0
