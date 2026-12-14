"""Run the full evaluation and save results/<YYYY-MM-DD>.json.

Usage:  uv run python projects/01-document-qa/scripts/run_eval.py [--sizes 100 250 500] [--no-llm]

For every chunk size:
  1. build (or reuse) the vector index and a BM25 index over the same chunks;
  2. retrieval metrics on the golden set: hit rate@1/3/5 and MRR, vector vs BM25 baseline;
  3. pick the refusal threshold on the separate dev set (never on the golden set);
  4. answer every golden question end-to-end and score citations, key facts and refusals.
"""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(REPO), str(PROJECT)]

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402
from core.llm import LLMClient  # noqa: E402
from core.metrics import (  # noqa: E402
    hit_rate_at_k,
    latency_summary,
    mean_reciprocal_rank,
)
from doc_qa.answer import QAPipeline  # noqa: E402
from doc_qa.bm25 import BM25Index  # noqa: E402
from doc_qa.corpus import build_index  # noqa: E402
from doc_qa.evaluate import (  # noqa: E402
    choose_threshold,
    key_facts_ok,
    load_jsonl,
    relevant_pages,
    results_path,
)

K_VALUES = (1, 3, 5)
ANSWER_K = 5
OVERLAP_RATIO = 0.2


def git_commit() -> str:
    try:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
        dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=REPO, text=True)
        return sha + ("-dirty" if dirty.strip() else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def excerpts_shown(answer) -> list[dict]:
    """The numbered excerpts the LLM saw, so answers can be judged for groundedness later
    (project 06). Empty when gate 1 refused before any LLM call."""
    if answer.llm is None:
        return []
    return [
        {"n": n, "chunk_id": h.chunk_id, "file": h.source, "page": h.page, "score": h.score,
         "text": h.text}
        for n, h in enumerate(answer.hits, start=1)
    ]  # fmt: skip


def retrieval_metrics(runs) -> dict:
    out = {f"hit@{k}": hit_rate_at_k(runs, k) for k in K_VALUES}
    out["mrr"] = mean_reciprocal_rank(runs)
    return out


def evaluate_size(size, pdfs, golden, dev, embedder, settings, llm, use_llm) -> dict:
    overlap = int(size * OVERLAP_RATIO)
    built = build_index(
        pdfs, size, overlap, embedder, settings.embedding_model, PROJECT / ".chroma" / "eval"
    )
    print(f"[w{size}] {len(built.chunks)} chunks, index {'reused' if built.reused else 'built'}")
    bm25 = BM25Index(built.chunks)

    # --- retrieval ---------------------------------------------------------
    rows, vec_runs, bm_runs, vec_lat, bm_lat = [], {"all": []}, [], [], []
    for item in golden:
        t0 = time.perf_counter()
        hits = built.index.search(item["question"], k=max(K_VALUES))
        vec_lat.append(time.perf_counter() - t0)
        t0 = time.perf_counter()
        bm_hits = bm25.search(item["question"], k=max(K_VALUES))
        bm_lat.append(time.perf_counter() - t0)

        rel = relevant_pages(item)
        vec_ids = [(h.source, h.page) for h in hits]
        bm_ids = [(h.source, h.page) for h in bm_hits]
        if item["answerable"]:
            vec_runs["all"].append((vec_ids, rel))
            vec_runs.setdefault(item["lang"], []).append((vec_ids, rel))
            bm_runs.append((bm_ids, rel))
        rows.append(
            {
                "id": item["id"],
                "lang": item["lang"],
                "answerable": item["answerable"],
                "top_score": hits[0].score if hits else None,
                "vector_top5": [f"{s}:p{p}" for s, p in vec_ids],
                "bm25_top5": [f"{s}:p{p}" for s, p in bm_ids],
                "vector_hit@5": any(i in rel for i in vec_ids),
                "retrieval_s": vec_lat[-1],
            }
        )

    # --- threshold from the dev set ---------------------------------------
    dev_scores = {True: [], False: []}
    for item in dev:
        dev_scores[item["answerable"]].append(built.index.search(item["question"], k=1)[0].score)
    threshold = choose_threshold(dev_scores[True], dev_scores[False])

    result = {
        "chunk_size_words": size,
        "overlap_words": overlap,
        "n_chunks": len(built.chunks),
        "index_build_s": None if built.reused else built.build_s,
        "retrieval": {
            "vector": {lang: retrieval_metrics(r) for lang, r in vec_runs.items()},
            "bm25": retrieval_metrics(bm_runs),
            "vector_latency": latency_summary(vec_lat),
            "bm25_latency": latency_summary(bm_lat),
        },
        "threshold": {
            "value": threshold,
            "dev_answerable_scores": dev_scores[True],
            "dev_unanswerable_scores": dev_scores[False],
        },
        "questions": rows,
    }
    if not use_llm:
        return result

    # --- end-to-end answers -----------------------------------------------
    pipeline = QAPipeline(built.index, llm, k=ANSWER_K, min_score=threshold)
    total_lat, tokens_in, tokens_out, costs = [], 0, 0, []
    for row, item in zip(rows, golden, strict=True):
        a = pipeline.ask(item["question"])
        rel = relevant_pages(item)
        cited = {(c.source, c.page) for c in a.citations}
        total_lat.append(a.total_s)
        if a.llm:
            tokens_in += a.llm.input_tokens
            tokens_out += a.llm.output_tokens
            costs.append(a.llm.cost_usd)
        row.update(
            {
                "answer": a.text,
                "refused": a.refused,
                "refusal_reason": a.refusal_reason,
                "citations": [f"{c.source}:p{c.page}" for c in a.citations],
                "citation_correct": bool(cited & rel),
                "key_facts_ok": (not a.refused) and key_facts_ok(a.text, item["key_facts"]),
                "total_s": a.total_s,
                "excerpts": excerpts_shown(a),
            }
        )

    ans = [r for r in rows if r["answerable"]]
    unans = [r for r in rows if not r["answerable"]]
    reasons = {}
    for r in rows:
        if r["refused"]:
            reasons[r["refusal_reason"]] = reasons.get(r["refusal_reason"], 0) + 1
    result["answers"] = {
        "citation_correct_rate": sum(r["citation_correct"] for r in ans) / len(ans),
        "key_facts_rate": sum(r["key_facts_ok"] for r in ans) / len(ans),
        "false_refusal_rate": sum(r["refused"] for r in ans) / len(ans),
        "correct_refusal_rate": sum(r["refused"] for r in unans) / len(unans),
        "refusal_reasons": reasons,
        "end_to_end_latency": latency_summary(total_lat),
        "llm_calls": len(costs),
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost_usd": None if any(c is None for c in costs) else sum(costs),
    }
    return result


def print_summary(configs) -> None:
    print("\nsize | vec hit@1 hit@3 hit@5  MRR | bm25 hit@5  MRR | cite  facts  refuse+ refuse-")
    for c in configs:
        v, b = c["retrieval"]["vector"]["all"], c["retrieval"]["bm25"]
        line = (
            f"{c['chunk_size_words']:>4} |     {v['hit@1']:.2f}  {v['hit@3']:.2f}  {v['hit@5']:.2f}"
            f"  {v['mrr']:.2f} |       {b['hit@5']:.2f}  {b['mrr']:.2f} |"
        )
        if "answers" in c:
            a = c["answers"]
            line += (
                f" {a['citation_correct_rate']:.2f}  {a['key_facts_rate']:.2f}"
                f"   {a['correct_refusal_rate']:.2f}    {a['false_refusal_rate']:.2f}"
            )
        print(line)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sizes", type=int, nargs="+", default=[100, 250, 500])
    parser.add_argument("--no-llm", action="store_true", help="retrieval metrics only")
    parser.add_argument("--no-save", action="store_true", help="print only (development runs)")
    args = parser.parse_args()

    settings = load_settings(str(REPO / ".env"))
    manifest = json.loads((PROJECT / "data" / "sources.json").read_text(encoding="utf-8"))
    pdfs = [PROJECT / "data" / "raw" / d["file"] for d in manifest["documents"]]
    missing = [p.name for p in pdfs if not p.exists()]
    if missing:
        print(f"Missing PDFs {missing}. Run scripts/download_data.py first.")
        return 1

    golden = load_jsonl(PROJECT / "data" / "eval" / "golden.jsonl")
    dev = load_jsonl(PROJECT / "data" / "eval" / "dev.jsonl")
    embedder = E5Embedder(settings.embedding_model)
    llm = None if args.no_llm else LLMClient(settings)

    started = datetime.now(UTC)
    commit = git_commit()  # record the code that runs, not the code at the end of the run
    configs = [
        evaluate_size(s, pdfs, golden, dev, embedder, settings, llm, not args.no_llm)
        for s in args.sizes
    ]
    run = {
        "meta": {
            "started_utc": started.isoformat(timespec="seconds"),
            "duration_s": (datetime.now(UTC) - started).total_seconds(),
            "git_commit": commit,
            "llm_provider": None if args.no_llm else settings.llm_provider,
            "llm_model": None if args.no_llm else settings.llm_model,
            "embedding_model": settings.embedding_model,
            "answer_k": ANSWER_K,
            "n_golden": len(golden),
            "n_answerable": sum(i["answerable"] for i in golden),
            "n_dev": len(dev),
            "documents": [d["designation"] for d in manifest["documents"]],
            "machine": f"{platform.system()} {platform.machine()}",
            "python": platform.python_version(),
        },
        "configs": configs,
    }
    print_summary(configs)
    for c in configs:
        t = c["threshold"]
        print(
            f"w{c['chunk_size_words']}: threshold {t['value']:.3f} | dev answerable "
            f"{[round(s, 3) for s in t['dev_answerable_scores']]} | dev unanswerable "
            f"{[round(s, 3) for s in t['dev_unanswerable_scores']]}"
        )
    if args.no_save:
        return 0
    out = results_path(PROJECT / "results")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved {out.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
