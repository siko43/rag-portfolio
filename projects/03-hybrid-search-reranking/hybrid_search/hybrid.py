"""Hybrid pipeline: BM25 + vector search fused with RRF, then cross-encoder reranked."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from core.embeddings import Embedder
from doc_qa.index import Hit
from hybrid_search.kb import KB, hits_to_maps
from hybrid_search.reranker import CrossEncoderReranker, MockCrossEncoder
from hybrid_search.rrf import RankedHit, reciprocal_rank_fusion


class Retriever(Protocol):
    def search(self, query: str, k: int) -> list[Hit]: ...


@dataclass
class HybridPipeline:
    kb: KB
    embedder: Embedder
    k: int = 10
    rerank_top_k: int = 10
    reranker: CrossEncoderReranker | None = None

    def __post_init__(self):
        if self.reranker is None:
            self.reranker = CrossEncoderReranker(MockCrossEncoder(), top_k=self.rerank_top_k)

    def _bm25_search(self, query: str, k: int) -> list[Hit]:
        return self.kb.bm25.search(query, k=k)

    def _vector_search(self, query: str, k: int) -> list[Hit]:
        return self.kb.vector.search(query, k=k)

    def search(self, query: str, k: int | None = None) -> list[RankedHit]:
        """BM25 + vector search fused with RRF. Returns RRF-ranked hits (no reranking yet)."""
        k = k or self.k
        bm_hits = self._bm25_search(query, k)
        vec_hits = self._vector_search(query, k)

        bm_ranked, texts, sources, pages = hits_to_maps(bm_hits)
        vec_ranked, vec_texts, vec_sources, vec_pages = hits_to_maps(vec_hits)

        # Merge lookup dicts (vector may add chunks BM25 didn't return)
        texts.update(vec_texts)
        sources.update(vec_sources)
        pages.update(vec_pages)

        return reciprocal_rank_fusion(bm_ranked, vec_ranked, texts, sources, pages)

    def search_and_rerank(self, query: str, k: int | None = None, use_llm: bool = False) -> list:
        """Full hybrid: RRF fusion then cross-encoder reranking."""
        k = k or self.k
        rrf_hits = self.search(query, k=k)

        # Convert RankedHit -> Hit-like for reranker
        reranked = self.reranker.rerank(query, rrf_hits)
        return reranked[:k]
