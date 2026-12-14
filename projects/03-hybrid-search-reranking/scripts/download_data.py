"""Download SOU PDFs into data/raw/ and extract text pages into data/pages.jsonl.

Usage:  uv run python scripts/download_data.py [--pin]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import httpx

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
SOURCES = PROJECT / "data" / "sources.json"
RAW = PROJECT / "data" / "raw"
PAGES = PROJECT / "data" / "pages.jsonl"

sys.path[:0] = [str(PROJECT), str(REPO / "projects" / "01-document-qa")]
from doc_qa.pdf import read_pdf_pages  # noqa: E402


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pin", action="store_true", help="record checksums in sources.json")
    args = parser.parse_args()

    manifest = json.loads(SOURCES.read_text(encoding="utf-8"))
    RAW.mkdir(parents=True, exist_ok=True)
    errors = 0

    all_pages: list[tuple[int, str]] = []

    for doc in manifest["documents"]:
        target = RAW / doc["file"]
        if not target.exists():
            print(f"Downloading {doc['designation']} -> {target.name}")
            with httpx.stream("GET", doc["url"], follow_redirects=True, timeout=120) as r:
                r.raise_for_status()
                with target.open("wb") as f:
                    for chunk in r.iter_bytes():
                        f.write(chunk)
        digest = sha256(target)
        if doc["sha256"] is None:
            if not args.pin:
                print(f"ERROR {target.name}: no pinned checksum, run with --pin once")
                errors += 1
            doc["sha256"] = digest
        elif doc["sha256"] != digest:
            print(f"ERROR {target.name}: checksum mismatch ({digest})")
            errors += 1
        else:
            print(f"OK    {target.name}")

        pages = read_pdf_pages(target)
        for page_num, text in pages:
            all_pages.append((page_num, text))
        print(f"Extracted {len(pages)} pages from {target.name}")

    with PAGES.open("w", encoding="utf-8") as f:
        for page_num, text in all_pages:
            f.write(json.dumps({"page": page_num, "text": text}, ensure_ascii=False) + "\n")
    print(f"Wrote {len(all_pages)} total pages -> {PAGES.name}")

    if args.pin:
        SOURCES.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print("Checksums pinned in sources.json")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
