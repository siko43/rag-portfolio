"""Split text into overlapping chunks that remember where they came from.

Chunk size is counted in words, not model tokens. It is a deliberate simplification:
easy to reason about, language-independent and needs no tokenizer. For Swedish/English
prose one word is roughly 1.3-1.6 tokens.

Chunks never cross a page boundary, so every chunk can be cited with exactly one page.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    text: str
    source: str  # file name
    page: int  # 1-based page number
    index: int  # running number within the source document

    @property
    def id(self) -> str:
        return f"{self.source}:p{self.page}:c{self.index}"


def split_windows(words: list[str], size: int, overlap: int) -> list[list[str]]:
    """Sliding windows of `size` words, each starting `size - overlap` after the previous one."""
    if size <= 0:
        raise ValueError("size must be > 0")
    if not 0 <= overlap < size:
        raise ValueError("overlap must be >= 0 and < size")
    if not words:
        return []
    step = size - overlap
    windows = []
    for start in range(0, len(words), step):
        windows.append(words[start : start + size])
        if start + size >= len(words):
            break
    return windows


def chunk_pages(
    pages: Iterable[tuple[int, str]], source: str, size: int = 200, overlap: int = 40
) -> list[Chunk]:
    """Chunk a document given as (page_number, page_text) pairs."""
    chunks: list[Chunk] = []
    for page, text in pages:
        for window in split_windows(text.split(), size, overlap):
            chunks.append(Chunk(" ".join(window), source, page, len(chunks)))
    return chunks
