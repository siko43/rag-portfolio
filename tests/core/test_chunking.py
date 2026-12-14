import pytest

from core.chunking import chunk_pages, split_windows


def words(n):
    return [f"w{i}" for i in range(n)]


def test_windows_overlap_and_cover_everything():
    windows = split_windows(words(10), size=4, overlap=1)
    assert windows == [
        ["w0", "w1", "w2", "w3"],
        ["w3", "w4", "w5", "w6"],
        ["w6", "w7", "w8", "w9"],
    ]


def test_short_text_gives_one_window():
    assert split_windows(words(3), size=10, overlap=2) == [["w0", "w1", "w2"]]


def test_empty_text_gives_no_windows():
    assert split_windows([], size=10, overlap=2) == []


def test_no_tiny_trailing_window():
    # 8 words, size 5, step 3: [0-4], [3-7] reaches the end, so we stop.
    windows = split_windows(words(8), size=5, overlap=2)
    assert len(windows) == 2
    assert windows[-1][-1] == "w7"


@pytest.mark.parametrize("size,overlap", [(0, 0), (5, 5), (5, -1)])
def test_invalid_parameters(size, overlap):
    with pytest.raises(ValueError):
        split_windows(words(10), size, overlap)


def test_chunks_keep_page_and_never_cross_pages():
    pages = [(1, " ".join(words(6))), (2, "kort sida"), (3, "")]
    chunks = chunk_pages(pages, source="sou.pdf", size=4, overlap=0)
    assert [(c.page, c.index) for c in chunks] == [(1, 0), (1, 1), (2, 2)]
    assert chunks[2].text == "kort sida"
    assert chunks[0].id == "sou.pdf:p1:c0"
