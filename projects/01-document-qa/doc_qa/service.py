"""Glue used by both the API and the Streamlit UI: upload a PDF, ask a question."""

from __future__ import annotations

import io
from pathlib import Path

from core.config import Settings, load_settings
from core.embeddings import E5Embedder
from core.llm import LLMClient
from doc_qa.answer import Answer, ChatModel, QAPipeline
from doc_qa.index import VectorIndex
from doc_qa.pdf import read_pdf_pages

PROJECT = Path(__file__).resolve().parents[1]

# Chosen from results/2026-12-14.json: 100-word chunks scored best end-to-end, and
# 0.867 is the threshold picked on the dev set for that chunk size.
DEFAULT_CHUNK_SIZE = 100
DEFAULT_OVERLAP = 20
DEFAULT_K = 5
DEFAULT_MIN_SCORE = 0.867
MAX_UPLOAD_BYTES = 50 * 1024 * 1024


class UploadError(ValueError):
    """The uploaded file cannot be indexed."""


class QAService:
    def __init__(
        self,
        index: VectorIndex,
        llm: ChatModel,
        size: int = DEFAULT_CHUNK_SIZE,
        overlap: int = DEFAULT_OVERLAP,
        k: int = DEFAULT_K,
        min_score: float = DEFAULT_MIN_SCORE,
    ):
        self.index, self.size, self.overlap = index, size, overlap
        self.pipeline = QAPipeline(index, llm, k=k, min_score=min_score)

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> QAService:
        settings = settings or load_settings(str(PROJECT.parents[1] / ".env"))
        index = VectorIndex(
            E5Embedder(settings.embedding_model),
            collection="uploads",
            persist_dir=PROJECT / ".chroma" / "app",
        )
        return cls(index, LLMClient(settings))

    def add_pdf(self, filename: str, data: bytes) -> dict:
        name = Path(filename).name  # never trust a client path
        if not name.lower().endswith(".pdf"):
            raise UploadError(f"{name}: only PDF files are supported")
        if len(data) > MAX_UPLOAD_BYTES:
            raise UploadError(f"{name}: larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB")
        try:
            pages = read_pdf_pages(io.BytesIO(data))
        except Exception as exc:  # pypdf raises many types for broken files
            raise UploadError(f"{name}: could not read PDF ({exc})") from exc
        if not pages:
            raise UploadError(f"{name}: no extractable text (scanned PDF?)")
        chunks = self.index.add_document(name, pages, self.size, self.overlap)
        return {"file": name, "pages": len(pages), "chunks": len(chunks)}

    def documents(self) -> list[str]:
        return self.index.sources()

    def ask(self, question: str) -> Answer:
        return self.pipeline.ask(question)
