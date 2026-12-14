import math

import pytest

from core.chunking import Chunk
from doc_qa.bm25 import BM25Index, tokenize

CHUNKS = [
    Chunk("katten sover på mattan", "a.pdf", 1, 0),
    Chunk("hunden springer i parken", "a.pdf", 2, 1),
    Chunk("katten och hunden leker katten", "b.pdf", 5, 2),
]


def test_tokenize_lowercases_and_keeps_swedish_letters():
    assert tokenize("Överskuldsättning, SMS-lån!") == ["överskuldsättning", "sms", "lån"]


def test_term_frequency_ranks_higher():
    hits = BM25Index(CHUNKS).search("katten", k=3)
    assert [h.page for h in hits] == [5, 1]  # chunk with "katten" twice wins; page 2 has none


def test_no_matching_terms_gives_no_hits():
    assert BM25Index(CHUNKS).search("bil", k=3) == []


def test_idf_matches_formula():
    idx = BM25Index(CHUNKS)
    # "katten" occurs in 2 of 3 chunks
    assert idx.idf["katten"] == pytest.approx(math.log(1 + (3 - 2 + 0.5) / (2 + 0.5)))


def test_empty_corpus_rejected():
    with pytest.raises(ValueError):
        BM25Index([])
