"""Score LLM judges and simple baselines against human labels; save results/<YYYY-MM-DD>.json.

Usage:  uv run python projects/06-rag-eval-dashboard/scripts/run_eval.py [--judges qwen2.5:7b ...]
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import subprocess
import sys
from datetime import UTC, date, datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path.insert(0, str(PROJECT))

from core.config import load_settings  # noqa: E402
from core.judge import JudgeParseError, judge  # noqa: E402
from core.llm import LLMClient  # noqa: E402
from core.metrics import key_facts_ok, latency_summary, numbers_grounded  # noqa: E402
from core.stats import mcnemar_exact  # noqa: E402
from eval_dashboard.agreement import agreement_report  # noqa: E402

JUDGE_SET = PROJECT / "data" / "eval" / "judge_set.jsonl"
GOLDEN_01 = REPO / "projects" / "01-document-qa" / "data" / "eval" / "golden.jsonl"
DEFAULT_JUDGES = ["qwen2.5:7b", "qwen3:8b", "gemma3:4b"]
LABELS = ("correct", "grounded")


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def git_commit() -> str:
    try:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
        dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=REPO, text=True)
        return sha + ("-dirty" if dirty.strip() else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def results_path(today: date) -> Path:
    path = PROJECT / "results" / f"{today.isoformat()}.json"
    n = 2
    while path.exists():
        path = PROJECT / "results" / f"{today.isoformat()}_{n}.json"
        n += 1
    return path


def run_judge(model: str, items: list[dict], settings) -> dict:
    llm = LLMClient(dataclasses.replace(settings, llm_model=model, ollama_think=False))
    verdicts, latencies, tokens_in, tokens_out = {}, [], 0, 0
    for i, item in enumerate(items, start=1):
        try:
            v, resp = judge(llm, item["question"], item["reference"], item["excerpts"],
                            item["answer"])  # fmt: skip
            verdicts[item["item_id"]] = {"correct": v.correct, "grounded": v.grounded,
                                         "reason": v.reason}  # fmt: skip
        except JudgeParseError as exc:
            resp = exc.response
            verdicts[item["item_id"]] = {"correct": None, "grounded": None,
                                         "error": str(exc)[:300]}  # fmt: skip
        latencies.append(resp.latency_s)
        tokens_in += resp.input_tokens
        tokens_out += resp.output_tokens
        if i % 12 == 0:
            print(f"  {model}: {i}/{len(items)}")
    return {
        "kind": "llm",
        "model": model,
        "verdicts": verdicts,
        "latency": latency_summary(latencies),
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
    }


def run_baselines(items: list[dict]) -> dict:
    key_facts = {g["id"]: g["key_facts"] for g in load_jsonl(GOLDEN_01)}
    verdicts = {
        it["item_id"]: {
            "correct": key_facts_ok(it["answer"], key_facts[it["qid"]]),
            "grounded": numbers_grounded(it["answer"], [e["text"] for e in it["excerpts"]]),
        }
        for it in items
    }
    return {"kind": "baseline", "model": "key facts + numbers-in-excerpts", "verdicts": verdicts}


def score(items: list[dict], verdicts: dict) -> dict:
    """Agreement per label: overall and split by language, original/perturbed, error type."""
    groups = {"all": lambda it: True}
    groups |= {f"lang={x}": (lambda it, x=x: it["lang"] == x) for x in ("sv", "en")}
    groups |= {f"kind={x}": (lambda it, x=x: it["kind"] == x) for x in ("original", "perturbed")}
    groups |= {
        f"type={x}": (lambda it, x=x: it["perturbation_type"] == x)
        for x in ("wrong_fact", "unsupported_addition")
    }
    out = {}
    for label in LABELS:
        out[label] = {}
        for name, keep in groups.items():
            sub = [it for it in items if keep(it)]
            out[label][name] = agreement_report(
                [it["labels"][label] for it in sub],
                [verdicts[it["item_id"]][label] for it in sub],
            )
    return out


def agrees(items, verdicts, label) -> list[bool]:
    return [verdicts[it["item_id"]][label] == it["labels"][label] for it in items]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--judges", nargs="+", default=DEFAULT_JUDGES)
    args = parser.parse_args()

    settings = load_settings(str(REPO / ".env"))
    if settings.llm_provider != "ollama":
        print("This eval runs local Ollama judges only (paid judges need explicit approval).")
        return 1
    items = load_jsonl(JUDGE_SET)
    started, commit = datetime.now(UTC), git_commit()

    graders = {"baseline": run_baselines(items)}
    for model in args.judges:
        print(f"Judging {len(items)} items with {model}")
        graders[model] = run_judge(model, items, settings)
    for g in graders.values():
        g["scores"] = score(items, g["verdicts"])

    # Paired comparison: each judge vs the baseline, on the same items.
    comparisons = {
        label: {
            model: mcnemar_exact(
                agrees(items, graders[model]["verdicts"], label),
                agrees(items, graders["baseline"]["verdicts"], label),
            )
            for model in args.judges
        }
        for label in LABELS
    }

    run = {
        "meta": {
            "project": "06-rag-eval-dashboard",
            "started_utc": started.isoformat(timespec="seconds"),
            "duration_s": (datetime.now(UTC) - started).total_seconds(),
            "git_commit": commit,
            "judge_set": JUDGE_SET.name,
            "judge_set_sha256": hashlib.sha256(JUDGE_SET.read_bytes()).hexdigest(),
            "source_run": items[0]["source_run"],
            "n_items": len(items),
            "label_counts": {
                label: {
                    "true": sum(it["labels"][label] for it in items),
                    "false": sum(not it["labels"][label] for it in items),
                }
                for label in LABELS
            },  # fmt: skip
            "judges": args.judges,
            "ollama_think": False,
            "temperature": 0.0,
        },
        "graders": graders,
        "comparisons_vs_baseline": comparisons,
        "items": [
            {
                k: it[k]
                for k in (
                    "item_id",
                    "lang",
                    "qid",
                    "size",
                    "kind",
                    "perturbation_type",
                    "question",
                    "reference",
                    "answer",
                    "labels",
                    "note",
                )
            }
            for it in items
        ],  # fmt: skip
    }
    out = results_path(date.today())
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\ngrader          label     acc   kappa  false-pass  invalid")
    for name, g in graders.items():
        for label in LABELS:
            r = g["scores"][label]["all"]
            print(f"{name:<15} {label:<9} {r['accuracy']:.2f}  {r['kappa']:5.2f}"
                  f"  {r['false_pass_rate']:.2f}        {r['n_invalid']}")  # fmt: skip
    print(f"\nSaved {out.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
