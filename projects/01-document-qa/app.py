"""Streamlit UI: upload PDFs, ask questions, see answers with file + page citations.

Run:  uv run streamlit run projects/01-document-qa/app.py
"""

import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
sys.path[:0] = [str(PROJECT.parents[1]), str(PROJECT)]

import streamlit as st  # noqa: E402

from doc_qa.service import QAService, UploadError  # noqa: E402

st.set_page_config(page_title="Document Q&A with Citations", layout="wide")


@st.cache_resource
def get_service() -> QAService:
    return QAService.from_settings()


service = get_service()

with st.sidebar:
    st.header("Documents")
    uploads = st.file_uploader("Upload PDFs", type="pdf", accept_multiple_files=True)
    for f in uploads or []:
        key = f"indexed:{f.name}:{f.size}"
        if key not in st.session_state:
            with st.spinner(f"Indexing {f.name}…"):
                try:
                    info = service.add_pdf(f.name, f.getvalue())
                    st.session_state[key] = info
                    st.success(f"{info['file']}: {info['pages']} pages, {info['chunks']} chunks")
                except UploadError as exc:
                    st.session_state[key] = None
                    st.error(str(exc))
    docs = service.documents()
    st.caption(f"{len(docs)} indexed: " + (", ".join(docs) if docs else "none yet"))

st.title("Document Q&A with Citations")
st.write(
    "Answers come only from your PDFs. Every answer cites file and page, or says it doesn't know."
)

question = st.text_input("Question (Swedish or English)")
if question:
    with st.spinner("Searching and answering…"):
        answer = service.ask(question)

    if answer.refused:
        st.warning(answer.text)
        st.caption(f"Reason: {answer.refusal_reason}, best match score {answer.top_score}")
    else:
        st.markdown(answer.text)
        st.markdown("**Sources**")
        for c in answer.citations:
            st.markdown(f"- [{c.n}] `{c.source}`, page {c.page}")
    st.caption(f"{answer.total_s:.1f} s")

    with st.expander("Retrieved excerpts"):
        for n, h in enumerate(answer.hits, start=1):
            st.markdown(f"**[{n}] {h.source}, page {h.page}** (score {h.score:.3f})")
            st.write(h.text)
