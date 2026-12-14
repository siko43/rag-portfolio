"""PDF -> list of (page_number, clean_text).

Page numbers are 1-based PDF page indices, so a citation opens the right page in any viewer.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import BinaryIO

from pypdf import PdfReader

# "förvalt-\nningen" -> "förvaltningen". Only between two lowercase letters, so
# "EU-\nkommissionen" and "1-\n2" keep their hyphen.
_HYPHEN_BREAK = re.compile(r"(?<=[a-zåäöé])-\s*\n\s*(?=[a-zåäöé])")
_WHITESPACE = re.compile(r"\s+")

MIN_WORDS = 20  # cover pages, blank pages and pure headings carry no answerable content


def clean_text(text: str) -> str:
    text = _HYPHEN_BREAK.sub("", text)
    return _WHITESPACE.sub(" ", text).strip()


def read_pdf_pages(pdf: str | Path | BinaryIO, min_words: int = MIN_WORDS) -> list[tuple[int, str]]:
    """Extract text per page. Pages with fewer than `min_words` words are dropped."""
    reader = PdfReader(pdf)
    pages = []
    for number, page in enumerate(reader.pages, start=1):
        text = clean_text(page.extract_text() or "")
        if len(text.split()) >= min_words:
            pages.append((number, text))
    return pages
