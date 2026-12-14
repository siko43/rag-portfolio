import pytest

from core.embeddings import E5Embedder, cosine_similarity


class FakeModel:
    def __init__(self):
        self.calls = []

    def encode(self, texts, **kwargs):
        self.calls.append((texts, kwargs))
        return [[1.0, 0.0] for _ in texts]


def test_documents_get_passage_prefix_and_normalisation():
    fake = FakeModel()
    vectors = E5Embedder(model=fake).embed_documents(["a", "b"])
    texts, kwargs = fake.calls[0]
    assert texts == ["passage: a", "passage: b"]
    assert kwargs["normalize_embeddings"] is True
    assert vectors == [[1.0, 0.0], [1.0, 0.0]]


def test_query_gets_query_prefix():
    fake = FakeModel()
    E5Embedder(model=fake).embed_query("vad är RAG?")
    assert fake.calls[0][0] == ["query: vad är RAG?"]


def test_cosine_similarity():
    assert cosine_similarity([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine_similarity([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine_similarity([1, 0], [-1, 0]) == pytest.approx(-1.0)
    assert cosine_similarity([0, 0], [1, 0]) == 0.0
    with pytest.raises(ValueError):
        cosine_similarity([1], [1, 2])
