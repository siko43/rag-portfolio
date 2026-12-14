"""Evaluation helpers: hit@k, MRR, nDCG@10, Wilson intervals, McNemar, result saving."""

from __future__ import annotations

import json
import subprocess
from datetime import date
from pathlib import Path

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


def hit_rate_at_k(retrieved_ids: list[list[str]], relevant_ids: list[set[str]], k: int) -> float:
    if not retrieved_ids:
        return 0.0
    hits = sum(
        1
        for ret, rel in zip(retrieved_ids, relevant_ids, strict=True)
        if any(r in rel for r in ret[:k])
    )
    return hits / len(retrieved_ids)


def mean_reciprocal_rank(retrieved_ids: list[list[str]], relevant_ids: list[set[str]]) -> float:
    if not retrieved_ids:
        return 0.0
    total = 0.0
    for ret, rel in zip(retrieved_ids, relevant_ids, strict=True):
        for rank, rid in enumerate(ret, start=1):
            if rid in rel:
                total += 1.0 / rank
                break
    return total / len(retrieved_ids)


def ndcg_at_k(retrieved_ids: list[list[str]], relevant_ids: list[set[str]], k: int = 10) -> float:
    """nDCG@k with binary relevance: relevant = 1, not relevant = 0."""
    if not retrieved_ids:
        return 0.0
    total_ndcg = 0.0
    for ret, rel in zip(retrieved_ids, relevant_ids, strict=True):
        dcg = 0.0
        for rank, rid in enumerate(ret[:k], start=1):
            if rid in rel:
                dcg += 1.0 / __import__("math").log2(rank + 1)
        # Ideal DCG: all relevant items at top
        idcg = sum(1.0 / __import__("math").log2(i + 2) for i in range(min(len(rel), k)))
        total_ndcg += dcg / idcg if idcg > 0 else 0.0
    return total_ndcg / len(retrieved_ids)


def mcnemar(a_correct: list[bool], b_correct: list[bool]) -> dict:
    return mcnemar_exact(a_correct, b_correct)
