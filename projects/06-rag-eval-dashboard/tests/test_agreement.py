import pytest

from eval_dashboard.agreement import agreement_report, confusion

HUMAN = [True, True, True, False, False, False]


def test_confusion_counts():
    c = confusion(HUMAN, [True, True, False, True, False, False])
    assert c == {"both_pass": 2, "false_pass": 1, "false_fail": 1, "both_fail": 2}


def test_report_rates():
    r = agreement_report(HUMAN, [True, True, False, True, False, False])
    assert r["accuracy"] == pytest.approx(4 / 6)
    assert r["false_pass_rate"] == pytest.approx(1 / 3)
    assert r["false_fail_rate"] == pytest.approx(1 / 3)
    assert r["accuracy_ci95"][0] < r["accuracy"] < r["accuracy_ci95"][1]


def test_always_pass_grader_gets_zero_kappa():
    r = agreement_report(HUMAN, [True] * 6)
    assert r["accuracy"] == 0.5
    assert r["kappa"] == pytest.approx(0.0)
    assert r["false_pass_rate"] == 1.0


def test_unreadable_verdicts_count_against_strict_accuracy():
    r = agreement_report(HUMAN, [True, True, True, False, False, None])
    assert r["n_invalid"] == 1
    assert r["accuracy"] == 1.0
    assert r["accuracy_strict"] == pytest.approx(5 / 6)


def test_all_invalid_and_length_mismatch():
    assert agreement_report([True], [None])["accuracy"] is None
    with pytest.raises(ValueError):
        agreement_report([True], [True, False])
