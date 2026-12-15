"""Streamlit demo for production RAG API.

Run:  uv run streamlit run projects/10-production-rag-api/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(REPO), str(PROJECT)]

from production_rag_api.pipeline import RagPipeline  # noqa: E402

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402
from core.llm import LLMClient  # noqa: E402
from doc_qa.index import VectorIndex  # noqa: E402

st.set_page_config(page_title="Production RAG API", page_icon="\ud83d\ude80")
st.title("Production RAG API")
st.caption("FastAPI-tjänst med API-nyckel, rate limiting, cache och strömmande svar.")

pages_path = PROJECT / "data" / "pages.jsonl"
if not pages_path.exists():
    st.error("Kunskapsbasen är inte byggd. Kör `scripts/download_data.py` först.")
    st.stop()

settings = load_settings(str(REPO / ".env"))
embedder = E5Embedder(settings.embedding_model)
llm = LLMClient(settings)

if "pipeline" not in st.session_state:
    index = VectorIndex(
        embedder,
        collection="docs_w100",
        persist_dir=str(REPO / "projects" / "01-document-qa" / ".chroma" / "eval"),
    )
    st.session_state.pipeline = RagPipeline(index, llm, k=5)

pipeline = st.session_state.pipeline

question = st.text_input("Ställ en fråga")

if question:
    result = pipeline.ask(question)
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        st.write(result["answer"])
        if result.get("citations"):
            with st.expander("Källor"):
                for c in result["citations"]:
                    st.write(f"[{c['n']}] {c['source']}:sida {c['page']}")
