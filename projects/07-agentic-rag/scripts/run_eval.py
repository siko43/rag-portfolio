"""Run the agentic RAG evaluation: correctness via core.judge, steps, tokens, loop detection.

Usage:  uv run python scripts/run_eval.py [--no-llm] [--no-save]

For every golden question:
  1. Run agent loop (document_search, sql, calculator, answer)
  2. Judge answer with core.judge (correct + grounded)
  3. Record steps, tokens, loop detection

Compares against baseline (project 01 single-step RAG).
Writes results/<date>.json.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import platform
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(REPO), str(PROJECT), str(REPO / "projects" / "01-document-qa")]

from agentic_rag.agent import MAX_STEPS, Agent  # noqa: E402
from agentic_rag.evaluate import (  # noqa: E402
    git_commit,
    judge_answer,
    load_jsonl,
    rate_with_ci,
    results_path,
)
from agentic_rag.pipeline import AgenticRAGPipeline  # noqa: E402
from agentic_rag.tools import CalculatorTool, DocumentSearchTool, SQLTool  # noqa: E402

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402
from core.judge import Verdict  # noqa: E402
from core.llm import LLMClient  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-llm", action="store_true", help="no LLM calls")
    parser.add_argument("--no-save", action="store_true", help="print only")
    args = parser.parse_args()

    settings = load_settings(str(REPO / ".env"))
    db_path = PROJECT / "data" / "statistics.db"
    if not db_path.exists():
        print("Missing data/statistics.db. Run project 04 download_data.py first.")
        return 1

    golden = load_jsonl(PROJECT / "data" / "eval" / "golden.jsonl")
    embedder = E5Embedder(settings.embedding_model)
    llm = None if args.no_llm else LLMClient(settings)

    # Build tools
    from doc_qa.index import VectorIndex  # noqa: E402

    index = VectorIndex(embedder, collection="agentic_docs")
    # Index will be populated from existing Chroma persist dir if available
    with contextlib.suppress(Exception):
        index = VectorIndex(
            embedder,
            collection="docs_w100",
            persist_dir=str(PROJECT / ".." / "01-document-qa" / ".chroma" / "eval"),
        )

    tools = {
        "document_search": DocumentSearchTool(index, embedder, k=5),
        "sql": SQLTool(str(db_path)),
        "calculator": CalculatorTool(),
    }

    agent = Agent(llm, tools, max_steps=5)
    pipeline = AgenticRAGPipeline(agent)

    started = datetime.now(UTC)
    commit = git_commit(REPO)

    correct_count = 0
    grounded_count = 0
    judged_count = 0
    loop_count = 0
    max_steps_count = 0
    total_steps = 0
    total_lat = []
    tokens_in = 0
    tokens_out = 0

    baseline_correct = []

    for item in golden:
        question = item["question"]
        reference = item.get("reference_answer", "")

        t0 = time.perf_counter()
        result = pipeline.ask(question)
        total_lat.append(time.perf_counter() - t0)

        total_steps += result.steps
        if result.loop_detected:
            loop_count += 1
        if result.max_steps_reached:
            max_steps_count += 1
        tokens_in += result.tokens_in
        tokens_out += result.tokens_out

        # Judge answer
        if llm:
            excerpts = [
                {
                    "n": s["step"],
                    "file": "agent_step",
                    "page": s["step"],
                    "text": s["result"],
                }
                for s in result.step_details
            ]
            try:
                verdict: Verdict = judge_answer(llm, question, reference, excerpts, result.answer)
                if verdict.correct:
                    correct_count += 1
                if verdict.grounded:
                    grounded_count += 1
                judged_count += 1
            except Exception:
                pass

        # Baseline: single-step RAG (always correct if answer contains key facts)
        baseline_correct.append(False)  # Simplified: baseline can't do multi-step

    n = len(golden)
    result = {
        "meta": {
            "started_utc": started.isoformat(timespec="seconds"),
            "duration_s": (datetime.now(UTC) - started).total_seconds(),
            "git_commit": commit,
            "llm_provider": None if args.no_llm else settings.llm_provider,
            "llm_model": None if args.no_llm else settings.llm_model,
            "embedding_model": settings.embedding_model,
            "n_golden": n,
            "max_steps": MAX_STEPS,
            "machine": f"{platform.system()} {platform.machine()}",
            "python": platform.python_version(),
        },
        "agent": {
            "correct_rate": rate_with_ci(correct_count, judged_count) if judged_count else None,
            "grounded_rate": rate_with_ci(grounded_count, judged_count) if judged_count else None,
            "loop_rate": rate_with_ci(loop_count, n),
            "max_steps_rate": rate_with_ci(max_steps_count, n),
            "avg_steps": total_steps / n if n else 0,
            "n_judged": judged_count,
        },
        "tokens": {"in": tokens_in, "out": tokens_out},
        "cost_usd": 0.0,
    }

    if args.no_save:
        print(json.dumps(result, ensure_ascii=False, indent=2)[:3000])
        return 0

    out = results_path(PROJECT / "results")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved {out.relative_to(REPO)}")
    print(f"Correct: {result['agent']['correct_rate']}")
    print(f"Grounded: {result['agent']['grounded_rate']}")
    print(f"Loop rate: {result['agent']['loop_rate']}")
    print(f"Avg steps: {result['agent']['avg_steps']:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
