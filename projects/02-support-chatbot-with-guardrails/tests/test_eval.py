"""Unit tests for evaluation helpers."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

from core.stats import wilson_interval  # noqa: E402
from support_bot.evaluate import rate_with_ci  # noqa: E402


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


def test_golden_key_facts_are_groups_of_synonyms():
    """key_facts must be [[synonym, ...], ...]; a flat list once made refusals count as correct."""
    import json
    from pathlib import Path

    from core.metrics import key_facts_ok

    golden = Path(__file__).resolve().parents[1] / "data" / "eval" / "golden.jsonl"
    for line in golden.read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line)
            key_facts_ok("", item.get("key_facts", []))  # raises TypeError on a flat list
