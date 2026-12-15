# 06 · RAG Evaluation Dashboard

How closely can a small local LLM grade RAG answers against an AI-created reference set,
in Swedish and English? This project reports agreement with those labels and puts saved
runs into a dashboard. The labels have not yet been independently reviewed by the user.

## The problem

Project 01 showed two weaknesses in the usual way of scoring RAG:
- **A correct citation is not a correct answer.** One answer cited the right page and stated
  the wrong date.
- **Key-fact substring matching is coarse.** It needs a hand-written fact list per question.

An LLM judge needs independently checked labels to establish agreement with people. The
available labels are AI-created and unreviewed by the user. With 20–70 items, a
difference of one or two answers is also noise, so the dashboard shows confidence intervals
and paired tests instead of bare percentages.

## How it works

```mermaid
flowchart LR
    R01[01 results with<br/>excerpts shown to LLM] --> B[build_judge_set.py]
    L[AI-created labels<br/>36 real answers] --> B
    P[36 AI-created<br/>perturbations] --> B
    B --> J[(judge_set.jsonl<br/>72 answers)]
    J --> E[run_eval.py]
    E --> Q1[qwen2.5:7b]
    E --> Q2[qwen3:8b]
    E --> Q3[gemma3:4b]
    E --> BL[baselines:<br/>key facts · numbers in excerpts]
    Q1 & Q2 & Q3 & BL --> S[agreement vs reference labels:<br/>accuracy + Wilson CI, kappa,<br/>false passes, McNemar]
    S --> RES[(results/*.json)]
    RES --> D[Streamlit dashboard]
```

- **The judge** (`core/judge.py`) sees the question, a reference answer, the excerpts the
  RAG system was shown, and the answer. It returns JSON with two independent verdicts:
  - `correct`: same answer as the reference.
  - `grounded`: every claim is stated in the excerpts.
  A reply that does not parse is counted as *unreadable*. It is never guessed.
- **Statistics** (`core/stats.py`) are written in plain Python: Wilson interval, bootstrap,
  exact McNemar, Cohen's kappa.
- **The dashboard** (`app.py`) only reads `projects/*/results/*.json`. No model is loaded, so it
  runs without Ollama.

## Run it

```bash
uv sync && ollama pull qwen2.5:7b && ollama pull qwen3:8b && ollama pull gemma3:4b
uv run python projects/06-rag-eval-dashboard/scripts/build_judge_set.py   # 72 labelled answers
uv run python projects/06-rag-eval-dashboard/scripts/run_eval.py          # writes results/<date>.json
uv run streamlit run projects/06-rag-eval-dashboard/app.py                 # dashboard over all runs
```

## Data

The answers come from project 01 ([`01 results/2026-12-14_2.json`](../01-document-qa/results/2026-12-14_2.json)),
so the document source and license are those of project 01: SOU reports from Riksdagens öppna
data, free to reuse with attribution. Source: The Swedish Parliament (Sveriges riksdag).

**The judge set** (`data/eval/`) has 72 answers, 38 in Swedish and 34 in English.
- **36 real answers:** every answer project 01 actually gave (not refused) across the three
  chunk sizes. AI-created labels compare claims with the excerpts (`labels_original.jsonl`);
  they have not been independently reviewed by the user. 35 are labelled correct and grounded,
  1 is labelled neither.
- **36 perturbed copies, one per real answer** (`perturbations.jsonl`). Their labels follow from
  how they were made:
  - *wrong fact* (26): a date, amount, name or agency is replaced. Several replacements appear
    elsewhere in the same report, for example a cost figure from another part of the impact
    assessment instead of the one asked about, so a judge cannot catch them by noticing that
    a number is foreign to the document. Label: not correct, not grounded.
  - *added claim* (10): an invented sentence is added to an otherwise unchanged answer. Label:
    correctness unchanged, not grounded.

Without the perturbations, almost every answer would be correct, and a judge that always says
"correct" would look excellent. That is why kappa and the false pass rate are reported.

**The labelling rule for `correct`:** the answer matches the reference answer. Extra details make
it incorrect only if they contradict the reference. Under this rule an answer with an invented
but non-contradicting addition is still *correct* (but not grounded).

## Results

<!-- results:start -->
From [`results/2026-12-14_2.json`](results/2026-12-14_2.json): 72 answers (correct 45 / not 27, grounded 35 / not 37), judges at temperature 0.0, Ollama `think` = False, commit `a277fb0`, run on 2026-12-14 (143 s in total).

**Agreement with the reference labels** (all 72 answers)

| Grader | Label | Accuracy (95% CI) | Cohen's kappa | False pass rate | Unreadable |
|---|---|---|---|---|---|
| baseline | correct | 96% (88%–99%) | 0.91 | 11% | 0 |
| baseline | grounded | 62% (51%–73%) | 0.26 | 73% | 0 |
| qwen2.5:7b | correct | 94% (87%–98%) | 0.88 | 4% | 0 |
| qwen2.5:7b | grounded | 88% (78%–93%) | 0.75 | 22% | 0 |
| qwen3:8b | correct | 96% (88%–99%) | 0.91 | 4% | 3 |
| qwen3:8b | grounded | 83% (72%–90%) | 0.66 | 33% | 3 |
| gemma3:4b | correct | 83% (73%–90%) | 0.61 | 44% | 0 |
| gemma3:4b | grounded | 61% (50%–72%) | 0.24 | 76% | 0 |

**Accuracy by error type** (perturbed answers only; every answer in a column has the same reference label, so kappa is not meaningful here)

