"""Knowledge base: load PDF pages, chunk them, build BM25 + vector indexes."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from core.chunking import Chunk, chunk_pages
from core.embeddings import Embedder
from doc_qa.bm25 import BM25Index  # reuse project 01's BM25
from doc_qa.index import Hit, VectorIndex  # reuse project 01's vector index + Hit


@dataclass
class KB:
    chunks: list[Chunk]
    bm25: BM25Index
    vector: VectorIndex


def load_pages(path: Path) -> list[tuple[int, str]]:
    """Load pages from a JSONL file: each line {"page": int, "text": str}."""
    pages: list[tuple[int, str]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            pages.append((int(obj["page"]), obj["text"]))
    return pages


def build_kb(
    pages_path: Path,
    embedder: Embedder,
    size: int = 100,
    overlap: int = 20,
    source: str = "SOU_2026_43_overskuldsattning.pdf",
    persist_dir: str | Path | None = None,
) -> KB:
    """Read pages, chunk them, and build BM25 + vector indexes."""
    pages = load_pages(pages_path)
    chunks = chunk_pages(pages, source=source, size=size, overlap=overlap)

    bm25 = BM25Index(chunks)

    vector = VectorIndex(embedder, collection="hybrid_docs", persist_dir=persist_dir)
    vector.add_chunks(chunks)

    return KB(chunks=chunks, bm25=bm25, vector=vector)


def hits_to_maps(hits: list[Hit]):
    """Convert a list of Hit to (id, score) list plus lookup dicts."""
    ranked = [(h.chunk_id, h.score) for h in hits]
    texts = {h.chunk_id: h.text for h in hits}
    sources = {h.chunk_id: h.source for h in hits}
    pages = {h.chunk_id: h.page for h in hits}
    return ranked, texts, sources, pages
