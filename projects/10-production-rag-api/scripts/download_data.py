"""Download SOU PDF into data/raw/ (reuse project 01's data)."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(PROJECT), str(REPO / "projects" / "01-document-qa")]
from doc_qa.pdf import read_pdf_pages  # noqa: E402


def main() -> int:
    pages_path = PROJECT / "data" / "pages.jsonl"
    pages_path.parent.mkdir(parents=True, exist_ok=True)

    # Reuse project 01's downloaded PDF if available
    pdf_path = (
        REPO / "projects" / "01-document-qa" / "data" / "raw" / "SOU_2026_43_overskuldsattning.pdf"
    )
    if not pdf_path.exists():
        print(f"Missing PDF: {pdf_path}")
        print("Run project 01's download_data.py first.")
        return 1

    pages = read_pdf_pages(pdf_path)
    with pages_path.open("w", encoding="utf-8") as f:
        for page_num, text in pages:
            f.write(
                __import__("json").dumps({"page": page_num, "text": text}, ensure_ascii=False)
                + "\n"
            )
    print(f"Extracted {len(pages)} pages -> {pages_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
