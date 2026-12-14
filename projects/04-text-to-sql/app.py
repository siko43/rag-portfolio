"""Streamlit demo for Text-to-SQL.

Run:  uv run streamlit run projects/04-text-to-sql/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(REPO), str(PROJECT)]

from core.config import load_settings  # noqa: E402
from core.llm import LLMClient  # noqa: E402
from text_to_sql.guard import SQLGuard  # noqa: E402
from text_to_sql.pipeline import TextToSQLPipeline  # noqa: E402

st.set_page_config(page_title="Text-to-SQL", page_icon="\ud83d\udccb")
st.title("Text-to-SQL")
st.caption("Natural language to SQL with guardrails (SELECT-only, read-only, timeout).")

db_path = PROJECT / "data" / "statistics.db"
if not db_path.exists():
    st.error("Databasen är inte byggd. Kör `scripts/download_data.py` först.")
    st.stop()

settings = load_settings(str(REPO / ".env"))
guard = SQLGuard(str(db_path), timeout_s=5.0)
llm = LLMClient(settings)
pipeline = TextToSQLPipeline(str(db_path), llm, guard=guard)

if "history" not in st.session_state:
    st.session_state.history = []

question = st.text_input("Ställ en fråga på svenska eller engelska")

if question:
    answer = pipeline.ask(question)
    st.session_state.history.append(answer)

    with st.chat_message("user"):
        st.write(question)

    with st.chat_message("assistant"):
        if answer.guard_result.allowed:
            st.code(answer.sql, language="sql")
            if answer.rows:
                st.write(f"**Rader:** {len(answer.rows)}")
                st.write(f"**Kolumner:** {', '.join(answer.columns)}")
                st.dataframe(answer.rows[:10])
            else:
                st.write("Inget resultat.")
        else:
            st.error(f"Blockerad: {answer.guard_result.reason}")
            st.code(answer.sql or "(ingen SQL genererad)", language="sql")
