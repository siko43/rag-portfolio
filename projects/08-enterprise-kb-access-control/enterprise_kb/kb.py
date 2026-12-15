"""Knowledge base with permission-filtered search.

Chunks are tagged with allowed_groups. Search uses Chroma where-clause filtering
so that chunks from documents the user cannot read are never returned.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from core.chunking import chunk_pages
from core.embeddings import Embedder
from doc_qa.index import BATCH, VectorIndex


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
    extra_docs: list[tuple[Path, str]] = (),
) -> KB:
    """Build a Chroma index with permission metadata per chunk (see index_entries).

    `extra_docs` are more (pages_path, source) pairs; each gets its groups from `auth`.
    """
    chunks = []
    for path, src in [(pages_path, source), *extra_docs]:
        chunks += chunk_pages(load_pages(path), source=src, size=100, overlap=20)

    entries: list[ChunkEntry] = []
    for c in chunks:
        # All chunks from the same document share the same allowed_groups
        doc_allowed = auth.doc_allowed_groups(c.source)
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

    index = VectorIndex(embedder, collection="enterprise_kb", persist_dir=persist_dir)
    index.reset()
    index_entries(index, entries)

    return KB(chunks=entries, index=index)


def _group_key(group: str) -> str:
    return f"grp_{group}"


def index_entries(index: VectorIndex, entries: list[ChunkEntry]) -> None:
    """Store chunks with one boolean metadata flag per allowed group, so search can filter on it."""
    for start in range(0, len(entries), BATCH):
        batch = entries[start : start + BATCH]
        # "file:g:groups:pN" source format is kept because the post-filter baseline parses it.
        sources = [f"{e.source}:g:{','.join(sorted(e.allowed_groups))}:p{e.page}" for e in batch]
        index.collection.upsert(
            ids=[f"{src}#c{e.index}" for src, e in zip(sources, batch, strict=True)],
            documents=[e.text for e in batch],
            embeddings=index.embedder.embed_documents([e.text for e in batch]),
            metadatas=[
                {"source": src, "page": e.page, **{_group_key(g): True for g in e.allowed_groups}}
                for src, e in zip(sources, batch, strict=True)
            ],
        )


def search_with_auth(
    index: VectorIndex,
    embedder: Embedder | None,
    auth_groups: frozenset[str],
    query: str,
    k: int = 5,
) -> list:
    """Search only among chunks the user may read.

    The permission filter is a Chroma where-clause inside the vector query, so chunks from
    documents outside the user's groups are never retrieved, ranked or returned.
    """
    if not auth_groups:
        return []  # no groups: nothing readable, and an empty $or is invalid in Chroma
    clauses = [{_group_key(g): True} for g in sorted(auth_groups)]
    where = clauses[0] if len(clauses) == 1 else {"$or": clauses}
    return index.search(query, k=k, where=where)
