"""Build the judge evaluation set: real answers from project 01 plus hand-written perturbations.

Every real answer that reached the user (not refused) gets a human label. Every real answer
also gets one perturbed copy with a known error, whose label follows from how it was made:

  wrong_fact            a fact was replaced -> not correct, not grounded
  unsupported_addition  an invented sentence was added -> correctness unchanged, not grounded

Perturbations make the set balanced. Without them almost every answer is correct, and a judge
that always says "correct" would look excellent.
"""

from __future__ import annotations

PERTURBATION_TYPES = ("wrong_fact", "unsupported_addition")


class JudgeSetError(ValueError):
    """The inputs do not line up (missing label, ambiguous replacement, ...)."""


def apply_perturbation(answer: str, find: str, replace: str) -> str:
    count = answer.count(find)
    if count != 1:
        raise JudgeSetError(f"{find!r} occurs {count} times in answer, expected exactly 1")
    return answer.replace(find, replace)


def perturbed_labels(original: dict, ptype: str, correct_override: bool | None = None) -> dict:
    """Labels follow from the perturbation type. `correct_override` records a documented
    adjudication, when the changed detail turned out not to be part of the reference answer."""
    if ptype == "wrong_fact":
        labels = {"correct": False, "grounded": False}
    elif ptype == "unsupported_addition":
        labels = {"correct": original["correct"], "grounded": False}
    else:
        raise JudgeSetError(f"unknown perturbation type {ptype!r}")
    if correct_override is not None:
        labels["correct"] = correct_override
    return labels


def build_items(
    results: dict,
    golden: list[dict],
    references: list[dict],
    labels: list[dict],
    perturbations: list[dict],
) -> list[dict]:
    """Combine a project-01 results file with labels and perturbations into judge items."""
    questions = {g["id"]: g for g in golden}
    refs = {r["id"]: r["reference"] for r in references}
    label_by_key = {(lab["size"], lab["id"]): lab for lab in labels}
    pert_by_key = {(p["size"], p["id"]): p for p in perturbations}

    items: list[dict] = []
    seen: set[tuple[int, str]] = set()
    for config in results["configs"]:
        size = config["chunk_size_words"]
        for q in config["questions"]:
            if q["refused"]:
                continue
            key = (size, q["id"])
            seen.add(key)
            if key not in label_by_key:
                raise JudgeSetError(f"no human label for answer {key}")
            if key not in pert_by_key:
                raise JudgeSetError(f"no perturbation for answer {key}")
            if not q.get("excerpts"):
                raise JudgeSetError(f"answer {key} has no saved excerpts (old results file?)")

            lab, pert = label_by_key[key], pert_by_key[key]
            base = {
                "size": size,
                "qid": q["id"],
                "lang": q["lang"],
                "question": questions[q["id"]]["question"],
                "reference": refs[q["id"]],
                "excerpts": [
                    {"n": e["n"], "file": e["file"], "page": e["page"], "text": e["text"]}
                    for e in q["excerpts"]
                ],
            }
            original_labels = {"correct": lab["correct"], "grounded": lab["grounded"]}
            items.append(
                {
                    "item_id": f"w{size}-{q['id']}-orig",
                    **base,
                    "kind": "original",
                    "perturbation_type": None,
                    "answer": q["answer"],
                    "labels": original_labels,
                    "note": lab["note"],
                }
            )
            items.append(
                {
                    "item_id": f"w{size}-{q['id']}-pert",
                    **base,
                    "kind": "perturbed",
                    "perturbation_type": pert["type"],
                    "answer": apply_perturbation(q["answer"], pert["find"], pert["replace"]),
                    "labels": perturbed_labels(
                        original_labels, pert["type"], pert.get("correct_override")
                    ),
                    "note": pert["note"],
                }
            )

    for name, keys in (("labels", label_by_key), ("perturbations", pert_by_key)):
        extra = set(keys) - seen
        if extra:
            raise JudgeSetError(f"{name} refer to answers that do not exist: {sorted(extra)}")
    return items