| Grader | correct · wrong fact (n=26) | correct · added claim (n=10) | grounded · wrong fact (n=26) | grounded · added claim (n=10) |
|---|---|---|---|---|
| baseline | 88% | 100% | 31% | 20% |
| qwen2.5:7b | 96% | 70% | 88% | 50% |
| qwen3:8b | 96% | 80% | 76% | 40% |
| gemma3:4b | 62% | 90% | 35% | 0% |

**Kappa by language**

| Grader | correct · sv | correct · en | grounded · sv | grounded · en |
|---|---|---|---|---|
| baseline | 0.89 | 0.93 | 0.29 | 0.24 |
| qwen2.5:7b | 0.95 | 0.80 | 0.74 | 0.76 |
| qwen3:8b | 0.94 | 0.86 | 0.68 | 0.63 |
| gemma3:4b | 0.55 | 0.68 | 0.19 | 0.29 |

**Judge vs baseline on the same items** (exact McNemar test)

| Label | Judge | Judge right, baseline wrong | Baseline right, judge wrong | p |
|---|---|---|---|---|
| correct | qwen2.5:7b | 3 | 4 | 1.000 |
| correct | qwen3:8b | 3 | 6 | 0.508 |
| correct | gemma3:4b | 0 | 9 | 0.004 |
| grounded | qwen2.5:7b | 21 | 3 | 0.00028 |
| grounded | qwen3:8b | 18 | 6 | 0.023 |
| grounded | gemma3:4b | 7 | 8 | 1.000 |

**Cost per judgement** (local GPU, so the money cost is 0)

| Judge | Latency p50 (s) | p95 (s) | Tokens in / out (72 calls) |
|---|---|---|---|
| qwen2.5:7b | 0.47 | 1.03 | 155,215 / 2,558 |
| qwen3:8b | 0.64 | 1.13 | 155,791 / 3,230 |
| gemma3:4b | 0.47 | 0.79 | 143,188 / 4,005 |

**Before label adjudication** ([`results/2026-12-14.json`](results/2026-12-14.json)): accuracy / kappa on `correct`: baseline 94% / 0.88, qwen2.5:7b 93% / 0.85, qwen3:8b 94% / 0.88, gemma3:4b 83% / 0.62. The `grounded` labels did not change; gemma3:4b changed one `grounded` verdict between the two runs (see Limitations).
<!-- results:end -->

The existing `update_readme.py` still generates outdated human-label wording and rounds
the small p-value above to zero; check its output before using it.

### What the numbers say

**Groundedness is where a judge earns its place.** The numbers-in-excerpts baseline lets 73% of
ungrounded answers through, because it cannot see a swapped agency or an invented sentence
without numbers. qwen2.5:7b reaches kappa 0.75 and is right on 21 items where the baseline is
wrong, against 3 the other way (p < 0.001).

**On correctness, no judge beats the baseline.** Key-fact matching reaches 96%. qwen2.5:7b
(94%) and qwen3:8b (96%) are statistically indistinguishable from it (McNemar p = 1.0 and 0.51).
The baseline is strong here for a structural reason: the key facts and the perturbations are
about the same facts. A judge needs one reference answer per question, which is about the same
effort as a key-fact list. Its advantage is that it also judges groundedness, which the
key-fact check cannot do.

**Invented additions are the blind spot.** Even the best judge marks only half of the answers
with an added invented sentence as ungrounded (qwen2.5:7b 50%, qwen3:8b 40%, gemma3:4b 0%).
Changed facts are caught much better (88%). In practice a judge that checks claims one sentence
at a time would be needed.

**Bigger or newer is not automatically better.** qwen3:8b (thinking off) lets more ungrounded
answers through than qwen2.5:7b (33% vs 22%). It also produced 3 unreadable replies:
- two were valid JSON followed by an extra `}`;
- one had no closing brace.

gemma3:4b behaves like a rubber stamp: it calls every answer grounded except 9 and is no better
than the baseline on either label.

**Self-preference was not visible.** qwen2.5:7b wrote the original answers and was the best
grounded judge. It did not favour its own originals: on those it agreed with the reference labels
on all 36 for `correct` and 35 of 36 for `grounded`. The test is weak, though, since 35 of the 36 originals are labelled good.

## Limitations

- **AI-created reference labels and perturbations.** The labels have not been independently
  reviewed by the user; agreement with them is not measured agreement with a human.
- **Adjudication after seeing the judges.** After the first run the AI reviewed every item where at
  least 2 of 3 judges disagreed with the label, and changed one (`w500-g16`: the changed ordinal
  is not part of the reference answer). Reviewing only the disagreements can only move the
  numbers in the judges' favour, so the pre-adjudication numbers are shown too.
- **Perturbations are synthetic.** Real model errors are rarer and subtler. Only 1 of the 72
  errors is a real one.
- **One run per judge.** Even at temperature 0, gemma3:4b changed one verdict between two
  identical runs (`w250-g06-pert`). GPU inference is not bit-for-bit deterministic. Variance
  across runs is not measured yet.
- **The parser is strict.** It was fixed before the first run and not changed afterwards.
  Two of qwen3's unreadable replies would parse with a more lenient parser.
- **Local judges only.** A hosted model (Claude) as judge is not measured yet, because it costs
  money and needs approval.

## What I'd do next

1. **Claim-level grounding:** split the answer into sentences and judge each one against the
   excerpts. This targets the 50% miss rate on invented additions.
2. **Structured output** (Ollama JSON schema mode) instead of free-text JSON, to remove
   unreadable verdicts.
3. **A second annotator and inter-annotator kappa**, so the judges have a human ceiling to
   compare with.
4. **Repeat runs** to measure verdict variance, and a hosted judge for comparison, after
   approval of the cost.
5. **Use the best judge as a metric in project 01's eval**, next to key facts and citations.
