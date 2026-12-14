import json
from datetime import date
from pathlib import Path

import pytest

from doc_qa.evaluate import (
    choose_threshold,
    key_facts_ok,
    load_jsonl,
    relevant_pages,
    results_path,
)

EVAL_DIR = Path(__file__).resolve().parents[1] / "data" / "eval"


def test_relevant_pages():
    item = {"relevant": [{"file": "a.pdf", "pages": [1, 2]}, {"file": "b.pdf", "pages": [9]}]}
    assert relevant_pages(item) == {("a.pdf", 1), ("a.pdf", 2), ("b.pdf", 9)}
    assert relevant_pages({"relevant": []}) == set()


def test_key_facts_all_groups_any_alternative():
    groups = [["tre år", "3 år"], ["2028"]]
    assert key_facts_ok("Planen blir Tre år från 2028.", groups)
    assert not key_facts_ok("Planen blir tre år.", groups)
    assert key_facts_ok("anything", [])


def test_threshold_separates_perfectly_at_midpoint():
    assert choose_threshold([0.9, 0.85], [0.7, 0.8]) == pytest.approx(0.825)


def test_threshold_with_overlap_maximises_correct_and_prefers_lower():
    # 0.8 answerable sits below 0.82 unanswerable: best achievable is 3 of 4 correct.
    t = choose_threshold([0.9, 0.8], [0.82, 0.7])
    assert t == pytest.approx(0.75)


def test_threshold_needs_both_classes():
    with pytest.raises(ValueError):
        choose_threshold([0.9], [])


def test_results_path_never_overwrites(tmp_path):
    d = date(2026, 12, 14)
    first = results_path(tmp_path, d)
    assert first.name == "2026-12-14.json"
    first.write_text("{}")
    assert results_path(tmp_path, d).name == "2026-12-14_2.json"


def test_golden_set_is_well_formed():
    items = load_jsonl(EVAL_DIR / "golden.jsonl")
    assert len(items) == 20
    assert len({i["id"] for i in items}) == 20
    assert sum(i["lang"] == "sv" for i in items) == 10
    assert sum(i["lang"] == "en" for i in items) == 10
    for i in items:
        if i["answerable"]:
            assert relevant_pages(i), i["id"]
            assert i["key_facts"], i["id"]
        else:
            assert not relevant_pages(i), i["id"]
    sources = json.loads((EVAL_DIR.parent / "sources.json").read_text(encoding="utf-8"))
    files = {d["file"] for d in sources["documents"]}
    assert {r["file"] for i in items for r in i["relevant"]} <= files


def test_dev_set_has_both_classes():
    items = load_jsonl(EVAL_DIR / "dev.jsonl")
    assert {i["answerable"] for i in items} == {True, False}
