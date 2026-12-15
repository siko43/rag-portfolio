"""Knowledge base with permission-filtered search.

Chunks are tagged with allowed_groups. Search uses Chroma where-clause filtering
so that chunks from documents the user cannot read are never returned.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from core.chunking import Chunk, chunk_pages
from core.embeddings import Embedder
from doc_qa.index import VectorIndex


@dataclass(frozen=True)
class ChunkEntry:
    text: str
    source: str
    page: int
    chunk_type: str  # "text"
    index: int
    allowed_groups: frozenset[str]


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
    auth: object,  # AuthModel instance
    source: str = "SOU_2026_43_overskuldsattning.pdf",
    persist_dir: str | Path | None = None,
) -> KB:
    """Build a Chroma index with permission metadata per chunk.

    Each chunk gets an `allowed_groups` field. Chroma where-clause filtering
    ensures chunks from documents the user cannot read are never returned.
    """
    pages = load_pages(pages_path)
    chunks = chunk_pages(pages, source=source, size=100, overlap=20)

    entries: list[ChunkEntry] = []
    for c in chunks:
        # All chunks from the same document share the same allowed_groups
        doc_allowed = auth.doc_allowed_groups(source)
        entries.append(
            ChunkEntry(
                text=c.text,
                source=c.source,
                page=c.page,
                chunk_type="text",
                index=c.index,
                allowed_groups=doc_allowed,
            )
        )

    # Build Chroma index
    chroma_chunks = [
        Chunk(
            text=e.text,
            source=f"{e.source}:g:{','.join(sorted(e.allowed_groups))}:p{e.page}",
            page=e.page,
            index=e.index,
        )
        for e in entries
    ]
    index = VectorIndex(embedder, collection="enterprise_kb", persist_dir=persist_dir)
    index.reset()
    index.add_chunks(chroma_chunks)

    return KB(chunks=entries, index=index)


def search_with_auth(
    index: VectorIndex,
    embedder: Embedder,
    auth_groups: frozenset[str],
    query: str,
    k: int = 5,
) -> list:
    """Search with permission filtering using Chroma where-clause.

    Only chunks whose allowed_groups intersect with the user's groups are returned.
    Chroma's where clause: {"allowed_groups": {"$in": list(user_groups)}}.
    However, Chroma stores groups as a comma-separated string in source metadata,
    so we filter post-retrieval instead (simpler and more reliable).
    """
    hits = index.search(query, k=k * 3)  # Retrieve more to account for filtering
    filtered = []
    for h in hits:
        # Parse groups from source metadata: "file:g:g1,g2:p3"
        parts = h.source.split(":g:")
        if len(parts) >= 2:
            groups_part = parts[1].split(":p")[0]
            doc_groups = frozenset(groups_part.split(","))
            if auth_groups & doc_groups:
                filtered.append(h)
                if len(filtered) >= k:
                    break
    return filtered
