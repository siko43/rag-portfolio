"""Knowledge base: load SOU 2026:43 text pages, chunk them, build a BM25 index."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from core.chunking import Chunk, chunk_pages
from doc_qa.bm25 import BM25Index  # reuse project 01's BM25


@dataclass
class KB:
    chunks: list[Chunk]
    index: BM25Index


def load_pages(path: Path) -> list[tuple[int, str]]:
    """Load pages from a JSONL file: each line {"page": int, "text": str}."""
    pages: list[tuple[int, str]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            pages.append((int(obj["page"]), obj["text"]))
    return pages


def build_kb(pages_path: Path, size: int = 100, overlap: int = 20) -> KB:
    """Read pages, chunk them, and build a BM25 index."""
    pages = load_pages(pages_path)
    chunks = chunk_pages(
        pages, source="SOU_2026_43_overskuldsattning.pdf", size=size, overlap=overlap
    )
    index = BM25Index(chunks)
    return KB(chunks=chunks, index=index)
