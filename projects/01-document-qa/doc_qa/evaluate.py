"""Pure helpers for the evaluation: loading the golden set, scoring answers, picking a threshold."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

PageId = tuple[str, int]


def load_jsonl(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def relevant_pages(item: dict) -> set[PageId]:
    """{(file, page), ...} marked as containing the answer."""
    return {(r["file"], p) for r in item.get("relevant", []) for p in r["pages"]}


def key_facts_ok(text: str, groups: list[list[str]]) -> bool:
    """Every group must be matched by at least one of its alternatives (case-insensitive).

    [["tre år", "3 år"], ["2028"]] means: ("tre år" or "3 år") and "2028".
    """
    lowered = text.lower()
    return all(any(alt.lower() in lowered for alt in group) for group in groups)


def choose_threshold(answerable: list[float], unanswerable: list[float]) -> float:
    """Pick the score cut-off that best separates answerable from unanswerable questions.

    Candidates are midpoints between neighbouring observed scores. A question is let through
    when top_score >= threshold. Ties go to the lowest threshold: an unanswerable question
    that slips through still meets the prompt and citation gates (the LLM can refuse), while
    an answerable question blocked here is lost for good.
    """
    if not answerable or not unanswerable:
        raise ValueError("need scores for both answerable and unanswerable questions")
    scores = sorted(set(answerable) | set(unanswerable))
    candidates = [scores[0]] + [(a + b) / 2 for a, b in zip(scores, scores[1:], strict=False)]

    def correct(t: float) -> int:
        return sum(s >= t for s in answerable) + sum(s < t for s in unanswerable)

    best = max(correct(t) for t in candidates)
    return min(t for t in candidates if correct(t) == best)


def results_path(results_dir: str | Path, today: date | None = None) -> Path:
    """results/<YYYY-MM-DD>.json, or _2, _3... if that day already has a run. Never overwrites."""
    results_dir = Path(results_dir)
    stem = (today or date.today()).isoformat()
    path = results_dir / f"{stem}.json"
    n = 2
    while path.exists():
        path = results_dir / f"{stem}_{n}.json"
        n += 1
    return path
