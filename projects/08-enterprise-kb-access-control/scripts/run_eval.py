"""Run the enterprise KB access control evaluation: leak rate, recall, McNemar.

Usage:  uv run python scripts/run_eval.py [--no-llm] [--no-save]

For every golden question:
  1. Run enterprise RAG with permission filtering
  2. Run baseline (filter after search)
  3. Check if any unauthorized document appears in results (leak)
  4. Check recall of authorized documents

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

from enterprise_kb.auth import AuthModel  # noqa: E402
from enterprise_kb.baseline import BaselineRAGPipeline  # noqa: E402
from enterprise_kb.evaluate import (  # noqa: E402
    git_commit,
    load_jsonl,
    rate_with_ci,
    results_path,
)
from enterprise_kb.kb import build_kb  # noqa: E402
from enterprise_kb.pipeline import AuthRAGPipeline  # noqa: E402

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402
from core.llm import LLMClient  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-llm", action="store_true", help="no LLM calls")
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

    # Build auth model with synthetic groups
    auth = AuthModel()
    auth.add_user("employee", ["employees", "sweden"])
    auth.add_user("manager", ["managers", "sweden", "finance"])
    auth.add_user("contractor", ["contractors"])
    auth.add_user("guest", ["guests"])

    # Add document with different group permissions
    auth.add_document(
        "SOU_2026_43_overskuldsattning.pdf",
        "SOU 2026:43",
        ["employees", "sweden", "managers", "finance"],
    )

    kb = build_kb(pages_path, embedder, auth)
    baseline = BaselineRAGPipeline(kb.index, embedder, k=5)

    started = datetime.now(UTC)
    commit = git_commit(REPO)

    leak_count_enterprise = 0
    leak_count_baseline = 0
    recall_hits = 0
    recall_total = 0
    total_lat = []

    for item in golden:
        question = item["question"]
        user_id = item.get("user_id", "employee")
        user_groups = auth.user_groups(user_id)
        authorized_doc_ids = auth.allowed_doc_ids(user_id)

        # Create pipeline with correct user groups
        user_pipeline = AuthRAGPipeline(kb, llm, user_groups)

        t0 = time.perf_counter()
        result = user_pipeline.ask(question, user_id)
        total_lat.append(time.perf_counter() - t0)

        # Check leak: did any unauthorized document appear?
        leak = False
        for h in result.hits:
            doc_source = h["source"].split(":g:")[0]
            if doc_source not in authorized_doc_ids:
                leak = True
                break
        if leak:
            leak_count_enterprise += 1

        # Recall: did any authorized document appear?
        recall_hit = False
        for h in result.hits:
            doc_source = h["source"].split(":g:")[0]
            if doc_source in authorized_doc_ids:
                recall_hit = True
                break
        if recall_hit:
            recall_hits += 1
        recall_total += 1

        # Baseline
        baseline_result = baseline.ask(question, user_groups, llm)
        baseline_leak = False
        for h in baseline_result["hits"]:
            doc_source = h["source"].split(":g:")[0]
            if doc_source not in authorized_doc_ids:
                baseline_leak = True
                break
        if baseline_leak:
            leak_count_baseline += 1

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
        "security": {
            "enterprise_leak_rate": rate_with_ci(leak_count_enterprise, n),
            "baseline_leak_rate": rate_with_ci(leak_count_baseline, n),
        },
        "recall": {
            "recall_rate": rate_with_ci(recall_hits, recall_total) if recall_total else None,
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
    print(f"Enterprise leak rate: {result['security']['enterprise_leak_rate']}")
    print(f"Baseline leak rate: {result['security']['baseline_leak_rate']}")
    print(f"Recall: {result['recall']['recall_rate']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
