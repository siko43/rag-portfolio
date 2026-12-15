"""Vector index: chunk -> embed -> store in Chroma -> search.

Chroma is only used as storage + nearest-neighbour search. Embeddings are computed by our
own E5 wrapper and passed in, so the vector store can be swapped without touching retrieval.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from core.chunking import Chunk, chunk_pages
from core.embeddings import Embedder

BATCH = 256


@dataclass(frozen=True)
class Hit:
    chunk_id: str
    text: str
    source: str
    page: int
    score: float  # higher = more relevant (cosine similarity for vectors, BM25 score for BM25)


class VectorIndex:
    def __init__(
        self,
        embedder: Embedder,
        collection: str = "docs",
        persist_dir: str | Path | None = None,
    ):
        settings = ChromaSettings(anonymized_telemetry=False)
        if persist_dir is None:
            self._client = chromadb.EphemeralClient(settings=settings)
        else:
            self._client = chromadb.PersistentClient(path=str(persist_dir), settings=settings)
        self.embedder = embedder
        self.name = collection
        self.collection = self._open()

    def _open(self):
        return self._client.get_or_create_collection(
            name=self.name,
            embedding_function=None,  # we always pass our own vectors
            configuration={"hnsw": {"space": "cosine"}},
        )

    def reset(self) -> None:
        """Delete everything in this collection."""
        self._client.delete_collection(self.name)
        self.collection = self._open()

    def add_chunks(self, chunks: list[Chunk]) -> None:
        for start in range(0, len(chunks), BATCH):
            batch = chunks[start : start + BATCH]
            self.collection.upsert(
                ids=[c.id for c in batch],
                documents=[c.text for c in batch],
                embeddings=self.embedder.embed_documents([c.text for c in batch]),
                metadatas=[{"source": c.source, "page": c.page} for c in batch],
            )

    def add_document(
        self, source: str, pages: list[tuple[int, str]], size: int, overlap: int
    ) -> list[Chunk]:
        """(Re)index one document. Old chunks of the same source are removed first."""
        self.remove_source(source)
        chunks = chunk_pages(pages, source=source, size=size, overlap=overlap)
        self.add_chunks(chunks)
        return chunks

    def remove_source(self, source: str) -> None:
        self.collection.delete(where={"source": source})

    def sources(self) -> list[str]:
        metas = self.collection.get(include=["metadatas"])["metadatas"] or []
        return sorted({m["source"] for m in metas})

    def count(self) -> int:
        return self.collection.count()

    def search(self, query: str, k: int = 5, where: dict | None = None) -> list[Hit]:
        """`where` is a Chroma metadata filter applied inside the search, before ranking."""
        if self.count() == 0:
            return []
        result = self.collection.query(
            query_embeddings=[self.embedder.embed_query(query)],
            n_results=min(k, self.count()),
            where=where,
            include=["documents", "metadatas", "distances"],
        )
        return [
            Hit(
                chunk_id=cid,
                text=doc,
                source=meta["source"],
                page=int(meta["page"]),
                score=1.0 - dist,  # Chroma's cosine distance = 1 - cosine similarity
            )
            for cid, doc, meta, dist in zip(
                result["ids"][0],
                result["documents"][0],
                result["metadatas"][0],
                result["distances"][0],
                strict=True,
            )
        ]
