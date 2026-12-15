"""Evaluation metrics, written out by hand so every step can be explained.

Retrieval metrics compare a ranked list of retrieved ids with the set of ids a human
marked as relevant in the golden set. Ids can be anything hashable, e.g. a
(file, page) tuple.
"""

from __future__ import annotations

import math
import re
from collections.abc import Hashable, Sequence


def hit_at_k(retrieved: Sequence[Hashable], relevant: set, k: int) -> bool:
    """True if at least one relevant id is among the first k retrieved."""
    if k <= 0:
        raise ValueError("k must be > 0")
    return any(r in relevant for r in retrieved[:k])


def hit_rate_at_k(runs: Sequence[tuple[Sequence[Hashable], set]], k: int) -> float:
    """Share of questions with a hit in the top k. `runs` = [(retrieved, relevant), ...]."""
    if not runs:
        raise ValueError("no runs to score")
    return sum(hit_at_k(ret, rel, k) for ret, rel in runs) / len(runs)


def reciprocal_rank(retrieved: Sequence[Hashable], relevant: set) -> float:
    """1/rank of the first relevant id, 0 if none was retrieved."""
    for rank, r in enumerate(retrieved, start=1):
        if r in relevant:
            return 1.0 / rank
    return 0.0


def mean_reciprocal_rank(runs: Sequence[tuple[Sequence[Hashable], set]]) -> float:
    if not runs:
        raise ValueError("no runs to score")
    return sum(reciprocal_rank(ret, rel) for ret, rel in runs) / len(runs)


def percentile(values: Sequence[float], p: float) -> float:
    """Percentile with linear interpolation between closest ranks (same as numpy's default)."""
    if not values:
        raise ValueError("no values")
    if not 0 <= p <= 100:
        raise ValueError("p must be in [0, 100]")
    ordered = sorted(values)
    pos = (len(ordered) - 1) * p / 100
    lo, hi = math.floor(pos), math.ceil(pos)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)


def latency_summary(seconds: Sequence[float]) -> dict[str, float]:
    if not seconds:
        raise ValueError("no latencies")
    return {
        "n": len(seconds),
        "mean_s": sum(seconds) / len(seconds),
        "p50_s": percentile(seconds, 50),
        "p95_s": percentile(seconds, 95),
        "max_s": max(seconds),
    }


_REFUSAL = re.compile(r"(jag vet inte|i don't know|i do not know)", re.IGNORECASE)


def is_refusal(text: str) -> bool:
    """True if the answer is only a refusal phrase, ignoring citation marks and punctuation."""
    bare = re.sub(r"\[[\d,\s]*\]|[^\w\s']", " ", text).strip()
    return bool(_REFUSAL.fullmatch(" ".join(bare.split())))


def key_facts_ok(text: str, groups: list[list[str]]) -> bool:
    """Every group must be matched by at least one of its alternatives (case-insensitive).

    [["tre år", "3 år"], ["2028"]] means: ("tre år" or "3 år") and "2028".
    A refusal ("Jag vet inte [2].") is never correct, whatever the key facts.
    """
    for group in groups:
        # A flat list ["a", "b"] would iterate characters and match almost any text.
        if isinstance(group, str) or not isinstance(group, list | tuple):
            raise TypeError(f"key_facts must be a list of lists of strings, got {group!r}")
    if is_refusal(text):
        return False
    lowered = text.lower()
    return all(any(alt.lower() in lowered for alt in group) for group in groups)


_CITATION_MARK = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")
_NUMBER = re.compile(r"\d+")


def numbers_grounded(answer: str, excerpts: list[str]) -> bool:
    """Lexical groundedness check: every number in the answer occurs in some excerpt.

    Citation markers like [2] are ignored. A deliberately simple baseline: it catches a
    changed date or amount, but not a swapped name or an invented sentence without numbers.
    """
    numbers = set(_NUMBER.findall(_CITATION_MARK.sub("", answer)))
    found = set(_NUMBER.findall(" ".join(excerpts)))
    return numbers <= found
