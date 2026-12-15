"""Knowledge base: build Chroma index from code chunks."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from codebase_qa.parser import CodeChunk
from core.chunking import Chunk
from core.embeddings import Embedder
from doc_qa.index import VectorIndex


@dataclass
class KB:
    chunks: list[CodeChunk]
    index: VectorIndex


def build_kb(
    code_chunks: list[CodeChunk],
    embedder: Embedder,
    persist_dir: str | Path | None = None,
) -> KB:
    """Build a Chroma index from code chunks.

    Each chunk gets file:line metadata so citations can point to exact
    source lines.
    """
    chroma_chunks = [
        Chunk(
            text=c.text,
            source=f"{c.file}:{c.start_line}-{c.end_line}",
            page=c.start_line,
            index=i,
        )
        for i, c in enumerate(code_chunks)
    ]
    index = VectorIndex(embedder, collection="codebase_docs", persist_dir=persist_dir)
    index.reset()
    index.add_chunks(chroma_chunks)
    return KB(chunks=code_chunks, index=index)


def search_kb(
    index: VectorIndex,
    embedder: Embedder,
    query: str,
    k: int = 5,
) -> list:
    """Search the codebase index for relevant code chunks."""
    return index.search(query, k=k)
