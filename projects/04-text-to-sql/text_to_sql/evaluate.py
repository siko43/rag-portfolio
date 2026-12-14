"""Evaluation helpers: execution accuracy, invalid SQL rate, blocked rate, Wilson CI."""

from __future__ import annotations

import hashlib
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


def result_hash(rows: list[tuple], columns: list[str]) -> str:
    """Deterministic hash of query results for comparison."""
    data = json.dumps({"columns": columns, "rows": rows}, sort_keys=True, default=str)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def mcnemar(a_correct: list[bool], b_correct: list[bool]) -> dict:
    return mcnemar_exact(a_correct, b_correct)
