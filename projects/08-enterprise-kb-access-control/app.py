"""Streamlit demo for enterprise KB with access control.

Run:  uv run streamlit run projects/08-enterprise-kb-access-control/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(REPO), str(PROJECT)]

from enterprise_kb.auth import AuthModel  # noqa: E402
from enterprise_kb.kb import build_kb  # noqa: E402
from enterprise_kb.pipeline import AuthRAGPipeline  # noqa: E402

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402
from core.llm import LLMClient  # noqa: E402

st.set_page_config(page_title="Enterprise KB with Access Control", page_icon="\ud83d\udc51")
st.title("Enterprise KB med åtkomstkontroll")
st.caption("Behörighetsfiltrering i sökningen - obehöriga dokument returneras aldrig.")

pages_path = PROJECT / "data" / "pages.jsonl"
if not pages_path.exists():
    st.error("Kunskapsbasen är inte byggd. Kör `scripts/download_data.py` först.")
    st.stop()

settings = load_settings(str(REPO / ".env"))
embedder = E5Embedder(settings.embedding_model)
llm = LLMClient(settings)

auth = AuthModel()
auth.add_user("employee", ["employees", "sweden"])
auth.add_user("manager", ["managers", "sweden", "finance"])
auth.add_user("contractor", ["contractors"])
auth.add_user("guest", ["guests"])
auth.add_document(
    "SOU_2026_43_overskuldsattning.pdf",
    "SOU 2026:43",
    ["employees", "sweden", "managers", "finance"],
)

if "kb" not in st.session_state:
    kb = build_kb(pages_path, embedder, auth)
    st.session_state.kb = kb
    st.session_state.auth = auth

kb = st.session_state.kb
auth = st.session_state.auth

user_id = st.selectbox("Användarroll", ["employee", "manager", "contractor", "guest"])
question = st.text_input("Ställ en fråga")

if question:
    user_groups = auth.user_groups(user_id)
    pipeline = AuthRAGPipeline(kb, llm, user_groups)
    result = pipeline.ask(question, user_id)
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        st.write(result.answer)
        st.caption(f"Användare: {user_id} | Grupper: {', '.join(sorted(user_groups))}")
        if result.citations:
            with st.expander("Källor"):
                for c in result.citations:
                    st.write(f"[{c['n']}] sida {c['page']}: {c['text'][:150]}...")
