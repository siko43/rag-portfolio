"""Run the hybrid search evaluation: BM25, vector, hybrid+RRF, hybrid+rerank.

Usage:  uv run python scripts/run_eval.py [--no-llm] [--no-save]

For every golden question:
  1. BM25 alone: hit@1, hit@5, MRR, nDCG@10, latency
  2. Vector alone: hit@1, hit@5, MRR, nDCG@10, latency
  3. Hybrid (RRF): hit@1, hit@5, MRR, nDCG@10, latency
  4. Hybrid + cross-encoder rerank: hit@1, hit@5, MRR, nDCG@10, latency

Pairwise McNemar comparisons between all systems. Results saved to results/<date>.json.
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

from hybrid_search.evaluate import (  # noqa: E402
    git_commit,
    load_jsonl,
    rate_with_ci,
    results_path,
)
from hybrid_search.hybrid import HybridPipeline  # noqa: E402
from hybrid_search.kb import build_kb  # noqa: E402

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402
from core.stats import mcnemar_exact  # noqa: E402


def relevant_pages(item: dict) -> set[tuple[str, int]]:
    """Return set of (source, page) tuples marked as relevant for this question."""
    pages = set()
    for r in item.get("relevant", []):
        for p in r["pages"]:
            pages.add((r["file"], p))
    return pages


def has_hit(retrieved: list, relevant: set[tuple[str, int]], k: int) -> bool:
    """True if any retrieved hit (within top-k) has (source, page) in relevant."""
    return any((h.source, h.page) in relevant for h in retrieved[:k])


def eval_system(
    name: str,
    retrieved_lists: list[list],
    relevant_lists: list[set[tuple[str, int]]],
    latencies: list[float],
    k_values: tuple[int, ...] = (1, 5),
) -> dict:
    result = {}
    for k in k_values:
        hits = sum(
            1
            for ret, rel in zip(retrieved_lists, relevant_lists, strict=True)
            if has_hit(ret, rel, k)
        )
        result[f"hit@{k}"] = rate_with_ci(hits, len(retrieved_lists))
    result["mrr"] = mean_reciprocal_rank_pages(retrieved_lists, relevant_lists)
    result["ndcg@10"] = ndcg_at_k_pages(retrieved_lists, relevant_lists, k=10)
    result["latency_p50"] = sorted(latencies)[len(latencies) // 2] if latencies else 0
    result["latency_p95"] = sorted(latencies)[int(len(latencies) * 0.95) - 1] if latencies else 0
    result["latency_mean"] = sum(latencies) / len(latencies) if latencies else 0
    return result


def mean_reciprocal_rank_pages(
    retrieved_lists: list[list], relevant_lists: list[set[tuple[str, int]]]
) -> float:
    if not retrieved_lists:
        return 0.0
    total = 0.0
    for ret, rel in zip(retrieved_lists, relevant_lists, strict=True):
        for rank, h in enumerate(ret, start=1):
            if (h.source, h.page) in rel:
                total += 1.0 / rank
                break
    return total / len(retrieved_lists)


def ndcg_at_k_pages(
    retrieved_lists: list[list],
    relevant_lists: list[set[tuple[str, int]]],
    k: int = 10,
) -> float:
    import math

    if not retrieved_lists:
        return 0.0
    total_ndcg = 0.0
    for ret, rel in zip(retrieved_lists, relevant_lists, strict=True):
        dcg = 0.0
        for rank, h in enumerate(ret[:k], start=1):
            if (h.source, h.page) in rel:
                dcg += 1.0 / math.log2(rank + 1)
        idcg = sum(1.0 / math.log2(i + 2) for i in range(min(len(rel), k)))
        total_ndcg += dcg / idcg if idcg > 0 else 0.0
    return total_ndcg / len(retrieved_lists)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-llm", action="store_true", help="retrieval only, no LLM")
    parser.add_argument("--no-save", action="store_true", help="print only (development runs)")
    args = parser.parse_args()

    settings = load_settings(str(REPO / ".env"))
    pages_path = PROJECT / "data" / "pages.jsonl"
    if not pages_path.exists():
        print("Missing data/pages.jsonl. Run scripts/download_data.py first.")
        return 1

    golden = load_jsonl(PROJECT / "data" / "eval" / "golden.jsonl")
    embedder = E5Embedder(settings.embedding_model)
    kb = build_kb(pages_path, embedder)
    pipeline = HybridPipeline(kb, embedder, k=10, rerank_top_k=10)

    started = datetime.now(UTC)
    commit = git_commit(REPO)

    # Per-system results
    bm25_retrieved, bm25_lat = [], []
    vec_retrieved, vec_lat = [], []
    hybrid_retrieved, hybrid_lat = [], []
    hybrid_rerank_retrieved, hybrid_rerank_lat = [], []
    relevant_lists = []

    for item in golden:
        rel = relevant_pages(item)
        relevant_lists.append(rel)

        # BM25 alone
        t0 = time.perf_counter()
        bm_hits = kb.bm25.search(item["question"], k=10)
        bm25_lat.append(time.perf_counter() - t0)
        bm25_retrieved.append(bm_hits)

        # Vector alone
        t0 = time.perf_counter()
        vec_hits = kb.vector.search(item["question"], k=10)
        vec_lat.append(time.perf_counter() - t0)
        vec_retrieved.append(vec_hits)

        # Hybrid RRF
        t0 = time.perf_counter()
        rrf_hits = pipeline.search(item["question"], k=10)
        hybrid_lat.append(time.perf_counter() - t0)
        hybrid_retrieved.append(rrf_hits)

        # Hybrid + rerank
        t0 = time.perf_counter()
        reranked = pipeline.search_and_rerank(item["question"], k=10)
        hybrid_rerank_lat.append(time.perf_counter() - t0)
        hybrid_rerank_retrieved.append(reranked)

    bm25 = eval_system("bm25", bm25_retrieved, relevant_lists, bm25_lat)
    vector = eval_system("vector", vec_retrieved, relevant_lists, vec_lat)
    hybrid = eval_system("hybrid_rrf", hybrid_retrieved, relevant_lists, hybrid_lat)
    hybrid_rerank = eval_system(
        "hybrid_rerank", hybrid_rerank_retrieved, relevant_lists, hybrid_rerank_lat
    )

    # McNemar pairwise comparisons on hit@1
    def hit1_list(retrieved):
        return [has_hit(ret, rel, 1) for ret, rel in zip(retrieved, relevant_lists, strict=True)]

    mcnemar_results = {
        "bm25_vs_vector": mcnemar_exact(hit1_list(bm25_retrieved), hit1_list(vec_retrieved)),
        "bm25_vs_hybrid": mcnemar_exact(hit1_list(bm25_retrieved), hit1_list(hybrid_retrieved)),
        "vector_vs_hybrid": mcnemar_exact(hit1_list(vec_retrieved), hit1_list(hybrid_retrieved)),
        "hybrid_vs_hybrid_rerank": mcnemar_exact(
            hit1_list(hybrid_retrieved), hit1_list(hybrid_rerank_retrieved)
        ),
    }

    run = {
        "meta": {
            "started_utc": started.isoformat(timespec="seconds"),
            "duration_s": (datetime.now(UTC) - started).total_seconds(),
            "git_commit": commit,
            "embedding_model": settings.embedding_model,
            "n_golden": len(golden),
            "n_answerable": sum(i["answerable"] for i in golden),
            "machine": f"{platform.system()} {platform.machine()}",
            "python": platform.python_version(),
        },
        "systems": {
            "bm25": bm25,
            "vector": vector,
            "hybrid_rrf": hybrid,
            "hybrid_rerank": hybrid_rerank,
        },
        "mcnemar_hit@1": mcnemar_results,
        "questions": [
            {
                "id": item["id"],
                "lang": item["lang"],
                "bm25_hit@1": has_hit(bm25_retrieved[i], relevant_lists[i], 1),
                "vector_hit@1": has_hit(vec_retrieved[i], relevant_lists[i], 1),
                "hybrid_hit@1": has_hit(hybrid_retrieved[i], relevant_lists[i], 1),
                "hybrid_rerank_hit@1": has_hit(hybrid_rerank_retrieved[i], relevant_lists[i], 1),
            }
            for i, item in enumerate(golden)
        ],
    }

    if args.no_save:
        print(json.dumps(run, ensure_ascii=False, indent=2)[:3000])
        return 0

    out = results_path(PROJECT / "results")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    bm_rate = bm25["hit@1"]["rate"]
    bm_hit5 = bm25["hit@5"]["rate"]
    bm_mrr = bm25["mrr"]
    vec_rate = vector["hit@1"]["rate"]
    vec_hit5 = vector["hit@5"]["rate"]
    vec_mrr = vector["mrr"]
    hy_rate = hybrid["hit@1"]["rate"]
    hy_hit5 = hybrid["hit@5"]["rate"]
    hy_mrr = hybrid["mrr"]
    hy_r_rate = hybrid_rerank["hit@1"]["rate"]
    hy_r_hit5 = hybrid_rerank["hit@5"]["rate"]
    hy_r_mrr = hybrid_rerank["mrr"]
    print(f"\nSaved {out.relative_to(REPO)}")
    print(f"BM25:     hit@1={bm_rate:.2%} hit@5={bm_hit5:.2%} MRR={bm_mrr:.3f}")
    print(f"Vector:   hit@1={vec_rate:.2%} hit@5={vec_hit5:.2%} MRR={vec_mrr:.3f}")
    print(f"Hybrid:   hit@1={hy_rate:.2%} hit@5={hy_hit5:.2%} MRR={hy_mrr:.3f}")
    print(f"Hybrid+R: hit@1={hy_r_rate:.2%} hit@5={hy_r_hit5:.2%} MRR={hy_r_mrr:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
