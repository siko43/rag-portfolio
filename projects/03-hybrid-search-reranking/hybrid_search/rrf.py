"""Reciprocal Rank Fusion (RRF): combine BM25 and vector search rankings without thresholds.

RRF score for a document d across multiple rankings:
    RRF(d) = sum over rankings r of 1 / (k + rank_r(d))

where k is a constant (typically 60). Documents that appear in few or no rankings
get low scores; documents ranked highly by both systems get the highest scores.

This is deterministic, needs no training, and avoids the compressed-score problem
of raw cosine similarity (project 01 showed E5 scores sit in a narrow band).
"""

from __future__ import annotations

from dataclasses import dataclass

RRF_K = 60


@dataclass(frozen=True)
class RankedHit:
    chunk_id: str
    text: str
    source: str
    page: int
    rrf_score: float
    bm25_rank: int | None
    vector_rank: int | None
    bm25_score: float | None = None
    vector_score: float | None = None


def reciprocal_rank_fusion(
    bm25_hits: list[tuple[str, float]],
    vector_hits: list[tuple[str, float]],
    texts: dict[str, str],
    sources: dict[str, str],
    pages: dict[str, int],
    k: int = RRF_K,
) -> list[RankedHit]:
    """Fuse two ranked lists of (chunk_id, score) into RRF-ranked hits.

    Both inputs should already be sorted by score descending (best first).
    Returns hits sorted by RRF score descending.
    """
    bm25_rank = {cid: i + 1 for i, (cid, _) in enumerate(bm25_hits)}
    vector_rank = {cid: i + 1 for i, (cid, _) in enumerate(vector_hits)}

    all_ids = set(bm25_rank) | set(vector_rank)

    bm25_score_map = {cid: score for cid, score in bm25_hits}
    vector_score_map = {cid: score for cid, score in vector_hits}

    hits: list[RankedHit] = []
    for cid in all_ids:
        br = bm25_rank.get(cid)
        vr = vector_rank.get(cid)
        rrf = 0.0
        if br is not None:
            rrf += 1.0 / (k + br)
        if vr is not None:
            rrf += 1.0 / (k + vr)
        hits.append(
            RankedHit(
                chunk_id=cid,
                text=texts.get(cid, ""),
                source=sources.get(cid, ""),
                page=pages.get(cid, 0),
                rrf_score=rrf,
                bm25_rank=br,
                vector_rank=vr,
                bm25_score=bm25_score_map.get(cid),
                vector_score=vector_score_map.get(cid),
            )
        )

    hits.sort(key=lambda h: h.rrf_score, reverse=True)
    return hits
