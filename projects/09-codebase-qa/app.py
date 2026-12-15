"""Streamlit demo for codebase Q&A.

Run:  uv run streamlit run projects/09-codebase-qa/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(REPO), str(PROJECT)]

from codebase_qa.kb import build_kb  # noqa: E402
from codebase_qa.parser import parse_python_files  # noqa: E402
from codebase_qa.pipeline import CodeRAGPipeline  # noqa: E402

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402
from core.llm import LLMClient  # noqa: E402

st.set_page_config(page_title="Codebase Q&A", page_icon="\ud83d\udcdd")
st.title("Codebase Q&A")
st.caption("Frågor om Python-kod med AST-baserad uppdelning och fil:rad-citat.")

raw_dir = PROJECT / "data" / "raw"
if not raw_dir.exists() or not list(raw_dir.glob("*.py")):
    st.error("Ingen kod hittad. Kör `scripts/download_data.py` först.")
    st.stop()

settings = load_settings(str(REPO / ".env"))
embedder = E5Embedder(settings.embedding_model)
llm = LLMClient(settings)

if "pipeline" not in st.session_state:
    code_files = list(raw_dir.glob("*.py"))
    code_chunks = parse_python_files(code_files)
    kb = build_kb(code_chunks, embedder)
    st.session_state.pipeline = CodeRAGPipeline(kb, llm, k=5)

pipeline = st.session_state.pipeline

question = st.text_input("Ställ en fråga om koden")

if question:
    result = pipeline.ask(question)
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        st.write(result.answer)
        if result.citations:
            with st.expander("Källor (fil:rad)"):
                for c in result.citations:
                    st.write(f"[{c['n']}] {c['source']}:rad {c['line']}")
