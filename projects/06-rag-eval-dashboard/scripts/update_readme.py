"""Rewrite the results section of README.md from saved runs.

Usage:  uv run python projects/06-rag-eval-dashboard/scripts/update_readme.py RUN [BEFORE_RUN]
RUN is the reported run; BEFORE_RUN (optional) is the run on labels before adjudication.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
README = PROJECT / "README.md"
START, END = "<!-- results:start -->", "<!-- results:end -->"
LABELS = ("correct", "grounded")


def pct(x) -> str:
    return "–" if x is None else f"{x * 100:.0f}%"


def num(x) -> str:
    return "–" if x is None else f"{x:.2f}"


def render(run: dict, name: str, before: dict | None, before_name: str | None) -> str:
    m, graders = run["meta"], run["graders"]
    lc = m["label_counts"]
    out = [
        f"From [`results/{name}`](results/{name}): {m['n_items']} answers "
        f"(correct {lc['correct']['true']} / not {lc['correct']['false']}, "
        f"grounded {lc['grounded']['true']} / not {lc['grounded']['false']}), "
        f"judges at temperature {m['temperature']}, Ollama `think` = {m['ollama_think']}, "
        f"commit `{m['git_commit'][:7]}`, run on {m['started_utc'][:10]} "
        f"({m['duration_s']:.0f} s in total).",
        "",
        "**Agreement with the human labels** (all 72 answers)",
        "",
        "| Grader | Label | Accuracy (95% CI) | Cohen's kappa | False pass rate | Unreadable |",
        "|---|---|---|---|---|---|",
    ]
    for g_name, g in graders.items():
        for label in LABELS:
            r = g["scores"][label]["all"]
            lo, hi = r["accuracy_ci95"]
            out.append(
                f"| {g_name} | {label} | {pct(r['accuracy'])} ({pct(lo)}–{pct(hi)})"
                f" | {num(r['kappa'])} | {pct(r['false_pass_rate'])} | {r['n_invalid']} |"
            )

    out += [
        "",
        "**Accuracy by error type** (perturbed answers only; every answer in a column has the "
        "same human label, so kappa is not meaningful here)",
        "",
        "| Grader | correct · wrong fact (n=26) | correct · added claim (n=10) "
        "| grounded · wrong fact (n=26) | grounded · added claim (n=10) |",
        "|---|---|---|---|---|",
    ]
    for g_name, g in graders.items():
        s = g["scores"]
        cells = [
            pct(s[label][f"type={t}"]["accuracy"])
            for label in LABELS
            for t in ("wrong_fact", "unsupported_addition")
        ]
        out.append(f"| {g_name} | " + " | ".join(cells) + " |")

    out += [
        "",
        "**Kappa by language**",
        "",
        "| Grader | correct · sv | correct · en | grounded · sv | grounded · en |",
        "|---|---|---|---|---|",
    ]
    for g_name, g in graders.items():
        s = g["scores"]
        cells = [
            num(s[label][f"lang={lang}"]["kappa"]) for label in LABELS for lang in ("sv", "en")
        ]
        out.append(f"| {g_name} | " + " | ".join(cells) + " |")

    out += [
        "",
        "**Judge vs baseline on the same items** (exact McNemar test)",
        "",
        "| Label | Judge | Judge right, baseline wrong | Baseline right, judge wrong | p |",
        "|---|---|---|---|---|",
    ]
    for label, by_model in run["comparisons_vs_baseline"].items():
        for model, c in by_model.items():
            out.append(
                f"| {label} | {model} | {c['a_only']} | {c['b_only']} | {c['p_value']:.3f} |"
            )

    out += [
        "",
        "**Cost per judgement** (local GPU, so the money cost is 0)",
        "",
        "| Judge | Latency p50 (s) | p95 (s) | Tokens in / out (72 calls) |",
        "|---|---|---|---|",
    ]
    for g_name, g in graders.items():
        if g["kind"] != "llm":
            continue
        lat = g["latency"]
        out.append(
            f"| {g_name} | {lat['p50_s']:.2f} | {lat['p95_s']:.2f}"
            f" | {g['tokens_in']:,} / {g['tokens_out']:,} |"
        )

    if before:
        out += [
            "",
            f"**Before label adjudication** ([`results/{before_name}`](results/{before_name})): "
            "accuracy / kappa on `correct`: "
            + ", ".join(
                f"{n} {pct(g['scores']['correct']['all']['accuracy'])} / "
                f"{num(g['scores']['correct']['all']['kappa'])}"
                for n, g in before["graders"].items()
            )
            + ". The `grounded` labels did not change; gemma3:4b changed one `grounded` "
            "verdict between the two runs (see Limitations).",
        ]
    return "\n".join(out)


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    run_path = Path(sys.argv[1])
    before_path = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    run = json.loads(run_path.read_text(encoding="utf-8"))
    before = json.loads(before_path.read_text(encoding="utf-8")) if before_path else None
    text = README.read_text(encoding="utf-8")
    if START not in text or END not in text:
        print(f"README.md is missing the {START} / {END} markers")
        return 1
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    body = render(run, run_path.name, before, before_path.name if before_path else None)
    README.write_text(f"{head}{START}\n{body}\n{END}{tail}", encoding="utf-8")
    print(f"README results updated from {run_path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
