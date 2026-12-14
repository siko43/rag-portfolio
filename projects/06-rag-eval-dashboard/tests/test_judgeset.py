import pytest

from eval_dashboard.judgeset import (
    JudgeSetError,
    apply_perturbation,
    build_items,
    perturbed_labels,
)

EXCERPTS = [{"n": 1, "chunk_id": "a:p3:c0", "file": "a.pdf", "page": 3, "score": 0.9, "text": "x"}]
RESULTS = {
    "configs": [
        {
            "chunk_size_words": 100,
            "questions": [
                {"id": "g01", "lang": "sv", "refused": False, "answer": "Tre år [1].",
                 "excerpts": EXCERPTS},
                {"id": "g02", "lang": "en", "refused": True, "answer": "I don't know",
                 "excerpts": []},
            ],
        }
    ]
}  # fmt: skip
GOLDEN = [{"id": "g01", "question": "Hur länge?"}, {"id": "g02", "question": "How?"}]
REFS = [{"id": "g01", "reference": "Tre år."}, {"id": "g02", "reference": "-"}]
LABELS = [{"size": 100, "id": "g01", "correct": True, "grounded": True, "note": ""}]
PERTS = [{"size": 100, "id": "g01", "type": "wrong_fact", "find": "Tre", "replace": "Fem",
          "note": ""}]  # fmt: skip


def test_builds_original_and_perturbed_item_and_skips_refusals():
    items = build_items(RESULTS, GOLDEN, REFS, LABELS, PERTS)
    assert [i["item_id"] for i in items] == ["w100-g01-orig", "w100-g01-pert"]
    orig, pert = items
    assert orig["labels"] == {"correct": True, "grounded": True}
    assert pert["answer"] == "Fem år [1]."
    assert pert["labels"] == {"correct": False, "grounded": False}
    assert orig["question"] == "Hur länge?" and orig["reference"] == "Tre år."
    assert orig["excerpts"] == [{"n": 1, "file": "a.pdf", "page": 3, "text": "x"}]


def test_unsupported_addition_keeps_correctness():
    assert perturbed_labels({"correct": True}, "unsupported_addition") == {
        "correct": True,
        "grounded": False,
    }
    assert perturbed_labels({"correct": False}, "unsupported_addition")["correct"] is False
    with pytest.raises(JudgeSetError):
        perturbed_labels({"correct": True}, "typo")


def test_replacement_must_match_exactly_once():
    assert apply_perturbation("a b", "a", "c") == "c b"
    with pytest.raises(JudgeSetError, match="0 times"):
        apply_perturbation("a b", "z", "c")
    with pytest.raises(JudgeSetError, match="2 times"):
        apply_perturbation("a a", "a", "c")


def test_missing_label_or_unknown_key_fails_loudly():
    with pytest.raises(JudgeSetError, match="no human label"):
        build_items(RESULTS, GOLDEN, REFS, [], PERTS)
    extra = PERTS + [{**PERTS[0], "id": "g99"}]
    with pytest.raises(JudgeSetError, match="do not exist"):
        build_items(RESULTS, GOLDEN, REFS, LABELS, extra)


def test_old_results_without_excerpts_are_rejected():
    old = {"configs": [{"chunk_size_words": 100, "questions": [
        {**RESULTS["configs"][0]["questions"][0], "excerpts": []}]}]}  # fmt: skip
    with pytest.raises(JudgeSetError, match="no saved excerpts"):
        build_items(old, GOLDEN, REFS, LABELS, PERTS)


def test_correct_override_records_adjudication():
    labels = perturbed_labels({"correct": True}, "wrong_fact", correct_override=True)
    assert labels == {"correct": True, "grounded": False}
