"""Streamlit demo for hybrid search + reranking.

Run:  uv run streamlit run projects/03-hybrid-search-reranking/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(REPO), str(PROJECT), str(REPO / "projects" / "01-document-qa")]

from hybrid_search.hybrid import HybridPipeline  # noqa: E402
from hybrid_search.kb import build_kb  # noqa: E402

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402

st.set_page_config(page_title="Hybrid Search + Reranking", page_icon="\ud83d\udd0d")
st.title("Hybrid Search + Reranking")
st.caption(
    "BM25 + vector search fused with RRF, then cross-encoder reranked. SOU 2026:43 + SOU 2026:44."
)

pages_path = PROJECT / "data" / "pages.jsonl"
if not pages_path.exists():
    st.error("Kunskapsbasen är inte byggd. Kör `scripts/download_data.py` först.")
    st.stop()

settings = load_settings(str(REPO / ".env"))
embedder = E5Embedder(settings.embedding_model)

if "kb" not in st.session_state:
    kb = build_kb(pages_path, embedder)
    st.session_state.kb = kb
    st.session_state.pipeline = HybridPipeline(kb, embedder, k=10, rerank_top_k=10)

kb = st.session_state.kb
pipeline = st.session_state.pipeline

system = st.selectbox("Sökningssystem", ["BM25", "Vektor", "Hybrid (RRF)", "Hybrid + omrankning"])
query = st.text_input("Sökfråga (sv/en)")

if query:
    if system == "BM25":
        hits = kb.bm25.search(query, k=10)
    elif system == "Vektor":
        hits = kb.vector.search(query, k=10)
    elif system == "Hybrid (RRF)":
        hits = pipeline.search(query, k=10)
    else:
        hits = pipeline.search_and_rerank(query, k=10)

    for i, h in enumerate(hits, start=1):
        score = getattr(h, "rrf_score", getattr(h, "score", 0))
        with st.expander(f"[{i}] {h.source}, sida {h.page}  (poäng: {score:.3f})"):
            st.write(h.text[:500] + ("..." if len(h.text) > 500 else ""))
