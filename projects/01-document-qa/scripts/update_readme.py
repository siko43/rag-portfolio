"""Rewrite the results section of README.md from a saved run in results/.

Usage:  uv run python projects/01-document-qa/scripts/update_readme.py [results/<file>.json]
Defaults to the newest file. Only the text between the two markers is replaced.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
README = PROJECT / "README.md"
START, END = "<!-- results:start -->", "<!-- results:end -->"


def pct(x: float | None) -> str:
    return "–" if x is None else f"{x * 100:.0f}%"


def sec(x: float) -> str:
    return f"{x:.2f}"


def render(run: dict, name: str) -> str:
    m, configs = run["meta"], run["configs"]
    lines = [
        f"From [`results/{name}`](results/{name}): {m['n_golden']} golden questions "
        f"({m['n_answerable']} answerable), LLM `{m['llm_model']}` via {m['llm_provider']}, "
        f"embeddings `{m['embedding_model']}`, k = {m['answer_k']} excerpts per answer, "
        f"commit `{m['git_commit'][:7]}`, run on {m['started_utc'][:10]}.",
        "",
        "**Retrieval** (page-level: a hit means a retrieved chunk is on a page marked "
        "as containing the answer; answerable questions only)",
        "",
        "| Chunk size (words) | Chunks | Vector hit@1 | hit@3 | hit@5 | MRR "
        "| BM25 hit@1 | hit@3 | hit@5 | MRR |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in configs:
        v, b = c["retrieval"]["vector"]["all"], c["retrieval"]["bm25"]
        lines.append(
            f"| {c['chunk_size_words']} | {c['n_chunks']} | {pct(v['hit@1'])} | {pct(v['hit@3'])}"
            f" | {pct(v['hit@5'])} | {v['mrr']:.2f} | {pct(b['hit@1'])} | {pct(b['hit@3'])}"
            f" | {pct(b['hit@5'])} | {b['mrr']:.2f} |"
        )

    lines += [
        "",
        "**Vector retrieval by question language** "
        "(documents are Swedish, each with an English summary)",
        "",
        "| Chunk size | Swedish hit@1 | Swedish hit@5 | English hit@1 | English hit@5 |",
        "|---|---|---|---|---|",
    ]
    for c in configs:
        v = c["retrieval"]["vector"]
        lines.append(
            f"| {c['chunk_size_words']} | {pct(v['sv']['hit@1'])} | {pct(v['sv']['hit@5'])}"
            f" | {pct(v['en']['hit@1'])} | {pct(v['en']['hit@5'])} |"
        )

    if all("answers" in c for c in configs):
        lines += [
            "",
            "**Answers** (end-to-end; refusal threshold picked on the separate dev set)",
            "",
            "| Chunk size | Threshold | Correct citation | Key facts in answer "
            "| Refused unanswerable | Refused answerable |",
            "|---|---|---|---|---|---|",
        ]
        for c in configs:
            a = c["answers"]
            lines.append(
                f"| {c['chunk_size_words']} | {c['threshold']['value']:.3f}"
                f" | {pct(a['citation_correct_rate'])} | {pct(a['key_facts_rate'])}"
                f" | {pct(a['correct_refusal_rate'])} | {pct(a['false_refusal_rate'])} |"
            )

    lines += [
        "",
        "**Latency per question** (seconds)",
        "",
        "| Chunk size | Vector search p50 | p95 | BM25 p50 | p95 "
        "| End-to-end p50 | p95 | max | Tokens in / out |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for c in configs:
        r = c["retrieval"]
        a = c.get("answers")
        e2e = a["end_to_end_latency"] if a else None
        lines.append(
            f"| {c['chunk_size_words']} | {sec(r['vector_latency']['p50_s'])}"
            f" | {sec(r['vector_latency']['p95_s'])} | {sec(r['bm25_latency']['p50_s'])}"
            f" | {sec(r['bm25_latency']['p95_s'])}"
            + (
                f" | {sec(e2e['p50_s'])} | {sec(e2e['p95_s'])} | {sec(e2e['max_s'])}"
                f" | {a['tokens_in']:,} / {a['tokens_out']:,} |"
                if a
                else " | not measured yet | | | |"
            )
        )
    cost = [c["answers"]["cost_usd"] for c in configs if "answers" in c]
    if cost:
        total = None if any(x is None for x in cost) else sum(cost)
        shown = "unknown" if total is None else f"${total:.2f}"
        lines += ["", f"LLM cost for the whole run: {shown} ({m['llm_provider']})."]
    return "\n".join(lines)


def main() -> int:
    files = sorted((PROJECT / "results").glob("*.json"), key=lambda p: p.stat().st_mtime)
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else (files[-1] if files else None)
    if path is None:
        print("No results/*.json yet. Run scripts/run_eval.py first.")
        return 1
    run = json.loads(path.read_text(encoding="utf-8"))
    text = README.read_text(encoding="utf-8")
    if START not in text or END not in text:
        print(f"README.md is missing the {START} / {END} markers")
        return 1
    before, rest = text.split(START, 1)
    _, after = rest.split(END, 1)
    README.write_text(f"{before}{START}\n{render(run, path.name)}\n{END}{after}", encoding="utf-8")
    print(f"README results updated from {path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
