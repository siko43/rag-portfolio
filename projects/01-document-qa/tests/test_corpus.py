from doc_qa.corpus import build_index
from doc_qa.pdf import read_pdf_pages

LONG = " ".join(f"word{i}" for i in range(30))


def test_pdf_text_is_extracted_per_page(pdf_factory):
    path = pdf_factory("a.pdf", [LONG, "too short", LONG + " homomorphic encryption"])
    pages = read_pdf_pages(path)
    assert [n for n, _ in pages] == [1, 3]  # page 2 has < 20 words
    assert pages[1][1].endswith("homomorphic encryption")


def test_build_index_reuses_embeddings_when_nothing_changed(pdf_factory, embedder, tmp_path):
    pdf = pdf_factory("a.pdf", [LONG, LONG + " extra"])
    store = tmp_path / "store"
    first = build_index([pdf], 10, 2, embedder, "fake", store)
    assert not first.reused and first.index.count() == len(first.chunks) > 0

    second = build_index([pdf], 10, 2, embedder, "fake", store)
    assert second.reused and second.build_s == 0.0

    third = build_index([pdf], 10, 2, embedder, "other-model", store)
    assert not third.reused  # model change invalidates the cache
