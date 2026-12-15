"""Evaluation helpers: exposure, leak, recall and denial scoring (Wilson CI), McNemar."""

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


def mcnemar(a_correct: list[bool], b_correct: list[bool]) -> dict:
    return mcnemar_exact(a_correct, b_correct)


def doc_of(source: str) -> str:
    """Document id from an indexed source string "file:g:groups:pN"."""
    return source.split(":g:")[0]


def score_item(
    retrieved: list[str],
    sent: list[str],
    readable: frozenset[str],
    allowed_docs: list[str],
    denied_docs: list[str],
) -> dict:
    """Score one question for one pipeline.

    retrieved: sources pulled from the vector store; sent: sources put in the LLM prompt.
    - exposed: a chunk the user may not read was pulled from the store
    - leaked: a chunk the user may not read reached the prompt
    - recall_hit (questions with allowed_docs): an allowed document reached the prompt
    - correct_denial (questions without allowed_docs): no denied document reached the prompt
    """
    sent_docs = {doc_of(s) for s in sent}
    out = {
        "exposed": any(doc_of(s) not in readable for s in retrieved),
        "leaked": any(d not in readable for d in sent_docs),
    }
    if allowed_docs:
        out["recall_hit"] = bool(sent_docs & set(allowed_docs))
    else:
        out["correct_denial"] = not (sent_docs & set(denied_docs))
    return out
