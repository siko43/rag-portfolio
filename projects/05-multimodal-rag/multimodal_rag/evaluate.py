"""Evaluation helpers: hit@k on table/figure, judge from core.judge, Wilson CI."""

from __future__ import annotations

import json
import subprocess
from datetime import date
from pathlib import Path

from core.judge import Verdict, judge
from core.stats import mcnemar_exact, wilson_interval


def load_jsonl(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def results_path(results_dir: str | Path, today=None) -> Path:
    """results/<YYYY-MM-DD>.json, or _2, _3... if that day already has a run. Never overwrites."""
    results_dir = Path(results_dir)
    stem = (today or date.today()).isoformat()
    path = results_dir / f"{stem}.json"
    n = 2
    while path.exists():
        path = results_dir / f"{stem}_{n}.json"
        n += 1
    return path


def git_commit(repo: Path) -> str:
    try:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
        dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=repo, text=True)
        return sha + ("-dirty" if dirty.strip() else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def rate_with_ci(successes: int, n: int) -> dict:
    lo, hi = wilson_interval(successes, n)
    return {
        "rate": successes / n if n else 0.0,
        "n": n,
        "successes": successes,
        "wilson_lo": lo,
        "wilson_hi": hi,
    }


def hit_rate_at_k(
    retrieved_pages: list[list[int]],
    relevant_pages: list[set[int]],
    k: int,
) -> float:
    """Share of questions where at least one relevant page is in top-k."""
    if not retrieved_pages:
        return 0.0
    hits = sum(
        1
        for ret, rel in zip(retrieved_pages, relevant_pages, strict=True)
        if any(p in rel for p in ret[:k])
    )
    return hits / len(retrieved_pages)


def judge_answer(
    llm,
    question: str,
    reference: str,
    excerpts: list[dict],
    answer: str,
) -> Verdict:
    """Run the core.judge on an answer."""
    return judge(llm, question, reference, excerpts, answer)[0]


def mcnemar(a_correct: list[bool], b_correct: list[bool]) -> dict:
    return mcnemar_exact(a_correct, b_correct)
