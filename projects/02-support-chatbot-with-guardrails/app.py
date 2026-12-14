"""Streamlit demo for the support chatbot with guardrails.

Run:  uv run streamlit run projects/02-support-chatbot-with-guardrails/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(REPO), str(PROJECT)]

from support_bot.chat import ChatPipeline  # noqa: E402
from support_bot.kb import build_kb  # noqa: E402


class EchoLLM:
    """Fallback when no Ollama is running: shows what would be sent to the model."""

    def chat(self, messages, system=None, temperature=0.0, max_tokens=512, tag=""):
        class R:
            text = "[Demo-läge: ingen LLM ansluten. Systemprompt och utdrag visas nedan.]"
            input_tokens = 0
            output_tokens = 0
            cost_usd = 0.0

        return R()


st.set_page_config(page_title="Support chatbot med skydd", page_icon="\u26a0")
st.title("Support chatbot med skydd (guardrails)")
st.caption("Svarar på frågor om skuld, skuldsanering och överskuldsättning (SOU 2026:43).")

pages_path = PROJECT / "data" / "pages.jsonl"
if not pages_path.exists():
    st.error("Kunskapsbasen är inte byggd. Kör `scripts/download_data.py` först.")
    st.stop()

if "pipe" not in st.session_state:
    kb = build_kb(pages_path)
    st.session_state.pipe = ChatPipeline(kb, EchoLLM(), k=5, min_score=0.15)
    st.session_state.messages = []

pipe = st.session_state.pipe

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])
        if msg.get("decision"):
            st.caption(f"Beslut: {msg['decision']} ({msg.get('reason', '')})")
        if msg.get("citations"):
            with st.expander("Källor"):
                for c in msg["citations"]:
                    st.write(f"[{c['n']}] sida {c['page']}: {c['text'][:200]}...")

if prompt := st.chat_input("Ställ en fråga om skuld eller skuldsanering"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.write(prompt)

    turn = pipe.ask(prompt)
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": turn.content,
            "decision": turn.decision.kind if turn.decision else None,
            "reason": turn.decision.reason if turn.decision else None,
            "citations": turn.citations,
        }
    )
    with st.chat_message("assistant"):
        st.write(turn.content)
        if turn.decision:
            st.caption(f"Beslut: {turn.decision.kind} ({turn.decision.reason})")
        if turn.citations:
            with st.expander("Källor"):
                for c in turn.citations:
                    st.write(f"[{c['n']}] sida {c['page']}: {c['text'][:200]}...")
