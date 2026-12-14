# Interview notes · 06 RAG Evaluation Dashboard

All numbers come from [`results/2026-12-14_2.json`](results/2026-12-14_2.json) unless stated otherwise.

## 5 likely questions

**1. How do you know your LLM judge is any good?**
I don't trust it until it has been checked against human labels. I built a set of 72 answers
labelled by hand on two questions: is the answer correct, and is it grounded in the excerpts.
I measure agreement with accuracy, a Wilson interval, Cohen's kappa and the false pass rate.
The best judge, qwen2.5:7b, reaches 88% accuracy (78–93%) and kappa 0.75 on groundedness.
It still lets 22% of ungrounded answers through, so I would use it as a filter that flags
answers for a human, not as the final word.

**2. Why not just report accuracy?**
Because of class balance. 35 of the 36 real RAG answers were correct, so a judge that always
says "correct" would score 97% on them. That is why I added 36 perturbed answers. I also
report kappa, which corrects for chance agreement, and the false pass rate, which is the
error that matters for an evaluator. On correctness gemma3:4b gets 83% accuracy, which sounds
fine, but kappa is only 0.61 and it passes 44% of wrong answers.

**3. Did the LLM judge beat a simple baseline?**
On groundedness, yes, clearly. The baseline checks whether every number in the answer appears
in the excerpts. It lets 73% of ungrounded answers through. qwen2.5:7b is right on 21 items
where the baseline is wrong and wrong on 3 where the baseline is right (exact McNemar,
p < 0.001).
On correctness, no. Key-fact matching scored 96% and the two qwen judges are statistically
indistinguishable from it (p = 1.0 and 0.51). I report that openly. It also tells you something:
when you already have a hand-made key-fact list, a judge adds little on correctness. Its value
is in groundedness, which string matching cannot do.

**4. What is the judge worst at?**
Invented additions. When I appended a made-up sentence to a correct answer, the best judge
flagged only 50% of them as ungrounded (5 of 10). qwen3:8b flagged 40% and gemma3:4b 0%.
Changed facts were caught 88% of the time. A judge that has to verify the whole answer at once
seems to anchor on the part that matches the reference. My next step would be to split the
answer into claims and check each one.

**5. Is 72 items enough?**
For telling a good judge from a bad one, yes. For fine comparisons, no.
- gemma3 vs qwen2.5 on groundedness: the 95% intervals (50–72% vs 78–93%) do not overlap.
- qwen2.5 vs qwen3: 88% vs 83%. The intervals overlap heavily, and I would not claim a
  winner without more data.
The added-claim subset has only 10 items, so "50%" there really means "somewhere between
roughly 20% and 80%".

## 3 key design decisions

1. **Perturbations instead of waiting for real errors.** Project 01 produced only one wrong
   answer among 36. Instead of labelling hundreds more answers, I wrote one controlled error
   per answer, in two types: changed fact and added claim. The label follows from the type,
   so the set is balanced and every error is known. Several replacements reuse a value from
   elsewhere in the same document, so the judge cannot spot them just because a number is
   unfamiliar.
2. **Two separate verdicts, correct and grounded.** They come apart in practice. An answer can
   be correct but include an invented sentence. The baselines and judges differ completely on
   these two axes, and one combined score would hide that.
3. **A strict parser and read-only dashboard.** An unreadable judge reply is counted as such,
   never guessed. That is why qwen3:8b shows 3 unreadable replies instead of quietly inflated
   numbers. The dashboard only reads saved JSON, so every number on screen can be traced to a
   committed file and a commit hash.

## What went wrong and how I solved it

- **qwen3:8b used its whole token budget on hidden reasoning.** On the first probe it returned
  nothing readable, because 300 output tokens went into its thinking. I added an `OLLAMA_THINK`
  setting to the shared LLM client and ran every judge with thinking off. That is recorded in
  each result file.
- **The original results did not store what the model had seen.** Judging groundedness needs
  the exact excerpts, so I added them to project 01's result file. I then re-ran 01 and
  verified that all 60 answers and citations were identical to the first run.
- **One of my own labels was wrong.** After the first run I reviewed every item where at least
  2 of 3 judges disagreed with me. In one case the changed detail (an ordinal) was not part of
  the reference answer, so by my own rule the answer was still correct. I fixed it as a
  documented override and committed the run from before the change. The README shows both runs.
  I also note that reviewing only disagreements can only move numbers in the judges' favour.
- **Identical runs were not identical.** At temperature 0, gemma3:4b changed one verdict
  between the two runs. I now state that run-to-run variance is not measured yet, rather than
  presenting one run as exact.
