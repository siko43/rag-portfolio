# Handoff

Status as of 2026-12-16. Read `ROADMAP.md`, `.claude/napkin.md` and the project's `PLAN.md`
before changing anything.

## Rules from the owner

- One step at a time. After each step: run all tests and gitleaks, commit only when green,
  keep READMEs true, push, check CI.
- Local models only: Ollama `qwen2.5:7b`, `intfloat/multilingual-e5-small`. No paid APIs.
- Every number in a README or INTERVIEW must trace to a saved run in `results/` with commit
  hash and date. Show confidence intervals when n is small. Run evals on a clean tree.
- Golden-set answers (key facts) come from the source and the question, never from model
  answers. Never tune prompt or golden set to raise a number. When unsure, pick the stricter
  reading and say so in the README.
- Stop and ask if a test breaks or the work goes beyond the agreed steps.
- Do not start on project 10 until the owner says so.

## Checks

```bash
uv run ruff check . && uv run ruff format --check .
uv run pytest -q                      # 200 passed on 2026-12-16
gitleaks git --redact .               # history
# Files: scan every top-level path except .venv/ and .git/.
# `gitleaks dir .` reports ~129 hits, all inside third-party packages in .venv/.
```

## Done

| Commit  | What |
|---------|------|
| 52d39b9 | Docker: `.env` no longer copied into the build context, `.dockerignore` added |
| 40b4564 | Docs: unverified claims removed from READMEs and ROADMAP |
| 7583c25 | 08: permission filter inside retrieval (Chroma `where` on per-group flags); test proves no protected text reaches store results, prompt, answer, hits or citations |
| 5a90658 | 02: current question redacted before the prompt; phone/personnummer formats, cued names, overlap fix; tests per PII type |
| 8ce268d | 02: chat history keeps each question and answer once; injection attempts kept out of history |
| fb69b1d, 44c4939 | 02: run after history fix saved; prompt order = excerpts → earlier turns → current question once |
| ea0fc02 | 08: synthetic protected memo, 10 new golden questions, eval scores exposure / leak / recall / correct denial separately. **Note:** this commit also contains `02/results/2026-12-15_2.json` by mistake; history was not rewritten because it was already pushed. |
| 4f7f59b | core: `key_facts_ok` raises on flat key-fact lists and never counts a refusal as correct |
| d996a1c | 02: 18 flat key-fact rows regrouped (synonym groups from question + SOU); g41/g42 premise note |
| f3d0352, 709c514 | 02 and 08: eval results and corrected README / INTERVIEW |
| (this commit) | Key facts in 04, 05, 07, 08, 09 regrouped; format guard test; 02 INTERVIEW states 50 → 27 % (same run) and 14 % (new prompt) |

## Current numbers

- **02** (`results/2026-12-15_3.json`, commit d996a1c): correct key facts 3/22 (14 %, CI 5–33 %),
  18/22 refusals; injection blocked 10/10; false blocks 0/24; PII echoed in answer 0/18.
  Earlier reported 50 % was a measurement bug (refusals counted as correct); rescored 6/22.
- **08** (`results/2026-12-15.json`, commit ea0fc02): exposure 0/40 vs baseline 19/40; leaks into
  prompt 0/40 for both; recall 24/24 and correct denials 16/16 for both.

## Remaining

### Project 10 (on hold until the owner says go)
- `tests/` and `results/` are empty.
- `production_rag_api/cache.py` and `production_rag_api/evaluate.py` are missing but imported by
  `api.py` and `scripts/run_eval.py`; `api.py` builds the pipeline with `llm=None`.
- Dockerfile does `COPY data/ ./data/`, but there is no `data/` at the repository root, so the
  image cannot build. Docker build never verified.

### Project 02
- Answer quality is low (3/22): the SOU is a legislative inquiry, not a FAQ. A FAQ-style source
  would help; do not tune the prompt or golden set against the eval.
- The citation metric counts refusals with `[n]`, so it says nothing about groundedness.
- Names without a cue ("jag heter", "mvh" …) are not masked; the eval measures PII in the
  answer, not the prompt (unit tests cover the prompt).

### Project 08
- Small synthetic scenario (two documents, invented groups, self-written questions).
- Answer quality is not measured; `app.py` indexes only the SOU, not the protected memo.
- An earlier run marked `-dirty` was discarded before commit (never in git).

### Repo-wide
- Golden sets of 04, 05, 07, 08 and 09 were converted on 2026-12-16 from flat `key_facts`
  lists to groups. The conversion was mechanical and strict: each old string is its own
  required group; no synonyms were added. Review the groups (add synonyms from the question
  and source, never from model answers) before any of these evals starts scoring key facts;
  none does today, and no saved results changed. `tests/test_golden_key_facts.py` guards the
  format for every golden set except project 10.
- Project 10's golden set still uses flat lists (project on hold; `key_facts_ok` will raise).
- Projects 02–09 are marked `needs review` in `ROADMAP.md`.
- The project 01 golden set and project 06 reference labels still await independent review.
