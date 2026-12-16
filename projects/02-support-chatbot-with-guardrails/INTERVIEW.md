# Interview notes – 02 Support Chatbot with Guardrails

All numbers come from [`results/2026-12-15_3.json`](results/2026-12-15_3.json) (commit `d996a1c`,
2026-12-15): 60 golden questions, 22 answerable in-scope, `qwen2.5:7b` via Ollama, BM25 over
SOU 2026:43.

## Five likely questions

**1. How do you guarantee that no personal data reaches the LLM?**
PII (e-mail, phone, personnummer, and names after a cue like "jag heter") is masked with
regex before the prompt is built, for both the current question and the history. A unit test
sends all four types through the pipeline and asserts none reaches the LLM. Every personnummer
candidate is masked even if Luhn fails. I don't claim a guarantee: names without a cue are
missed. The saved run found 0 of 18 PII-marked items echoed in the bot's answer (Wilson CI:
0 % – 18 %); that measures the answer, not the prompt.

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
No. On 22 answerable in-scope questions, 3 (14 %) contained all key facts (Wilson CI: 5 % –
33 %), and 18 of 22 were refusals ("Jag vet inte" / "I don't know"). Refusing beats guessing,
but the SOU is a legislative inquiry, not a FAQ, so most support questions have no direct
answer in it. All 22 answers carry an `[n]` citation mark, but that includes refusals, so it
says nothing about groundedness.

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
   redaction are all regex-based and unit-testable. This keeps latency predictable (mean 0.20 s
   per turn) and makes failures easy to explain.
3. **Citations from chunk metadata, not the model.** The model writes `[n]`; code resolves
   `n` to file and page from the excerpts actually sent. Invalid citations are removed, and an
   answer without a valid citation is refused.

## What went wrong and how it was solved

- **My own metric overstated quality.** 18 golden rows stored key facts as a flat list, so the
  checker compared single characters and counted "Jag vet inte" as correct. The first reported
  50 % was really 27 % (6/22) for that same run; with the new prompt it is 14 % (3/22). I made the checker reject flat lists and never accept a
  refusal, regrouped the rows from the question and the SOU (never from model answers), and
  rescored every saved run. The README lists the before and after numbers.
- **18 of 22 answerable questions got "I don't know".** The SOU text is a legislative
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
- **Commit showed `-dirty`.** The first results file was saved while uncommitted changes
  existed. Later runs were made on a clean tree, so each number maps to an exact commit.