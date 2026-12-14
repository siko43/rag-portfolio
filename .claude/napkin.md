# Napkin Runbook

## Curation Rules
- Re-prioritize on every read.
- Keep recurring, high-value notes only.
- Max 10 items per category.
- Each item includes date + "Do instead".

## Execution & Validation (Highest Priority)
1. **[2026-12-14] Measure claims from saved evaluations only**
   Do instead: save each run under `results/` and cite its actual fields in README and INTERVIEW.
2. **[2026-12-14] Preserve validation and errors**
   Do instead: run tests and CI checks; never suppress errors or overwrite prior result files.

## Shell & Command Reliability
1. **[2026-12-14] Preserve Swedish characters in files**
   Do instead: use UTF-8-safe editing tools, never PowerShell `Set-Content`.
2. **[2026-12-14] Configure local Ollama deliberately**
   Do instead: set `OLLAMA_NUM_CTX=8192` and `OLLAMA_THINK=false` for evaluations.

## Project Conventions
1. **[2026-12-14] Reuse shared RAG infrastructure**
   Do instead: route all LLM calls through `core/llm.py`, use `multilingual-e5-small` with `query:` and `passage:` prefixes, and keep core installable through hatchling.
2. **[2026-12-14] Reuse project 01's BM25 + Hit from `doc_qa.bm25`**
   Do instead: add `projects/01-document-qa` to `sys.path` in scripts that import `doc_qa`.
3. **[2026-12-14] Follow project delivery rules**
   Do instead: write and obtain approval for each project's `PLAN.md` before code, then include bilingual eval data, saved eval command, tests, README, and INTERVIEW.
4. **[2026-12-14] Guardrails before LLM, not after**
   Do instead: redact PII and detect injection before any LLM call; mask every personnummer candidate even if Luhn fails.
5. **[2026-12-14] Protect sensitive data**
   Do instead: keep `.env` ignored, use only synthetic personal data, and do not commit secrets, phone numbers, or real personal data.

## User Directives
1. **[2026-12-14] Ask when requirements are ambiguous**
   Do instead: stop for a short clarification rather than make an assumption.
2. **[2026-12-14] Control external or destructive actions**
   Do instead: ask before pushing, paid installs, or deleting outside the repository; make small English commits only.
