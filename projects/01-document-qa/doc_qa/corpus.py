"""Build (or reuse) a persisted vector index for a set of PDFs and one chunk configuration."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from pathlib import Path

from core.chunking import Chunk, chunk_pages
from core.embeddings import Embedder
from doc_qa.index import VectorIndex
from doc_qa.pdf import read_pdf_pages

CHUNKER_VERSION = "1"  # bump when pdf cleaning or chunking changes, to force a rebuild


@dataclass
class BuiltIndex:
    index: VectorIndex
    chunks: list[Chunk]
    build_s: float  # 0.0 when reused from disk
    reused: bool


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_index(
    pdfs: list[Path],
    size: int,
    overlap: int,
    embedder: Embedder,
    embedding_model: str,
    persist_dir: Path,
) -> BuiltIndex:
    """Chunks are always recomputed (cheap, needed for BM25). Embeddings are reused from disk
    when PDFs, chunk settings and embedding model are unchanged."""
    pages = {p.name: read_pdf_pages(p) for p in pdfs}
    chunks = [
        c
        for name in sorted(pages)
        for c in chunk_pages(pages[name], source=name, size=size, overlap=overlap)
    ]

    fingerprint = json.dumps(
        {
            "files": {p.name: file_sha256(p) for p in sorted(pdfs)},
            "size": size,
            "overlap": overlap,
            "model": embedding_model,
            "chunker": CHUNKER_VERSION,
        },
        sort_keys=True,
    )
    persist_dir.mkdir(parents=True, exist_ok=True)
    marker = persist_dir / f"w{size}.fingerprint"
    index = VectorIndex(embedder, collection=f"docs_w{size}", persist_dir=persist_dir)

    unchanged = marker.exists() and marker.read_text(encoding="utf-8") == fingerprint
    if unchanged and index.count() == len(chunks):
        return BuiltIndex(index, chunks, 0.0, True)

    start = time.perf_counter()
    index.reset()
    index.add_chunks(chunks)
    marker.write_text(fingerprint, encoding="utf-8")
    return BuiltIndex(index, chunks, time.perf_counter() - start, False)
