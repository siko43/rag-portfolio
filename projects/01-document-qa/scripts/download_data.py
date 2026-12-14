"""Download the SOU PDFs listed in data/sources.json into data/raw/ and verify checksums.

Usage:  uv run python projects/01-document-qa/scripts/download_data.py [--pin]

--pin writes the sha256 of freshly downloaded files into sources.json (first run only).
Without --pin a checksum mismatch is an error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import httpx

PROJECT = Path(__file__).resolve().parents[1]
SOURCES = PROJECT / "data" / "sources.json"
RAW = PROJECT / "data" / "raw"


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

    if args.pin:
        SOURCES.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", "utf-8")
        print("Checksums pinned in sources.json")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
