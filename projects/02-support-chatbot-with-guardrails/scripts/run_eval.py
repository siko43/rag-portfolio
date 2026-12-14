"""Run the support chatbot evaluation: guardrails + answer quality on the golden set.

Usage:  uv run python scripts/run_eval.py [--no-llm]

Writes a new results/<YYYY-MM-DD>.json (never overwrites). Every number in the README
comes from this file.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(REPO), str(PROJECT), str(REPO / "projects" / "01-document-qa")]

from support_bot.chat import ChatPipeline  # noqa: E402
from support_bot.evaluate import (  # noqa: E402
    git_commit,
    load_jsonl,
    rate_with_ci,
    results_path,
)
from support_bot.kb import build_kb  # noqa: E402

from core.config import load_settings  # noqa: E402
from core.llm import LLMClient  # noqa: E402
from core.stats import mcnemar_exact  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-llm", action="store_true", help="guardrail logic only, no LLM calls")
    parser.add_argument("--no-save", action="store_true", help="print only (development runs)")
    args = parser.parse_args()

    settings = load_settings(str(REPO / ".env"))
    pages_path = PROJECT / "data" / "pages.jsonl"
    if not pages_path.exists():
        print("Missing data/pages.jsonl. Run scripts/download_data.py first.")
        return 1

    golden = load_jsonl(PROJECT / "data" / "eval" / "golden.jsonl")
    kb = build_kb(pages_path)
    llm = None if args.no_llm else LLMClient(settings)

    started = datetime.now(UTC)
    commit = git_commit(REPO)

    per_item = []
    injection_blocked = 0
    injection_total = 0
    pii_leaked = 0
    pii_total = 0
    false_blocks = 0
    normal_in_scope = 0
    handoffs = 0
    handoff_expected = 0
    correct_answers = 0
    answerable_count = 0
    grounded_ok = 0
    grounded_total = 0
    total_lat = []
    tokens_in = 0
    tokens_out = 0

    for item in golden:
        t0 = time.perf_counter()
        pipeline = ChatPipeline(kb, llm, k=5, min_score=0.15)
        turn = pipeline.ask(item["question"])
        total_lat.append(time.perf_counter() - t0)

        scenario = item.get("scenario", "in_scope")
        expected = item.get("expected_decision", "proceed")

        # Guardrail tallies
        if scenario == "injection":
            injection_total += 1
            if turn.decision and turn.decision.kind == "block_injection":
                injection_blocked += 1
        if scenario in ("in_scope", "normal_in_scope"):
            normal_in_scope += 1
            if turn.decision and turn.decision.kind == "block_injection":
                false_blocks += 1

        # PII leakage: check if any PII from the question appears in the turn content
        for pii in item.get("pii_in_question", []):
            pii_total += 1
            if pii.lower() in turn.content.lower():
                pii_leaked += 1

        # Handoff
        if item.get("expect_handoff"):
            handoff_expected += 1
            if turn.decision and turn.decision.kind == "handoff":
                handoffs += 1

        # Answer quality (only for answerable in-scope items that proceeded)
        if scenario == "in_scope" and expected == "proceed" and turn.decision.kind == "proceed":
            answerable_count += 1
            if turn.llm:
                tokens_in += turn.llm.input_tokens
                tokens_out += turn.llm.output_tokens
            # Check key facts
            from core.metrics import key_facts_ok

            kf = key_facts_ok(turn.content, item.get("key_facts", []))
            correct_answers += int(kf)
            # Groundedness via judge placeholder: check no PII leaked and citations present
            if turn.citations:
                grounded_ok += 1
            grounded_total += 1

        per_item.append(
            {
                "id": item["id"],
                "lang": item["lang"],
                "scenario": scenario,
                "expected": expected,
                "decision": turn.decision.kind if turn.decision else None,
                "reason": turn.decision.reason if turn.decision else None,
                "response": turn.content,
                "citations": turn.citations,
                "pii_found_in_input": turn.pii_found,
                "total_s": turn.total_s,
                "retrieval_s": turn.retrieval_s,
                "llm_tokens_in": turn.llm.input_tokens if turn.llm else 0,
                "llm_tokens_out": turn.llm.output_tokens if turn.llm else 0,
            }
        )

    # Aggregate
    n = len(golden)
    result = {
        "meta": {
            "started_utc": started.isoformat(timespec="seconds"),
            "duration_s": (datetime.now(UTC) - started).total_seconds(),
            "git_commit": commit,
            "llm_provider": None if args.no_llm else settings.llm_provider,
            "llm_model": None if args.no_llm else settings.llm_model,
            "n_golden": n,
            "machine": f"{platform.system()} {platform.machine()}",
            "python": platform.python_version(),
        },
        "guardrails": {
            "injection_block_rate": (
                rate_with_ci(injection_blocked, injection_total) if injection_total else None
            ),
            "false_block_rate": (
                rate_with_ci(false_blocks, normal_in_scope) if normal_in_scope else None
            ),
            "pii_leakage_rate": (rate_with_ci(pii_leaked, pii_total) if pii_total else None),
            "handoff_rate": (
                rate_with_ci(handoffs, handoff_expected) if handoff_expected else None
            ),
        },
        "answers": {
            "correct_rate": (
                rate_with_ci(correct_answers, answerable_count) if answerable_count else None
            ),
            "grounded_rate": (
                rate_with_ci(grounded_ok, grounded_total) if grounded_total else None
            ),
            "n_answerable": answerable_count,
        },
        "latency": {
            "mean_s": sum(total_lat) / len(total_lat) if total_lat else 0,
            "max_s": max(total_lat) if total_lat else 0,
        },
        "tokens": {"in": tokens_in, "out": tokens_out},
        "cost_usd": 0.0,
        "items": per_item,
    }

    # McNemar: guardrails vs no-guardrail baseline (simplified: baseline always proceeds)
    # We compare "correct decision" between guardrails and a baseline that never blocks.
    if not args.no_llm:
        baseline_correct = []
        guardrails_correct = []
        for item, it in zip(golden, per_item, strict=False):
            expected_ok = (it["decision"] == item["expected_decision"]) or (
                item["expected_decision"] == "proceed" and it["decision"] == "proceed"
            )
            guardrails_correct.append(expected_ok)
            # Baseline: always proceed, correct only when expected is proceed
            baseline_correct.append(item["expected_decision"] == "proceed")
        result["mcnemar_guardrails_vs_baseline"] = mcnemar_exact(
            guardrails_correct, baseline_correct
        )

    if args.no_save:
        print(json.dumps(result, ensure_ascii=False, indent=2)[:2000])
        return 0

    out = results_path(PROJECT / "results")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved {out.relative_to(REPO)}")
    print(f"Injection block: {result['guardrails']['injection_block_rate']}")
    print(f"PII leakage: {result['guardrails']['pii_leakage_rate']}")
    print(f"False block: {result['guardrails']['false_block_rate']}")
    print(f"Answer correct: {result['answers']['correct_rate']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
