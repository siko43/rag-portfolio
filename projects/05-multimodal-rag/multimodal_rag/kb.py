"""Knowledge base: build Chroma index with text, table, and figure chunks."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from core.chunking import Chunk, chunk_pages
from core.embeddings import Embedder
from doc_qa.index import VectorIndex


@dataclass
class ChunkEntry:
    text: str
    source: str
    page: int
    chunk_type: str  # "text", "table", "figure"
    index: int


@dataclass
class KB:
    chunks: list[ChunkEntry]
    index: VectorIndex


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
    tables: list[dict] | None = None,
    figure_descriptions: list[dict] | None = None,
    source: str = "SOU_2026_43_overskuldsattning.pdf",
    persist_dir: str | Path | None = None,
) -> KB:
    """Build a Chroma index with text, table, and figure chunks.

    All chunk types are embedded with E5 (passage: prefix) and stored in the
    same Chroma collection. The chunk_type is stored in metadata.
    """
    pages = load_pages(pages_path)

    # Text chunks
    text_chunks = chunk_pages(pages, source=source, size=100, overlap=20)

    entries: list[ChunkEntry] = []
    for c in text_chunks:
        entries.append(
            ChunkEntry(
                text=c.text,
                source=c.source,
                page=c.page,
                chunk_type="text",
                index=c.index,
            )
        )

    # Table chunks
    for t in tables or []:
        entries.append(
            ChunkEntry(
                text=f"[TABELL sida {t['page']}]\n{t['table_text']}",
                source=source,
                page=t["page"],
                chunk_type="table",
                index=t["table_index"],
            )
        )

    # Figure description chunks
    for f in figure_descriptions or []:
        entries.append(
            ChunkEntry(
                text=f"[FIGUR sida {f['page']}]\n{f['description']}",
                source=source,
                page=f["page"],
                chunk_type="figure",
                index=0,
            )
        )

    # Build Chroma index
    [e.text for e in entries]
    index = VectorIndex(embedder, collection="multimodal_docs", persist_dir=persist_dir)
    # Reset to start fresh
    index.reset()
    # Add chunks in batches

    # Create Chunk objects for Chroma
    chroma_chunks = [
        Chunk(
            text=e.text,
            source=f"{e.source}:{e.chunk_type}:p{e.page}",
            page=e.page,
            index=e.index,
        )
        for e in entries
    ]
    index.add_chunks(chroma_chunks)

    return KB(chunks=entries, index=index)
