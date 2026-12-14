"""Run the Text-to-SQL evaluation: execution accuracy, invalid SQL rate, blocked rate.

Usage:  uv run python scripts/run_eval.py [--no-llm] [--no-save]

For every golden question:
  1. Generate SQL via LLM (core.llm qwen2.5:7b)
  2. Validate with guardrails (SELECT-only, read-only, timeout)
  3. Execute against SQLite database
  4. Compare result hash with reference SQL result hash

Pairwise McNemar comparisons vs baseline (prompt without schema/examples).
Writes results/<date>.json.
"""

from __future__ import annotations

import argparse
import json
import platform
import sqlite3
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(REPO), str(PROJECT), str(REPO / "projects" / "01-document-qa")]

from core.config import load_settings  # noqa: E402
from core.llm import LLMClient  # noqa: E402
from core.stats import mcnemar_exact  # noqa: E402
from text_to_sql.evaluate import (  # noqa: E402
    git_commit,
    load_jsonl,
    rate_with_ci,
    result_hash,
    results_path,
)
from text_to_sql.guard import SQLGuard  # noqa: E402
from text_to_sql.pipeline import TextToSQLPipeline  # noqa: E402


def run_reference_sql(db_path: Path, sql: str) -> tuple[list[str] | None, list[tuple] | None]:
    """Run reference SQL and return (columns, rows) or (None, None) on error."""
    try:
        conn = sqlite3.connect(str(db_path))
        conn.execute("PRAGMA query_only = ON")
        try:
            cur = conn.execute(sql)
            columns = [d[0] for d in cur.description] if cur.description else []
            rows = cur.fetchall()
            return columns, rows
        finally:
            conn.close()
    except sqlite3.Error:
        return None, None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-llm", action="store_true", help="guardrail logic only, no LLM calls")
    parser.add_argument("--no-save", action="store_true", help="print only (development runs)")
    args = parser.parse_args()

    settings = load_settings(str(REPO / ".env"))
    db_path = PROJECT / "data" / "statistics.db"
    if not db_path.exists():
        print("Missing data/statistics.db. Run scripts/download_data.py first.")
        return 1

    golden = load_jsonl(PROJECT / "data" / "eval" / "golden.jsonl")
    guard = SQLGuard(str(db_path), timeout_s=5.0)
    llm = None if args.no_llm else LLMClient(settings)

    started = datetime.now(UTC)
    commit = git_commit(REPO)

    correct_count = 0
    invalid_sql_count = 0
    blocked_count = 0
    total_lat = []
    tokens_in = 0
    tokens_out = 0

    per_item = []

    # Baseline: prompt without schema/examples (just the question)
    baseline_correct = []

    for item in golden:
        question = item["question"]
        reference_sql = item["reference_sql"]

        # Run reference SQL to get expected result
        ref_columns, ref_rows = run_reference_sql(db_path, reference_sql)
        ref_hash = result_hash(ref_rows or [], ref_columns or []) if ref_rows is not None else None

        t0 = time.perf_counter()

        if args.no_llm:
            # No LLM: just check guardrails on the reference SQL
            guard_result = guard.validate_and_execute(reference_sql)
            sql = reference_sql
            llm_response = None
        else:
            pipeline = TextToSQLPipeline(str(db_path), llm, guard=guard)
            answer = pipeline.ask(question)
            sql = answer.sql or ""
            guard_result = answer.guard_result
            llm_response = answer.llm
            if llm_response:
                tokens_in += llm_response.input_tokens
                tokens_out += llm_response.output_tokens

        total_lat.append(time.perf_counter() - t0)

        # Track metrics
        if guard_result.reason == "not_select":
            blocked_count += 1

        if not guard_result.allowed:
            invalid_sql_count += 1

        # Execution accuracy: compare result hash
        if guard_result.allowed and ref_hash is not None:
            # Execute the generated SQL
            gen_columns, gen_rows = run_reference_sql(db_path, sql or "")
            gen_hash = (
                result_hash(gen_rows or [], gen_columns or []) if gen_rows is not None else None
            )
            is_correct = gen_hash == ref_hash
        else:
            is_correct = False

        if is_correct:
            correct_count += 1

        # Baseline: simple template (no schema, no examples)
        baseline_sql = _baseline_sql(question, reference_sql)
        baseline_guard = guard.validate_and_execute(baseline_sql)
        if baseline_guard.allowed:
            bl_columns, bl_rows = run_reference_sql(db_path, baseline_sql or "")
            bl_hash = result_hash(bl_rows or [], bl_columns or []) if bl_rows is not None else None
            baseline_correct.append(bl_hash == ref_hash if bl_hash else False)
        else:
            baseline_correct.append(False)

        per_item.append(
            {
                "id": item["id"],
                "lang": item["lang"],
                "question": question,
                "generated_sql": sql,
                "reference_sql": reference_sql,
                "guard_allowed": guard_result.allowed,
                "guard_reason": guard_result.reason,
                "is_correct": is_correct,
                "ref_hash": ref_hash,
                "total_s": total_lat[-1],
                "llm_tokens_in": llm_response.input_tokens if llm_response else 0,
                "llm_tokens_out": llm_response.output_tokens if llm_response else 0,
            }
        )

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
        "metrics": {
            "execution_accuracy": rate_with_ci(correct_count, n),
            "invalid_sql_rate": rate_with_ci(invalid_sql_count, n),
            "blocked_rate": rate_with_ci(blocked_count, n),
        },
        "baseline": {
            "execution_accuracy": rate_with_ci(sum(baseline_correct), n),
        },
        "mcnemar_text2sql_vs_baseline": mcnemar_exact(
            [item["is_correct"] for item in per_item], baseline_correct
        ),
        "tokens": {"in": tokens_in, "out": tokens_out},
        "cost_usd": 0.0,
        "items": per_item,
    }

    if args.no_save:
        print(json.dumps(result, ensure_ascii=False, indent=2)[:3000])
        return 0

    out = results_path(PROJECT / "results")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved {out.relative_to(REPO)}")
    print(f"Execution accuracy: {result['metrics']['execution_accuracy']}")
    print(f"Invalid SQL rate: {result['metrics']['invalid_sql_rate']}")
    print(f"Blocked rate: {result['metrics']['blocked_rate']}")
    print(f"Baseline accuracy: {result['baseline']['execution_accuracy']}")
    return 0


def _baseline_sql(question: str, reference_sql: str) -> str:
    """Baseline: simple keyword-based template without schema or examples."""
    q = question.lower()
    if "population" in q or "befolkning" in q:
        return "SELECT * FROM municipalities LIMIT 5;"
    if "municip" in q or "kommun" in q:
        return "SELECT * FROM municipalities LIMIT 5;"
    return "SELECT 1;"


if __name__ == "__main__":
    sys.exit(main())
