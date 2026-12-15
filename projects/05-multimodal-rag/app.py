"""Streamlit demo for multimodal RAG.

Run:  uv run streamlit run projects/05-multimodal-rag/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(REPO), str(PROJECT)]

from multimodal_rag.kb import build_kb  # noqa: E402
from multimodal_rag.pipeline import MultimodalPipeline  # noqa: E402

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402
from core.llm import LLMClient  # noqa: E402

st.set_page_config(page_title="Multimodal RAG", page_icon="\ud83d\udccb")
st.title("Multimodal RAG")
st.caption("Text + tabeller + figurer från PDF med gemma3:4b och multilingual-e5-small.")

pages_path = PROJECT / "data" / "pages.jsonl"
if not pages_path.exists():
    st.error("Kunskapsbasen är inte byggd. Kör `scripts/download_data.py` först.")
    st.stop()

settings = load_settings(str(REPO / ".env"))
embedder = E5Embedder(settings.embedding_model)
llm = LLMClient(settings)

if "kb" not in st.session_state:
    kb = build_kb(pages_path, embedder)
    st.session_state.kb = kb
    st.session_state.pipeline = MultimodalPipeline(kb, llm, k=5)

kb = st.session_state.kb
pipeline = st.session_state.pipeline

question = st.text_input("Ställ en fråga (svar kan finnas i tabell eller figur)")

if question:
    answer = pipeline.ask(question)
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        st.write(answer.answer)
        if answer.citations:
            with st.expander("Källor"):
                for c in answer.citations:
                    st.write(f"[{c['n']}] {c['source']}, sida {c['page']}: {c['text'][:150]}...")
