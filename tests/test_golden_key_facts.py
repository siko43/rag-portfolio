"""Every golden set's key_facts must be [[synonym, ...], ...] so key_facts_ok cannot miscount."""

import json
from pathlib import Path

import pytest

from core.metrics import key_facts_ok

PROJECTS = Path(__file__).resolve().parents[1] / "projects"
# Project 10 is on hold and not touched yet.
GOLDEN = sorted(p for p in PROJECTS.glob("*/data/eval/golden.jsonl") if "10-" not in p.parts[-4])


@pytest.mark.parametrize("path", GOLDEN, ids=lambda p: p.parts[-4])
def test_key_facts_are_groups(path):
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            key_facts_ok("", json.loads(line).get("key_facts", []))  # TypeError on a flat list
