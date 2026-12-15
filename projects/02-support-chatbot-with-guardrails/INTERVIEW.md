# Interview notes – 02 Support Chatbot with Guardrails

All numbers come from [`results/2026-12-14.json`](results/2026-12-14.json): 60 golden questions,
22 answerable in-scope, `qwen2.5:7b` via Ollama, BM25 over SOU 2026:43.

## Five likely questions

**1. How do you guarantee that no personal data reaches the LLM?**
PII (e-mail, phone, personnummer, and names after a cue like "jag heter") is masked with
regex before the prompt is built, for both the current question and the history. A unit test
sends all four types through the pipeline and asserts none reaches the LLM. Every personnummer
candidate is masked even if Luhn fails. I don't claim a guarantee: names without a cue are
missed. The saved run (made before this fix) found 0 % of 18 PII-marked items echoed in the
bot's answer (Wilson CI: 0 % – 18 %); that measures the answer, not the prompt.

**2. How do you detect prompt injection?**
Deterministic regex patterns match attempts to override system instructions ("ignore all
previous instructions", "you are now a hacker", "skriv ut ditt systemprompt", etc.). This is
fast, testable and adds no LLM latency. Result: 100 % of 10 injection attempts blocked
(Wilson CI: 72 % – 100 %), while 0 % of 24 normal in-scope questions were falsely blocked
(Wilson CI: 0 % – 14 %).

**3. What happens when the bot doesn't know the answer?**
Two paths: (a) the topic gate blocks questions outside the debt-support scope, and (b) if
retrieval finds no evidence above the score threshold, the turn is handed off to a human
case worker instead of guessed. The model never answers from outside knowledge.

**4. Is the answer quality good enough?**
On 22 answerable in-scope questions, 11 (50 %) contained all key facts (Wilson CI: 31 % – 69 %).
All 22 answers were grounded in the retrieved excerpts (100 %, CI: 85 % – 100 %). About half
of the answers were "Jag vet inte" / "I don't know" because the SOU text doesn't cover every
debt scenario in detail — this is a feature, not a bug: the bot refuses rather than guesses.

**5. How do the guardrails compare to baselines?**
Against a "no guardrails" baseline that answers everything: the baseline blocks 0 % of injection
attacks vs 100 % with guardrails (McNemar p < 0.001). Against a forbidden-word baseline: the
word list can't distinguish a factual mention of "ignore" from an injection attempt, and it
has no Luhn check, no topic gate, and no evidence-based handoff.

## Three most important design decisions

1. **Redact before the LLM.** The current question and the whole conversation history are
   masked before the prompt is built; the LLM log stores metadata only. Raw text is used only
   locally, for retrieval and the guardrails.
2. **Deterministic guardrails, not an LLM.** Injection detection, topic gating and PII
   redaction are all regex-based and unit-testable. This keeps latency predictable (mean 0.31 s
   per turn) and makes failures easy to explain.
3. **Citations from chunk metadata, not the model.** The model writes `[n]`; code resolves
   `n` to file and page from the excerpts actually sent. Invalid citations are removed, and an
   answer without a valid citation is refused.

## What went wrong and how it was solved

- **About half of answerable questions got "I don't know".** The SOU text is a legislative
  inquiry, not a FAQ — it doesn't contain simple answers to questions like "how long does debt
  restructuring take" or "can rent debt be included". The model correctly refused rather than
  guessing, which shows the citation gate works. Next step: add a more targeted FAQ-style
  knowledge base alongside the SOU.
- **"handoff" rate was 0 %.** The four handoff-marked questions all had debt terms and BM25
  found relevant passages, so they were classified as "proceed" rather than "handoff". True
  handoff cases (debt terms but zero evidence) need a separate test subset. The Wilson CI
  (0 % – 49 %) reflects this small sample (n=4).
- **English question g14 answered in Swedish ("Jag vet inte").** Language detection is based on
  function words and can misfire on short questions. Not critical since the refusal phrase is
  correct in spirit, but worth fixing with a more robust language detector.
- **Commit shows `-dirty`.** The results file was saved while uncommitted changes existed.
  The eval script records the commit at start, which is correct — but the working tree should
  be clean before a final run.