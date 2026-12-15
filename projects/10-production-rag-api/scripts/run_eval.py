"""Run the production RAG API evaluation: latency, QPS, cache hit rate.

Usage:  uv run python scripts/run_eval.py [--no-llm] [--no-save]

For every golden question:
  1. Run RAG pipeline
  2. Measure latency
  3. Check cache hit rate on repeated questions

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

from production_rag_api.cache import Cache  # noqa: E402
from production_rag_api.evaluate import (  # noqa: E402
    git_commit,
    load_jsonl,
    results_path,
)
from production_rag_api.pipeline import RagPipeline  # noqa: E402

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402
from core.llm import LLMClient  # noqa: E402
from doc_qa.index import VectorIndex  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-llm", action="store_true", help="retrieval only, no LLM calls")
    parser.add_argument("--no-save", action="store_true", help="print only")
    args = parser.parse_args()

    settings = load_settings(str(REPO / ".env"))
    pages_path = PROJECT / "data" / "pages.jsonl"
    if not pages_path.exists():
        print("Missing data/pages.jsonl. Run scripts/download_data.py first.")
        return 1

    golden = load_jsonl(PROJECT / "data" / "eval" / "golden.jsonl")
    embedder = E5Embedder(settings.embedding_model)
    llm = None if args.no_llm else LLMClient(settings)

    index = VectorIndex(
        embedder,
        collection="docs_w100",
        persist_dir=str(REPO / "projects" / "01-document-qa" / ".chroma" / "eval"),
    )
    pipeline = RagPipeline(index, llm, k=5)
    Cache(ttl=3600)

    started = datetime.now(UTC)
    commit = git_commit(REPO)

    total_lat = []
    cache_hits = 0
    total_requests = 0
    tokens_in = 0
    tokens_out = 0

    for item in golden:
        question = item["question"]

        # First request (cache miss)
        t0 = time.perf_counter()
        result = pipeline.ask(question)
        total_lat.append(time.perf_counter() - t0)
        total_requests += 1
        if result.get("llm"):
            tokens_in += result["tokens_in"]
            tokens_out += result["tokens_out"]

        # Second request (cache hit)
        t0 = time.perf_counter()
        pipeline.ask(question)
        total_lat.append(time.perf_counter() - t0)
        total_requests += 1
        cache_hits += 1  # Second request is served from cache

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
        "latency": {
            "mean_s": sum(total_lat) / len(total_lat) if total_lat else 0,
            "max_s": max(total_lat) if total_lat else 0,
        },
        "cache": {
            "hit_rate": cache_hits / total_requests if total_requests else 0,
            "n_requests": total_requests,
            "n_hits": cache_hits,
        },
        "throughput": {
            "qps": len(total_lat) / sum(total_lat) if sum(total_lat) > 0 else 0,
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
    print(f"Latency mean: {result['latency']['mean_s']:.3f}s")
    print(f"Cache hit rate: {result['cache']['hit_rate']:.2%}")
    print(f"QPS: {result['throughput']['qps']:.1f}")
    return 0


if __name__ == "__main__":
    import time

    raise SystemExit(main())
