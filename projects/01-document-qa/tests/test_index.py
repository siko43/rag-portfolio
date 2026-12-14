import uuid

import pytest

from doc_qa.index import VectorIndex

PAGES_A = [
    (1, "Integritetsfrämjande teknik gör det möjligt att dela data säkert mellan myndigheter."),
    (2, "Homomorf kryptering låter beräkningar göras på krypterade uppgifter."),
]
PAGES_B = [(7, "Överskuldsättning drabbar hushåll med höga räntor och sms-lån.")]


@pytest.fixture
def index(embedder):
    # Unique name: the in-memory Chroma client is shared within a process.
    return VectorIndex(embedder, collection=f"t{uuid.uuid4().hex}")


def test_search_returns_best_page_with_metadata(index):
    index.add_document("a.pdf", PAGES_A, size=50, overlap=0)
    index.add_document("b.pdf", PAGES_B, size=50, overlap=0)
    hits = index.search("homomorf kryptering krypterade uppgifter", k=3)
    assert (hits[0].source, hits[0].page) == ("a.pdf", 2)
    assert hits[0].score > hits[-1].score
    assert -1.0 <= hits[-1].score <= 1.0


def test_reindexing_a_source_replaces_its_chunks(index):
    index.add_document("a.pdf", PAGES_A, size=5, overlap=0)
    first = index.count()
    index.add_document("a.pdf", PAGES_A[:1], size=5, overlap=0)
    assert 0 < index.count() < first
    assert index.sources() == ["a.pdf"]


def test_k_larger_than_index_and_empty_index(index):
    assert index.search("anything", k=5) == []
    index.add_document("b.pdf", PAGES_B, size=50, overlap=0)
    assert len(index.search("räntor", k=10)) == 1


def test_reset_empties_collection(index):
    index.add_document("b.pdf", PAGES_B, size=50, overlap=0)
    index.reset()
    assert index.count() == 0


def test_persistent_index_survives_reopen(tmp_path, embedder):
    VectorIndex(embedder, collection="persist", persist_dir=tmp_path).add_document(
        "b.pdf", PAGES_B, size=50, overlap=0
    )
    reopened = VectorIndex(embedder, collection="persist", persist_dir=tmp_path)
    assert reopened.count() == 1
