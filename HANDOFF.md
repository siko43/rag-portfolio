# Handoff

Status as of 2026-12-15. Read `ROADMAP.md`, `.claude/napkin.md` and the project's `PLAN.md`
before changing anything.

## Rules from the owner

- One step at a time. After each step: run all tests and gitleaks, commit only when green,
  keep READMEs true, push, check CI.
- Local models only: Ollama `qwen2.5:7b`, `intfloat/multilingual-e5-small`. No paid APIs.
- Numbers in READMEs only from saved runs in `results/`.
- Stop and ask if a test breaks or the work goes beyond the agreed steps.
- Do not start on project 10 until the owner says so.

## Checks

```bash
uv run ruff check . && uv run ruff format --check .
uv run pytest -q                      # 180 passed on 2026-12-15
gitleaks git --redact .               # history
# Files: scan every top-level path except .venv/ and .git/.
# `gitleaks dir .` reports ~129 hits, all inside third-party packages in .venv/.
```

## Done

| Commit  | What |
|---------|------|
| 52d39b9 | Docker: `.env` no longer copied into the build context, `.dockerignore` added |
| 40b4564 | Docs: unverified claims removed from READMEs and ROADMAP |
| 7583c25 | 08: permission filter moved inside retrieval (Chroma `where` on per-group metadata flags). `tests/test_retrieval_access.py` proves a user without access never gets protected text from the vector store, prompt, answer, hits or citations. `VectorIndex.search` (project 01) gained an optional `where`. |
| 5a90658 | 02: current question is redacted before the prompt (it was sent raw). Redaction now also covers +46/0046 and landline phones, personnummer with `+`, names after a cue ("jag heter", "mvh", "my name is" …), and overlapping matches. Tests per PII type plus a pipeline test asserting no PII reaches the LLM prompt. |

CI green on all four pushes.

## Remaining

### Project 10 (on hold until the owner says go)
- `tests/` and `results/` are empty.
- `production_rag_api/cache.py` and `production_rag_api/evaluate.py` are missing but imported by
  `api.py` and `scripts/run_eval.py`; `api.py` builds the pipeline with `llm=None`.
- Dockerfile (`projects/10-production-rag-api/Dockerfile`) does `COPY data/ ./data/`, but there is
  no `data/` at the repository root, so the image cannot build. Not touched. Docker build never
  verified.

### Project 08
- No saved eval run: leak rate and recall on the real SOU data are unmeasured.
- The knowledge base holds one document whose groups cover employee and manager only, so the eval
  cannot show cross-document leaks; more documents with different groups are needed.

### Project 02
- The saved run `results/2026-12-14.json` predates the redaction fix; rerun the eval.
- Names written without a cue are not masked (no NER model).
- The eval's PII metric checks the bot's answer, not the prompt.
- Found, not fixed (pre-existing, outside the agreed steps): `ChatPipeline.ask` appends the same
  `Turn` object twice and then sets its role to `assistant`, so the history sent to the LLM holds
  the answer twice and never the user's earlier questions. Ask the owner before fixing.

### Repo-wide
- Projects 02–09 are marked `needs review` in `ROADMAP.md`.
- The project 01 golden set and project 06 reference labels still await independent review.
