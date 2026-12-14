"""Cross-encoder reranker: re-scores top-k hybrid hits by encoding query+passage pairs.

A bi-encoder (like E5) encodes query and document separately, so the score is a dot
product of two independent vectors. A cross-encoder encodes query and document
together in one forward pass, letting every query token attend to every document
token. This is more accurate but much slower, so it only runs on the top-k RRF hits.

For tests and CI, a mock cross-encoder can be injected so no model download is needed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

RERANK_TOP_K = 10


class CrossEncoderModel(Protocol):
    def score_pairs(self, pairs: list[tuple[str, str]]) -> list[float]:
        """Return a relevance score per (query, passage) pair. Higher = more relevant."""


@dataclass(frozen=True)
class RerankedHit:
    chunk_id: str
    text: str
    source: str
    page: int
    rrf_score: float
    cross_score: float | None
    final_score: float
    bm25_rank: int | None
    vector_rank: int | None


class CrossEncoderReranker:
    def __init__(self, model: CrossEncoderModel, top_k: int = RERANK_TOP_K):
        self.model = model
        self.top_k = top_k

    def rerank(self, query: str, hits: list) -> list[RerankedHit]:
        """Rerank `hits` (already sorted by RRF) using the cross-encoder.

        Only the top_k hits are rescored; the rest keep their RRF score as final score.
        """
        top = hits[: self.top_k]
        rest = hits[self.top_k :]

        pairs = [(query, h.text) for h in top]
        scores = self.model.score_pairs(pairs) if pairs else []

        reranked: list[RerankedHit] = []
        for h, cs in zip(top, scores, strict=False):
            final = cs if cs is not None else h.rrf_score
            reranked.append(
                RerankedHit(
                    chunk_id=h.chunk_id,
                    text=h.text,
                    source=h.source,
                    page=h.page,
                    rrf_score=h.rrf_score,
                    cross_score=cs,
                    final_score=final,
                    bm25_rank=h.bm25_rank,
                    vector_rank=h.vector_rank,
                )
            )

        # Sort rescored hits by cross-encoder score, then append the rest by RRF.
        reranked.sort(key=lambda h: h.final_score, reverse=True)
        for h in rest:
            reranked.append(
                RerankedHit(
                    chunk_id=h.chunk_id,
                    text=h.text,
                    source=h.source,
                    page=h.page,
                    rrf_score=h.rrf_score,
                    cross_score=None,
                    final_score=h.rrf_score,
                    bm25_rank=h.bm25_rank,
                    vector_rank=h.vector_rank,
                )
            )
        return reranked


class MockCrossEncoder:
    """Deterministic mock for tests: score = number of shared words between query
    and passage. No model download, no network."""

    def score_pairs(self, pairs: list[tuple[str, str]]) -> list[float]:
        scores: list[float] = []
        for query, passage in pairs:
            q_words = set(query.lower().split())
            p_words = set(passage.lower().split())
            scores.append(float(len(q_words & p_words)))
        return scores
