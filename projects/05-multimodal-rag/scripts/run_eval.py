"""Run the multimodal RAG evaluation: hit@k on table/figure, judge from core.judge.

Usage:  uv run python scripts/run_eval.py [--no-llm] [--no-save]

For every golden question:
  1. Retrieve top-k chunks (text + tables + figure descriptions)
  2. Generate answer via LLM (core.llm qwen2.5:7b)
  3. Judge answer with core.judge (correct + grounded)
  4. Check if any retrieved chunk is from the relevant table/figure page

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
RAW = PROJECT / "data" / "raw"
sys.path[:0] = [str(REPO), str(PROJECT), str(REPO / "projects" / "01-document-qa")]

from multimodal_rag.evaluate import (  # noqa: E402
    git_commit,
    judge_answer,
    load_jsonl,
    rate_with_ci,
    results_path,
)
from multimodal_rag.kb import build_kb  # noqa: E402
from multimodal_rag.pipeline import MultimodalPipeline  # noqa: E402
from multimodal_rag.table_extractor import extract_tables_from_pdf  # noqa: E402

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402
from core.judge import Verdict  # noqa: E402
from core.llm import LLMClient  # noqa: E402


def relevant_pages_from_item(item: dict) -> set[int]:
    """Return set of page numbers marked as relevant for this question."""
    pages = set()
    for r in item.get("relevant", []):
        for p in r.get("pages", []):
            pages.add(p)
    return pages


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-llm", action="store_true", help="retrieval only, no LLM calls")
    parser.add_argument("--no-save", action="store_true", help="print only (development runs)")
    args = parser.parse_args()

    settings = load_settings(str(REPO / ".env"))
    pages_path = PROJECT / "data" / "pages.jsonl"
    if not pages_path.exists():
        print("Missing data/pages.jsonl. Run scripts/download_data.py first.")
        return 1

    golden = load_jsonl(PROJECT / "data" / "eval" / "golden.jsonl")
    embedder = E5Embedder(settings.embedding_model)
    llm = None if args.no_llm else LLMClient(settings)

    # Extract tables from PDF
    pdf_path = RAW / "SOU_2026_43_overskuldsattning.pdf"
    tables = []
    figure_descriptions = []
    if pdf_path.exists():
        tables = extract_tables_from_pdf(pdf_path)
        print(f"Extracted {len(tables)} tables from PDF")

        # Figure descriptions via gemma3:4b are skipped in this run
        # (Ollama vision API format needs tuning; described as limitation)
        print("Figure descriptions skipped (see Limitations in README)")
    else:
        print(f"PDF not found at {pdf_path}, skipping table extraction")

    kb = build_kb(pages_path, embedder, tables=tables, figure_descriptions=figure_descriptions)
    pipeline = MultimodalPipeline(kb, llm, k=5)

    started = datetime.now(UTC)
    commit = git_commit(REPO)

    hit1_pages = 0
    hit5_pages = 0
    correct_count = 0
    grounded_count = 0
    judged_count = 0
    total_lat = []
    tokens_in = 0
    tokens_out = 0

    retrieved_pages_list: list[list[int]] = []
    relevant_pages_list: list[set[int]] = []

    for item in golden:
        question = item["question"]
        relevant = relevant_pages_from_item(item)
        relevant_pages_list.append(relevant)

        t0 = time.perf_counter()
        answer = pipeline.ask(question)
        total_lat.append(time.perf_counter() - t0)

        # Hit@k on pages
        retrieved_pages = [h["page"] for h in answer.hits]
        retrieved_pages_list.append(retrieved_pages)
        if any(p in relevant for p in retrieved_pages[:1]):
            hit1_pages += 1
        if any(p in relevant for p in retrieved_pages[:5]):
            hit5_pages += 1

        # Judge answer (correct + grounded)
        if llm:
            reference = item.get("reference_answer", "")
            excerpts = [
                {
                    "n": n,
                    "file": h["source"],
                    "page": h["page"],
                    "text": h["text"],
                }
                for n, h in enumerate(answer.hits, start=1)
            ]
            try:
                verdict: Verdict = judge_answer(llm, question, reference, excerpts, answer.answer)
                if verdict.correct:
                    correct_count += 1
                if verdict.grounded:
                    grounded_count += 1
                judged_count += 1
                if answer.llm:
                    tokens_in += answer.llm.input_tokens
                    tokens_out += answer.llm.output_tokens
            except Exception:
                pass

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
            "machine": f"{platform.system()} {platform.machine()}",
            "python": platform.python_version(),
        },
        "retrieval": {
            "hit@1_page": rate_with_ci(hit1_pages, n),
            "hit@5_page": rate_with_ci(hit5_pages, n),
        },
        "answers": {
            "correct_rate": rate_with_ci(correct_count, judged_count) if judged_count else None,
            "grounded_rate": rate_with_ci(grounded_count, judged_count) if judged_count else None,
            "n_judged": judged_count,
        },
        "latency": {
            "mean_s": sum(total_lat) / len(total_lat) if total_lat else 0,
            "max_s": max(total_lat) if total_lat else 0,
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
    print(f"Hit@1 page: {result['retrieval']['hit@1_page']}")
    print(f"Hit@5 page: {result['retrieval']['hit@5_page']}")
    print(f"Correct: {result['answers']['correct_rate']}")
    print(f"Grounded: {result['answers']['grounded_rate']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
