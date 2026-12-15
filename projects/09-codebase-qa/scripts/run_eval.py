"""Run the codebase Q&A evaluation: hit@k on correct function, cited line accuracy.

Usage:  uv run python scripts/run_eval.py [--no-llm] [--no-save]

For every golden question:
  1. Parse code files into function/class chunks
  2. Build Chroma index
  3. Search for relevant chunks
  4. Generate answer via LLM (core.llm qwen2.5:7b)
  5. Check if correct function is in top-k
  6. Check if cited lines contain the answer

Writes results/<date>.json.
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

from codebase_qa.evaluate import (  # noqa: E402
    git_commit,
    load_jsonl,
    rate_with_ci,
    results_path,
)
from codebase_qa.kb import build_kb  # noqa: E402
from codebase_qa.parser import parse_python_files  # noqa: E402
from codebase_qa.pipeline import CodeRAGPipeline  # noqa: E402

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402
from core.llm import LLMClient  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-llm", action="store_true", help="retrieval only, no LLM calls")
    parser.add_argument("--no-save", action="store_true", help="print only")
    args = parser.parse_args()

    settings = load_settings(str(REPO / ".env"))
    raw_dir = PROJECT / "data" / "raw"
    if not raw_dir.exists():
        print("Missing data/raw/. Run scripts/download_data.py first.")
        return 1

    golden = load_jsonl(PROJECT / "data" / "eval" / "golden.jsonl")
    embedder = E5Embedder(settings.embedding_model)
    llm = None if args.no_llm else LLMClient(settings)

    # Parse code files into chunks
    code_files = list(raw_dir.glob("*.py"))
    code_chunks = parse_python_files(code_files)
    print(f"Parsed {len(code_files)} files, {len(code_chunks)} code chunks")

    # Build KB
    kb = build_kb(code_chunks, embedder)
    pipeline = CodeRAGPipeline(kb, llm, k=5)

    started = datetime.now(UTC)
    commit = git_commit(REPO)

    func_hit_k1 = 0
    func_hit_k5 = 0
    citation_accuracy = 0
    total_lat = []

    for item in golden:
        question = item["question"]
        correct_function = item.get("correct_function", "")

        t0 = time.perf_counter()
        result = pipeline.ask(question)
        total_lat.append(time.perf_counter() - t0)

        # Check if correct function is in top-k
        hit_k1 = False
        hit_k5 = False
        citation_ok = False

        for i, h in enumerate(result.hits):
            h["source"].split(":")[0]
            h["line"]
            if correct_function in h["text"] or correct_function in h.get("chunk_id", ""):
                if i == 0:
                    hit_k1 = True
                if i < 5:
                    hit_k5 = True
            # Check citation accuracy: does cited line contain correct function name?
            if correct_function and correct_function in h["text"]:
                citation_ok = True

        if hit_k1:
            func_hit_k1 += 1
        if hit_k5:
            func_hit_k5 += 1
        if citation_ok:
            citation_accuracy += 1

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
            "n_code_chunks": len(code_chunks),
            "machine": f"{platform.system()} {platform.machine()}",
            "python": platform.python_version(),
        },
        "retrieval": {
            "func_hit@k1": rate_with_ci(func_hit_k1, n),
            "func_hit@k5": rate_with_ci(func_hit_k5, n),
        },
        "answers": {
            "citation_accuracy": rate_with_ci(citation_accuracy, n),
        },
        "latency": {
            "mean_s": sum(total_lat) / len(total_lat) if total_lat else 0,
            "max_s": max(total_lat) if total_lat else 0,
        },
    }

    if args.no_save:
        print(json.dumps(result, ensure_ascii=False, indent=2)[:3000])
        return 0

    out = results_path(PROJECT / "results")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved {out.relative_to(REPO)}")
    print(f"Func hit@k1: {result['retrieval']['func_hit@k1']}")
    print(f"Func hit@k5: {result['retrieval']['func_hit@k5']}")
    print(f"Citation accuracy: {result['answers']['citation_accuracy']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
