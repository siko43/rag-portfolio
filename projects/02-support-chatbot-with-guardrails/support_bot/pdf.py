"""Read a PDF into (page_number, text) pairs using pypdf."""

from __future__ import annotations

from pathlib import Path

import pypdf


def read_pdf_pages(path: Path | str) -> list[tuple[int, str]]:
    """Return [(1-based page number, page text), ...] for every page in the PDF."""
    reader = pypdf.PdfReader(str(path))
    pages: list[tuple[int, str]] = []
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append((i, text))
    return pages
