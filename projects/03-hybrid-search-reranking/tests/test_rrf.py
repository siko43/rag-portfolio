"""Unit tests for RRF fusion."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

from hybrid_search.rrf import RRF_K, reciprocal_rank_fusion  # noqa: E402


def test_rrf_ranks_doc_in_both_higher():
    bm25 = [("a", 1.0), ("b", 0.9), ("c", 0.8)]
    vector = [("a", 0.9), ("c", 0.8), ("d", 0.7)]
    texts = {"a": "text a", "b": "text b", "c": "text c", "d": "text d"}
    sources = {"a": "x.pdf", "b": "x.pdf", "c": "x.pdf", "d": "x.pdf"}
    pages = {"a": 1, "b": 1, "c": 1, "d": 1}

    hits = reciprocal_rank_fusion(bm25, vector, texts, sources, pages)
    # "a" is rank 1 in both, should be first
    assert hits[0].chunk_id == "a"
    # "b" only in BM25 rank 2, "c" rank 3 in BM25 and 2 in vector
    # c: 1/(60+3) + 1/(60+2) vs b: 1/(60+2) -> c should outrank b
    ids = [h.chunk_id for h in hits]
    assert ids.index("c") < ids.index("b")


def test_rrf_document_only_in_one_list():
    bm25 = [("a", 1.0)]
    vector = [("b", 0.9)]
    texts = {"a": "text a", "b": "text b"}
    sources = {"a": "x.pdf", "b": "x.pdf"}
    pages = {"a": 1, "b": 1}

    hits = reciprocal_rank_fusion(bm25, vector, texts, sources, pages)
    assert len(hits) == 2
    # Both have one rank: 1/(60+1) each, equal scores, order doesn't matter
    ids = {h.chunk_id for h in hits}
    assert ids == {"a", "b"}


def test_rrf_empty_lists():
    hits = reciprocal_rank_fusion([], [], {}, {}, {})
    assert hits == []


def test_rrf_k_constant():
    assert RRF_K == 60


def test_ranked_hit_fields():
    bm25 = [("a", 1.0)]
    vector = [("a", 0.9)]
    texts = {"a": "hello world"}
    sources = {"a": "x.pdf"}
    pages = {"a": 5}

    hits = reciprocal_rank_fusion(bm25, vector, texts, sources, pages)
    assert len(hits) == 1
    h = hits[0]
    assert h.chunk_id == "a"
    assert h.text == "hello world"
    assert h.source == "x.pdf"
    assert h.page == 5
    assert h.bm25_rank == 1
    assert h.vector_rank == 1
    assert h.rrf_score > 0
