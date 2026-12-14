"""How well does an automatic grader agree with the human labels?

"Positive" = the label is True (answer correct / grounded). The costly error for an evaluator
is a *false pass*: the human said the answer is bad, the grader let it through.
"""

from __future__ import annotations

from collections.abc import Sequence

from core.stats import cohens_kappa, wilson_interval


def confusion(human: Sequence[bool], grader: Sequence[bool]) -> dict[str, int]:
    if len(human) != len(grader):
        raise ValueError("human and grader must label the same items")
    pairs = list(zip(human, grader, strict=True))
    return {
        "both_pass": sum(h and g for h, g in pairs),
        "false_pass": sum((not h) and g for h, g in pairs),
        "false_fail": sum(h and not g for h, g in pairs),
        "both_fail": sum((not h) and (not g) for h, g in pairs),
    }


def agreement_report(human: Sequence[bool], grader: Sequence[bool | None]) -> dict:
    """Agreement on the items the grader gave a verdict for (None = unreadable verdict).

    Unreadable verdicts are reported separately and also counted as disagreements in
    `accuracy_strict`, so a grader cannot look better by failing to answer.
    """
    if len(human) != len(grader):
        raise ValueError("human and grader must label the same items")
    valid = [(h, g) for h, g in zip(human, grader, strict=True) if g is not None]
    n, n_invalid = len(human), len(human) - len(valid)
    if not valid:
        return {"n": n, "n_invalid": n_invalid, "accuracy": None}
    hv, gv = [h for h, _ in valid], [g for _, g in valid]
    agree = sum(h == g for h, g in valid)
    c = confusion(hv, gv)
    negatives = c["false_pass"] + c["both_fail"]
    positives = c["both_pass"] + c["false_fail"]
    lo, hi = wilson_interval(agree, len(valid))
    return {
        "n": n,
        "n_invalid": n_invalid,
        "accuracy": agree / len(valid),
        "accuracy_ci95": [lo, hi],
        "accuracy_strict": agree / n,
        "kappa": cohens_kappa(hv, gv),
        "confusion": c,
        "false_pass_rate": c["false_pass"] / negatives if negatives else None,
        "false_fail_rate": c["false_fail"] / positives if positives else None,
    }
