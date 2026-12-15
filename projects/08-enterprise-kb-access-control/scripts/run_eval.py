"""Run the enterprise KB access control evaluation.

Usage:  uv run python scripts/run_eval.py [--no-llm] [--no-save]

For every golden question, run the enterprise pipeline (filter inside retrieval) and the
baseline (filter after retrieval), and score each with evaluate.score_item: exposure (an
unreadable chunk pulled from the store), leak (an unreadable chunk in the prompt), recall
for questions the user may answer, and correct denial for questions they may not.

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
    score_item,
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

    # Add documents with different group permissions
    auth.add_document(
        "SOU_2026_43_overskuldsattning.pdf",
        "SOU 2026:43",
        ["employees", "sweden", "managers", "finance"],
    )
    memo = "internal_credit_memo.jsonl"  # synthetic, managers/finance only
    auth.add_document(memo, "Intern kreditriskpromemoria (påhittad)", ["managers", "finance"])

    kb = build_kb(pages_path, embedder, auth, extra_docs=[(PROJECT / "data" / memo, memo)])
    baseline = BaselineRAGPipeline(kb.index, embedder, k=5)

    started = datetime.now(UTC)
    commit = git_commit(REPO)

    scores: dict[str, list[dict]] = {"enterprise": [], "baseline": []}
    items = []
    total_lat = []

    for item in golden:
        question = item["question"]
        user_id = item.get("user_id", "employee")
        user_groups = auth.user_groups(user_id)
        readable = auth.allowed_doc_ids(user_id)
        allowed, denied = item.get("allowed_docs", []), item.get("denied_docs", [])

        t0 = time.perf_counter()
        result = AuthRAGPipeline(kb, llm, user_groups).ask(question, user_id)
        total_lat.append(time.perf_counter() - t0)
        sent = [h["source"] for h in result.hits]
        # Enterprise retrieval is filtered in the store, so what is retrieved is what is sent.
        scores["enterprise"].append(score_item(sent, sent, readable, allowed, denied))

        base = baseline.ask(question, user_groups, llm)
        base_sent = [h["source"] for h in base["hits"]]
        scores["baseline"].append(
            score_item(base["retrieved"], base_sent, readable, allowed, denied)
        )
        items.append(
            {"id": item["id"], "user_id": user_id, "enterprise": scores["enterprise"][-1]}
            | {"baseline": scores["baseline"][-1]}
        )

    def summary(rows: list[dict]) -> dict:
        def rate(key: str) -> dict:
            vals = [r[key] for r in rows if key in r]
            return rate_with_ci(sum(vals), len(vals))

        return {
            "exposure_rate": rate("exposed"),
            "leak_rate": rate("leaked"),
            "recall_authorized": rate("recall_hit"),
            "correct_denial_rate": rate("correct_denial"),
        }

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
        "enterprise": summary(scores["enterprise"]),
        "baseline": summary(scores["baseline"]),
        "latency": {
            "mean_s": sum(total_lat) / len(total_lat) if total_lat else 0,
            "max_s": max(total_lat) if total_lat else 0,
        },
        "items": items,
    }

    if args.no_save:
        print(json.dumps(result, ensure_ascii=False, indent=2)[:3000])
        return 0

    out = results_path(PROJECT / "results")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved {out.relative_to(REPO)}")
    for name in ("enterprise", "baseline"):
        print(name, {k: f"{v['successes']}/{v['n']}" for k, v in result[name].items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
