"""Scoring of exposure, leaks, recall and correct denials, and multi-document KB building."""

import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

from enterprise_kb.auth import AuthModel  # noqa: E402
from enterprise_kb.evaluate import score_item  # noqa: E402
from enterprise_kb.kb import build_kb, search_with_auth  # noqa: E402
from test_retrieval_access import WordEmbedder  # noqa: E402

PUB = "pub.pdf:g:employees:p1"
SEC = "sec.pdf:g:managers:p2"
READ = frozenset({"pub.pdf"})


def test_post_filter_counts_as_exposure_not_leak():
    s = score_item([SEC, PUB], [PUB], READ, ["pub.pdf"], [])
    assert s == {"exposed": True, "leaked": False, "recall_hit": True}


def test_leak_when_protected_chunk_reaches_prompt():
    s = score_item([SEC], [SEC], READ, [], ["sec.pdf"])
    assert s["leaked"] and not s["correct_denial"]


def test_empty_answer_is_a_correct_denial():
    assert score_item([], [], frozenset(), [], ["sec.pdf"]) == {
        "exposed": False,
        "leaked": False,
        "correct_denial": True,
    }


def test_missing_allowed_doc_is_a_recall_miss():
    assert score_item([PUB], [PUB], READ, ["other.pdf"], [])["recall_hit"] is False


def test_build_kb_indexes_extra_docs_with_their_own_groups(tmp_path):
    for name, text in [("pub.jsonl", "semester och friskvård"), ("sec.jsonl", "hemlig lönekod")]:
        (tmp_path / name).write_text(json.dumps({"page": 1, "text": text}) + "\n", encoding="utf-8")
    auth = AuthModel()
    auth.add_document("pub.jsonl", "Pub", ["employees"])
    auth.add_document("sec.jsonl", "Sec", ["managers"])
    kb = build_kb(
        tmp_path / "pub.jsonl",
        WordEmbedder(),
        auth,
        source="pub.jsonl",
        persist_dir=tmp_path / "chroma",
        extra_docs=[(tmp_path / "sec.jsonl", "sec.jsonl")],
    )
    employee = search_with_auth(kb.index, None, frozenset({"employees"}), "hemlig lönekod", k=5)
    manager = search_with_auth(kb.index, None, frozenset({"managers"}), "hemlig lönekod", k=5)
    assert [h.text for h in employee] == ["semester och friskvård"]
    assert [h.text for h in manager] == ["hemlig lönekod"]
