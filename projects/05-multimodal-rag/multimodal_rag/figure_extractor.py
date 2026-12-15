"""Figure extraction: render PDF pages to images.

Uses PyMuPDF (fitz) to render pages as PNG images. Each page image can then
be described by a local vision model (gemma3:4b via Ollama).
"""

from __future__ import annotations

from pathlib import Path

import fitz  # PyMuPDF


def render_page_to_png(pdf_path: Path, page_number: int, output_path: Path) -> bool:
    """Render a single PDF page to a PNG image.

    Returns True if the page was rendered successfully.
    """
    try:
        doc = fitz.open(str(pdf_path))
        if page_number < 1 or page_number > len(doc):
            return False
        page = doc[page_number - 1]
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for readability
        pix.save(str(output_path))
        doc.close()
        return True
    except Exception:
        return False


def render_all_pages(pdf_path: Path, output_dir: Path) -> list[dict]:
    """Render all pages of a PDF to PNG images.

    Returns a list of {"page": int, "image_path": str}.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict] = []
    try:
        doc = fitz.open(str(pdf_path))
        for i in range(len(doc)):
            page_number = i + 1
            image_path = output_dir / f"page_{page_number:03d}.png"
            if render_page_to_png(pdf_path, page_number, image_path):
                results.append({"page": page_number, "image_path": str(image_path)})
        doc.close()
    except Exception:
        pass
    return results
