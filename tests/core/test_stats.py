import pytest

from core.stats import bootstrap_interval, cohens_kappa, mcnemar_exact, wilson_interval


def test_wilson_matches_reference_values():
    # Reference: Wilson 95 % interval for 8/10 is (0.490, 0.943).
    lo, hi = wilson_interval(8, 10)
    assert lo == pytest.approx(0.4902, abs=1e-4)
    assert hi == pytest.approx(0.9433, abs=1e-4)


def test_wilson_stays_inside_0_1_at_the_edges():
    assert wilson_interval(0, 10) == (0.0, pytest.approx(0.2775, abs=1e-4))
    lo, hi = wilson_interval(10, 10)
    assert hi == pytest.approx(1.0) and lo == pytest.approx(0.7225, abs=1e-4)


def test_wilson_rejects_bad_input():
    with pytest.raises(ValueError):
        wilson_interval(1, 0)
    with pytest.raises(ValueError):
        wilson_interval(5, 4)


def test_bootstrap_is_reproducible_and_contains_mean():
    values = [0.1, 0.4, 0.35, 0.8, 0.5, 0.45, 0.2, 0.9]
    a = bootstrap_interval(values, seed=1)
    assert a == bootstrap_interval(values, seed=1)
    mean = sum(values) / len(values)
    assert a[0] < mean < a[1]


def test_bootstrap_of_constant_is_a_point():
    assert bootstrap_interval([2.0, 2.0, 2.0]) == (2.0, 2.0)


def test_mcnemar_exact():
    # 5 discordant pairs, all favouring A: p = 2 * 0.5^5 = 0.0625
    r = mcnemar_exact([True] * 5 + [True, False], [False] * 5 + [True, False])
    assert (r["a_only"], r["b_only"]) == (5, 0)
    assert r["p_value"] == pytest.approx(0.0625)


def test_mcnemar_no_disagreement_and_balanced():
    assert mcnemar_exact([True, False], [True, False])["p_value"] == 1.0
    assert mcnemar_exact([True, False], [False, True])["p_value"] == 1.0
    with pytest.raises(ValueError):
        mcnemar_exact([True], [True, False])


def test_cohens_kappa_by_hand():
    # observed 0.8, expected 0.8*0.8 + 0.2*0.2 = 0.68 -> (0.8 - 0.68) / 0.32 = 0.375
    a = list("yyyyyyyynn")
    b = list("yyyyyyynyn")
    assert cohens_kappa(a, b) == pytest.approx(0.375)


def test_cohens_kappa_extremes():
    assert cohens_kappa(list("yn"), list("yn")) == pytest.approx(1.0)
    assert cohens_kappa(list("yn"), list("ny")) == pytest.approx(-1.0)
    assert cohens_kappa(list("yy"), list("yy")) == 1.0
    # A rater who always says "y" gets kappa 0 even with 80 % raw agreement.
    assert cohens_kappa(list("yyyyyyyynn"), list("yyyyyyyyyy")) == pytest.approx(0.0)
