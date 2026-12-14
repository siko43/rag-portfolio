"""Read saved runs from every project's results/ folder into tables the dashboard can show.

Pure functions over the JSON files: no LLM calls, no models, so the dashboard runs anywhere.
Every rate comes with a 95 % Wilson interval computed from the per-question rows.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from core.stats import mcnemar_exact, wilson_interval


@dataclass(frozen=True)
class RunInfo:
    project: str  # folder name, e.g. "01-document-qa"
    path: Path
    kind: str  # "doc_qa" | "judge"
    started_utc: str
    git_commit: str

    @property
    def label(self) -> str:
        return f"{self.project} / {self.path.name} ({self.git_commit[:7]})"


def detect_kind(run: dict) -> str | None:
    if "configs" in run:
        return "doc_qa"
    if "graders" in run:
        return "judge"
    return None


def discover_runs(repo: Path) -> list[RunInfo]:
    runs = []
    for path in sorted(repo.glob("projects/*/results/*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        kind = detect_kind(run)
        if kind is None:
            continue
        meta = run.get("meta", {})
        runs.append(
            RunInfo(
                project=path.parent.parent.name,
                path=path,
                kind=kind,
                started_utc=meta.get("started_utc", ""),
                git_commit=meta.get("git_commit", "unknown"),
            )
        )
    return runs


def rate(successes: int, n: int) -> dict:
    if n == 0:
        return {"rate": None, "lo": None, "hi": None, "n": 0}
    lo, hi = wilson_interval(successes, n)
    return {"rate": successes / n, "lo": lo, "hi": hi, "n": n}


# --- project 01 runs --------------------------------------------------------


def doc_qa_table(run: dict) -> list[dict]:
    """One row per chunk size: answer-level rates with intervals, recomputed from questions."""
    rows = []
    for c in run["configs"]:
        qs = c["questions"]
        ans = [q for q in qs if q["answerable"]]
        unans = [q for q in qs if not q["answerable"]]
        row = {
            "chunk_size": c["chunk_size_words"],
            "hit@5": rate(sum(q["vector_hit@5"] for q in ans), len(ans)),
        }
        if "answers" in c:
            row |= {
                "correct_citation": rate(sum(q["citation_correct"] for q in ans), len(ans)),
                "key_facts": rate(sum(q["key_facts_ok"] for q in ans), len(ans)),
                "refused_unanswerable": rate(sum(q["refused"] for q in unans), len(unans)),
                "refused_answerable": rate(sum(q["refused"] for q in ans), len(ans)),
            }
        rows.append(row)
    return rows


def doc_qa_compare(run_a: dict, run_b: dict, chunk_size: int, field: str = "key_facts_ok") -> dict:
    """Paired comparison of two runs on the same questions: which ones flipped, and McNemar."""

    def questions(run):
        cfg = next(c for c in run["configs"] if c["chunk_size_words"] == chunk_size)
        return {q["id"]: q for q in cfg["questions"] if q["answerable"]}

    qa, qb = questions(run_a), questions(run_b)
    shared = sorted(set(qa) & set(qb))
    a = [bool(qa[i][field]) for i in shared]
    b = [bool(qb[i][field]) for i in shared]
    flips = [
        {"id": i, "a": x, "b": y, "answer_a": qa[i]["answer"], "answer_b": qb[i]["answer"]}
        for i, x, y in zip(shared, a, b, strict=True)
        if x != y
    ]
    return {"n": len(shared), "flips": flips, "mcnemar": mcnemar_exact(a, b)}


# --- project 06 runs --------------------------------------------------------


def judge_table(run: dict, group: str = "all") -> list[dict]:
    """One row per grader and label for a subgroup such as 'all', 'lang=sv', 'type=wrong_fact'."""
    rows = []
    for name, g in run["graders"].items():
        for label, groups in g["scores"].items():
            r = groups[group]
            rows.append(
                {
                    "grader": name,
                    "label": label,
                    "n": r["n"],
                    "accuracy": r["accuracy"],
                    "ci95": r.get("accuracy_ci95"),
                    "kappa": r.get("kappa"),
                    "false_pass_rate": r.get("false_pass_rate"),
                    "invalid": r["n_invalid"],
                }
            )
    return rows


def judge_items(run: dict, only_disagreements: bool = False) -> list[dict]:
    """Per item: human labels next to every grader's verdict."""
    rows = []
    for it in run["items"]:
        row = {
            "item_id": it["item_id"],
            "lang": it["lang"],
            "kind": it["kind"],
            "type": it["perturbation_type"],
            "human": it["labels"],
            "answer": it["answer"],
            "verdicts": {n: g["verdicts"][it["item_id"]] for n, g in run["graders"].items()},
        }
        disagree = any(
            v.get(label) != it["labels"][label]
            for v in row["verdicts"].values()
            for label in it["labels"]
        )
        if disagree or not only_disagreements:
            rows.append(row)
    return rows
