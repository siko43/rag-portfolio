"""Streamlit demo for agentic RAG.

Run:  uv run streamlit run projects/07-agentic-rag/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(REPO), str(PROJECT)]

from agentic_rag.agent import Agent  # noqa: E402
from agentic_rag.pipeline import AgenticRAGPipeline  # noqa: E402
from agentic_rag.tools import CalculatorTool, DocumentSearchTool, SQLTool  # noqa: E402

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402
from core.llm import LLMClient  # noqa: E402
from doc_qa.index import VectorIndex  # noqa: E402

st.set_page_config(page_title="Agentic RAG", page_icon="\ud83e\udc9d")
st.title("Agentic RAG")
st.caption("Autonomous tool selection: document search, SQL, calculator.")

db_path = PROJECT / "data" / "statistics.db"
if not db_path.exists():
    st.error("Databasen är inte byggd. Kör projekt 04:s download_data.py först.")
    st.stop()

settings = load_settings(str(REPO / ".env"))
embedder = E5Embedder(settings.embedding_model)
llm = LLMClient(settings)

if "pipeline" not in st.session_state:
    try:
        index = VectorIndex(
            embedder,
            collection="docs_w100",
            persist_dir=str(REPO / "projects" / "01-document-qa" / ".chroma" / "eval"),
        )
    except Exception:
        index = VectorIndex(embedder, collection="agentic_docs")

    tools = {
        "document_search": DocumentSearchTool(index, embedder, k=5),
        "sql": SQLTool(str(db_path)),
        "calculator": CalculatorTool(),
    }
    agent = Agent(llm, tools, max_steps=5)
    st.session_state.pipeline = AgenticRAGPipeline(agent)

pipeline = st.session_state.pipeline

question = st.text_input("Ställ en flerstegsfråga (sv/en)")

if question:
    result = pipeline.ask(question)
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        st.write(result.answer)
        st.caption(
            f"Steg: {result.steps} | Loop: {result.loop_detected} | "
            f"Max steg: {result.max_steps_reached}"
        )
        st.caption(f"Tokens: {result.tokens_in} in / {result.tokens_out} out")
        with st.expander("Stegdetaljer"):
            for s in result.step_details:
                st.write(f"Steg {s['step']}: {s['tool']} -> {s['result'][:100]}...")
