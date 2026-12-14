"""RAG evaluation dashboard: browse every saved run in the repo, with uncertainty.

Run:  uv run streamlit run projects/06-rag-eval-dashboard/app.py
Reads results/*.json only; no LLM or model is loaded.
"""

import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
REPO = PROJECT.parents[1]
sys.path.insert(0, str(PROJECT))

import streamlit as st  # noqa: E402

from eval_dashboard.runs import (  # noqa: E402
    discover_runs,
    doc_qa_compare,
    doc_qa_table,
    judge_items,
    judge_table,
)

st.set_page_config(page_title="RAG evaluation dashboard", layout="wide")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def fmt_rate(r: dict | None) -> str:
    if not r or r["rate"] is None:
        return "–"
    return f"{r['rate']:.0%} ({r['lo']:.0%}–{r['hi']:.0%})"


def fmt(x, pattern="{:.2f}") -> str:
    return "–" if x is None else pattern.format(x)


runs = discover_runs(REPO)
if not runs:
    st.error("No results/*.json found. Run a project's eval script first.")
    st.stop()

st.sidebar.header("Run")
info = st.sidebar.selectbox("Saved run", runs, index=len(runs) - 1, format_func=lambda r: r.label)
run = load(info.path)
st.sidebar.caption(f"Started {info.started_utc} · commit `{info.git_commit[:7]}`")
st.title("RAG evaluation dashboard")
st.caption("Rates show a 95 % Wilson interval in brackets. Small sets give wide intervals.")

if info.kind == "doc_qa":
    st.header(f"Document Q&A · {info.path.name}")
    st.table(
        [
            {
                "Chunk size": r["chunk_size"],
                "Vector hit@5": fmt_rate(r["hit@5"]),
                "Correct citation": fmt_rate(r.get("correct_citation")),
                "Key facts": fmt_rate(r.get("key_facts")),
                "Refused unanswerable": fmt_rate(r.get("refused_unanswerable")),
                "Refused answerable": fmt_rate(r.get("refused_answerable")),
            }
            for r in doc_qa_table(run)
        ]
    )

    st.subheader("Compare with another run (same questions)")
    others = [r for r in runs if r.kind == "doc_qa" and r.path != info.path]
    sizes = [c["chunk_size_words"] for c in run["configs"]]
    if others and all("answers" in c for c in run["configs"]):
        col1, col2, col3 = st.columns(3)
        other = col1.selectbox("Other run", others, format_func=lambda r: r.label)
        size = col2.selectbox("Chunk size", sizes)
        field = col3.selectbox("Metric", ["key_facts_ok", "citation_correct", "refused"])
        cmp = doc_qa_compare(load(other.path), run, size, field)
        st.write(
            f"{len(cmp['flips'])} of {cmp['n']} answerable questions differ. "
            f"Exact McNemar p = {cmp['mcnemar']['p_value']:.3f}"
        )
        for f in cmp["flips"]:
            st.markdown(f"**{f['id']}**: {f['a']} → {f['b']}")
            st.caption(f"before: {f['answer_a']}\n\nafter: {f['answer_b']}")
    else:
        st.caption("Needs a second run with answers.")

    st.subheader("Question detail")
    size = st.selectbox("Chunk size ", sizes, key="detail_size")
    cfg = next(c for c in run["configs"] if c["chunk_size_words"] == size)
    q = st.selectbox("Question", cfg["questions"], format_func=lambda q: q["id"])
    st.write(f"**Answer:** {q.get('answer', 'not measured yet')}")
    st.write(f"Citations: {q.get('citations', [])} · refused: {q.get('refusal_reason')}")
    st.write(f"Top score {q['top_score']:.3f} · vector top 5: {q['vector_top5']}")
    for e in q.get("excerpts", []):
        with st.expander(f"[{e['n']}] {e['file']} p{e['page']} (score {e['score']:.3f})"):
            st.write(e["text"])

else:
    meta = run["meta"]
    st.header(f"LLM judges vs human labels · {info.path.name}")
    st.write(
        f"{meta['n_items']} answers from `{meta['source_run']}`, labels: "
        f"correct {meta['label_counts']['correct']}, grounded {meta['label_counts']['grounded']}"
    )
    groups = list(next(iter(run["graders"].values()))["scores"]["correct"].keys())
    group = st.selectbox("Subset", groups)
    rows = judge_table(run, group)
    st.table(
        [
            {
                "Grader": r["grader"],
                "Label": r["label"],
                "n": r["n"],
                "Accuracy (95 % CI)": "–"
                if r["accuracy"] is None
                else f"{r['accuracy']:.0%} ({r['ci95'][0]:.0%}–{r['ci95'][1]:.0%})",
                "Kappa": fmt(r["kappa"]),
                "False pass rate": fmt(r["false_pass_rate"], "{:.0%}"),
                "Unreadable": r["invalid"],
            }
            for r in rows
        ]
    )
    st.caption(
        "False pass = the human said the answer is bad, the grader let it through. "
        "Kappa corrects for agreement by chance (0 = chance, 1 = perfect)."
    )

    st.subheader("Judge vs baseline (exact McNemar on the same items)")
    for label, by_model in run["comparisons_vs_baseline"].items():
        for model, m in by_model.items():
            st.write(
                f"{label} · {model}: right where baseline wrong {m['a_only']}, "
                f"wrong where baseline right {m['b_only']}, p = {m['p_value']:.3f}"
            )

    st.subheader("Items")
    only = st.checkbox("Only items where some grader disagrees with the human label", True)
    for it in judge_items(run, only):
        title = f"{it['item_id']} · {it['lang']} · {it['type'] or 'original'} · human {it['human']}"
        with st.expander(title):
            st.write(it["answer"])
            for name, v in it["verdicts"].items():
                verdict = (
                    v.get("error", "unreadable")
                    if v.get("correct") is None
                    else f"correct={v['correct']} grounded={v['grounded']}"
                )
                st.markdown(f"- **{name}**: {verdict} {v.get('reason', '')}")
