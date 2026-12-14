import pytest

from core.metrics import (
    hit_at_k,
    hit_rate_at_k,
    latency_summary,
    mean_reciprocal_rank,
    percentile,
    reciprocal_rank,
)


def test_hit_at_k():
    assert hit_at_k(["a", "b", "c"], {"c"}, k=3)
    assert not hit_at_k(["a", "b", "c"], {"c"}, k=2)
    with pytest.raises(ValueError):
        hit_at_k(["a"], {"a"}, k=0)


def test_hit_rate_at_k_with_tuple_ids():
    runs = [
        ([("x.pdf", 1), ("x.pdf", 2)], {("x.pdf", 2)}),  # hit at rank 2
        ([("x.pdf", 3)], {("y.pdf", 1)}),  # miss
    ]
    assert hit_rate_at_k(runs, k=1) == 0.0
    assert hit_rate_at_k(runs, k=2) == 0.5


def test_reciprocal_rank_and_mrr():
    assert reciprocal_rank(["a", "b"], {"b"}) == 0.5
    assert reciprocal_rank(["a"], {"z"}) == 0.0
    assert mean_reciprocal_rank([(["a"], {"a"}), (["a", "b"], {"b"})]) == pytest.approx(0.75)


def test_empty_runs_raise():
    with pytest.raises(ValueError):
        hit_rate_at_k([], k=1)
    with pytest.raises(ValueError):
        latency_summary([])


def test_percentile_matches_linear_interpolation():
    values = [1, 2, 3, 4]
    assert percentile(values, 0) == 1
    assert percentile(values, 50) == 2.5
    assert percentile(values, 100) == 4
    assert percentile([5], 95) == 5


def test_latency_summary():
    s = latency_summary([1.0, 3.0])
    assert s["n"] == 2
    assert s["mean_s"] == 2.0
    assert s["max_s"] == 3.0
