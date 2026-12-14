"""Write data/eval/judge_set.jsonl from a project-01 results file + labels + perturbations.

Usage:  uv run python projects/06-rag-eval-dashboard/scripts/build_judge_set.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path.insert(0, str(PROJECT))

from eval_dashboard.judgeset import build_items  # noqa: E402

# The first project-01 run that saved the excerpts shown to the LLM.
SOURCE_RUN = REPO / "projects" / "01-document-qa" / "results" / "2026-12-14_2.json"
GOLDEN = REPO / "projects" / "01-document-qa" / "data" / "eval" / "golden.jsonl"
EVAL = PROJECT / "data" / "eval"


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def main() -> int:
    items = build_items(
        json.loads(SOURCE_RUN.read_text(encoding="utf-8")),
        load_jsonl(GOLDEN),
        load_jsonl(EVAL / "reference_answers.jsonl"),
        load_jsonl(EVAL / "labels_original.jsonl"),
        load_jsonl(EVAL / "perturbations.jsonl"),
    )
    out = EVAL / "judge_set.jsonl"
    with out.open("w", encoding="utf-8", newline="\n") as f:
        for item in items:
            f.write(json.dumps({"source_run": SOURCE_RUN.name, **item}, ensure_ascii=False) + "\n")

    counts = Counter((i["lang"], i["labels"]["correct"], i["labels"]["grounded"]) for i in items)
    print(f"{len(items)} items -> {out.relative_to(REPO)}")
    for (lang, correct, grounded), n in sorted(counts.items()):
        print(f"  {lang} correct={correct!s:5} grounded={grounded!s:5}: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
