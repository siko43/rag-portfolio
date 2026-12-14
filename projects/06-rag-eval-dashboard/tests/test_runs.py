import json

import pytest

from eval_dashboard.runs import (
    detect_kind,
    discover_runs,
    doc_qa_compare,
    doc_qa_table,
    judge_items,
    judge_table,
)


def q(qid, answerable=True, key=True, cite=True, refused=False, answer="a"):
    return {"id": qid, "answerable": answerable, "vector_hit@5": True, "key_facts_ok": key,
            "citation_correct": cite, "refused": refused, "answer": answer}  # fmt: skip


def doc_run(questions):
    config = {"chunk_size_words": 100, "answers": {}, "questions": questions}
    return {"meta": {"git_commit": "abc1234"}, "configs": [config]}


JUDGE_RUN = {
    "meta": {"git_commit": "def5678"},
    "graders": {
        "j": {
            "verdicts": {"x": {"correct": True, "grounded": False}},
            "scores": {
                "correct": {"all": {"n": 1, "n_invalid": 0, "accuracy": 1.0, "kappa": 1.0}},
                "grounded": {"all": {"n": 1, "n_invalid": 0, "accuracy": 0.0, "kappa": 0.0}},
            },
        }
    },
    "items": [{"item_id": "x", "lang": "sv", "kind": "original", "perturbation_type": None,
               "labels": {"correct": True, "grounded": True}, "answer": "A"}],
}  # fmt: skip


def test_detect_kind():
    assert detect_kind(doc_run([])) == "doc_qa"
    assert detect_kind(JUDGE_RUN) == "judge"
    assert detect_kind({"meta": {}}) is None


def test_discover_runs_finds_both_kinds(tmp_path):
    for project, run in (("01-a", doc_run([])), ("06-b", JUDGE_RUN)):
        d = tmp_path / "projects" / project / "results"
        d.mkdir(parents=True)
        (d / "2026-12-14.json").write_text(json.dumps(run), encoding="utf-8")
    (tmp_path / "projects" / "06-b" / "results" / "other.json").write_text("{}")
    runs = discover_runs(tmp_path)
    assert [(r.project, r.kind) for r in runs] == [("01-a", "doc_qa"), ("06-b", "judge")]
    assert runs[0].label == "01-a / 2026-12-14.json (abc1234)"


def test_doc_qa_table_recomputes_rates_with_intervals():
    run = doc_run([q("g1"), q("g2", key=False), q("g3", answerable=False, refused=True)])
    [row] = doc_qa_table(run)
    assert row["key_facts"]["rate"] == 0.5 and row["key_facts"]["n"] == 2
    assert row["key_facts"]["lo"] < 0.5 < row["key_facts"]["hi"]
    assert row["refused_unanswerable"]["rate"] == 1.0


def test_doc_qa_compare_lists_flips():
    a = doc_run([q("g1"), q("g2", key=False), q("g3")])
    b = doc_run([q("g1", key=False), q("g2", key=False), q("g3")])
    cmp = doc_qa_compare(a, b, 100)
    assert cmp["n"] == 3
    assert [f["id"] for f in cmp["flips"]] == ["g1"]
    assert cmp["mcnemar"]["p_value"] == pytest.approx(1.0)


def test_judge_table_and_disagreement_filter():
    rows = judge_table(JUDGE_RUN)
    assert {(r["label"], r["accuracy"]) for r in rows} == {("correct", 1.0), ("grounded", 0.0)}
    assert len(judge_items(JUDGE_RUN, only_disagreements=True)) == 1
    agreeing = {**JUDGE_RUN, "items": [{**JUDGE_RUN["items"][0],
                "labels": {"correct": True, "grounded": False}}]}  # fmt: skip
    assert judge_items(agreeing, only_disagreements=True) == []
