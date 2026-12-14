"""Unit tests for cross-encoder reranker (mock model, no network)."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

from hybrid_search.reranker import CrossEncoderReranker, MockCrossEncoder, RerankedHit  # noqa: E402


class FakeHit:
    def __init__(self, chunk_id, text, source, page, rrf_score, bm25_rank, vector_rank):
        self.chunk_id = chunk_id
        self.text = text
        self.source = source
        self.page = page
        self.rrf_score = rrf_score
        self.bm25_rank = bm25_rank
        self.vector_rank = vector_rank


def test_reranker_uses_mock_model():
    hits = [
        FakeHit("a", "skuldsanering hjälp", "x.pdf", 1, 0.5, 1, 1),
        FakeHit("b", "vädret i stockholm", "x.pdf", 2, 0.3, 2, 2),
    ]
    reranker = CrossEncoderReranker(MockCrossEncoder(), top_k=2)
    result = reranker.rerank("skuldsanering", hits)
    assert len(result) == 2
    # "a" shares more words with query than "b"
    assert result[0].chunk_id == "a"
    assert result[0].cross_score is not None


def test_reranker_keeps_rest_by_rrf():
    hits = [
        FakeHit("a", "skuldsanering", "x.pdf", 1, 0.9, 1, 1),
        FakeHit("b", "vädret", "x.pdf", 2, 0.8, 2, 2),
        FakeHit("c", "matlagning", "x.pdf", 3, 0.7, 3, 3),
    ]
    reranker = CrossEncoderReranker(MockCrossEncoder(), top_k=2)
    result = reranker.rerank("skuldsanering", hits)
    assert len(result) == 3
    # Top 2 rescored, third keeps RRF score
    assert result[2].cross_score is None
    assert result[2].final_score == 0.7


def test_reranked_hit_fields():
    hit = RerankedHit(
        chunk_id="a",
        text="hello",
        source="x.pdf",
        page=1,
        rrf_score=0.5,
        cross_score=0.8,
        final_score=0.8,
        bm25_rank=1,
        vector_rank=2,
    )
    assert hit.chunk_id == "a"
    assert hit.cross_score == 0.8
    assert hit.final_score == 0.8
