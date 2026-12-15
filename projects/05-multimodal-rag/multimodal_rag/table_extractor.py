"""Table extraction from PDF pages.

Extracts table-like text from PDF pages using pypdf. A page is treated as a
table if it contains multiple lines with similar whitespace patterns
(indicating aligned columns). The extracted table text is returned as a single
string that can be embedded and indexed like any other chunk.
"""

from __future__ import annotations

from pathlib import Path

import pypdf


def extract_tables_from_page(page_text: str) -> list[str]:
    """Try to detect table-like content in a page's text.

    A simple heuristic: lines that contain multiple whitespace-separated
    fields and look like data rows (e.g. contain numbers or aligned columns)
    are grouped together as a table.
    """
    lines = page_text.split("\n")
    table_lines: list[str] = []
    current_table: list[str] = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if current_table:
                table_lines.append("\n".join(current_table))
                current_table = []
            continue

        # Heuristic: a line with 2+ whitespace-separated tokens that includes
        # a number looks like a table row
        tokens = stripped.split()
        has_number = any(any(c.isdigit() for c in t) for t in tokens)
        if len(tokens) >= 2 and has_number:
            current_table.append(stripped)
        else:
            if current_table:
                table_lines.append("\n".join(current_table))
                current_table = []

    if current_table:
        table_lines.append("\n".join(current_table))

    return table_lines


def extract_tables_from_pdf(pdf_path: Path) -> list[dict]:
    """Extract tables from every page of a PDF.

    Returns a list of {"page": int, "table_text": str, "table_index": int}.
    """
    reader = pypdf.PdfReader(str(pdf_path))
    tables: list[dict] = []
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        page_tables = extract_tables_from_page(text)
        for ti, table_text in enumerate(page_tables):
            tables.append(
                {
                    "page": i,
                    "table_index": ti,
                    "table_text": table_text,
                }
            )
    return tables
