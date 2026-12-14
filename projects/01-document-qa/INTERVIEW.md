# Interview notes – 01 Document Q&A with Citations

All numbers are from [`results/2026-12-14.json`](results/2026-12-14.json): 20 golden questions,
16 answerable, `qwen2.5:7b` via Ollama, `multilingual-e5-small`.

## Five likely questions

**1. How do you guarantee that every answer cites a real source?**
The model never produces file names or page numbers. It sees numbered excerpts `[1]..[5]` and
may only write `[n]`. Code then checks every `[n]` against the excerpts that were actually sent,
drops invalid ones, and turns an answer with no valid citation left into "Jag vet inte". File
and page come from the chunk metadata. Because chunks never cross a page boundary, a chunk maps
to exactly one page. In the run, the citation check turned one uncited 250-word answer into a
refusal instead of showing it.

**2. Which chunk size did you choose, and why?**
100 words with 20 words of overlap. End-to-end it had the best results: 88 % correct citations
and 88 % key facts, against 56 %/50 % at 250 words and 81 %/81 % at 500 words. It also sends
the fewest tokens: 16,728 input tokens for the run, against 54,338 at 500 words. Larger chunks
dilute the embedding: at 500 words the vector index put the right page first in only 56 % of
questions. Caveat: with 16 answerable questions, one question is 6 percentage points.

**3. Did embeddings beat keyword search?**
No, not on this set. At 100 words both reach 100 % hit@5. BM25 ranks better: hit@1 88 % vs 75 %,
MRR 0.90 vs 0.86. My questions reuse the reports' own terms, which favours BM25. I first read the
English results as cross-lingual retrieval (100 % hit@1). When I checked the top hits, all
eight came from the reports' English summaries, so it was English matching English. The honest
next step is hybrid search (project 03) and a test set without English summaries.

**4. How does the system decide to say "I don't know", and does it work?**
There are three gates: a cosine-score threshold before the LLM, a prompt rule, and the citation
check. All 4 unanswerable questions were refused at every chunk size. But the score gate is also
the main source of errors. At 100 words it wrongly blocked 2 of 16 answerable questions (scores
0.863 and 0.864 against a threshold of 0.867). At 250 words it blocked 44 %. E5 scores sit in a
narrow band, and on the dev set the two classes overlapped (answerable 0.849–0.922, unanswerable
0.810–0.854). When questions did reach the LLM (500 words), it refused 3 of 4 unanswerable
questions by itself. So I would replace the raw threshold with a reranker score.

**5. How do you know your numbers aren't tuned to the test set?**
The threshold is chosen on a separate 8-question dev set and never on the golden set. Once I saw
the golden results I did not lower it, even though that would have improved them. The eval
records the git commit, model and settings in every results file. The README tables are
generated from that file by a script, so no number is typed by hand. What I can't claim: the
set is small, one person wrote it, and I ran it once at temperature 0, so there is no variance
estimate.

## Three most important design decisions

1. **Citations are resolved in code, not by the model.** Even a small local model can't invent
   a page number, because it never writes one. It is the cheapest reliable guard against made-up
   sources.
2. **Separate dev set for the threshold.** The threshold is a learned parameter, so it can't be
   fitted on the data it is scored on. The cost is visible: on 8 questions the threshold is
   fragile, and I report that instead of hiding it.
3. **Plain-Python core plus a swappable LLM client.** Chunking, BM25, metrics and the citation
   check are each a few dozen lines with unit tests. All LLM calls go through one client that
   logs tokens, latency and cost per call (only metadata, never prompts). Moving from Ollama to
   Anthropic means changing `LLM_PROVIDER`. A paid API with no configured price logs cost as
   unknown, not as 0.

## What went wrong and how it was solved

- **Green tests, broken app.** All unit tests passed, but the README's `uvicorn` command crashed
  with `No module named 'core'`: pytest added the repo root to the path, and nothing else did.
  A manual smoke test caught it. Fix: install `core` as a package in the environment (hatchling)
  instead of adding paths by hand. Lesson: run the exact README commands, not just the tests.
- **Silent prompt truncation (caught before it happened).** Five 500-word excerpts are roughly
  4,000 tokens. That is close to or above Ollama's default context window, and Ollama truncates
  without an error. I set `num_ctx=8192` explicitly in the client and added a test, before the
  first eval run.
- **My own reading of the results was wrong.** "English hit@1 = 100 %" looked like
  proof of cross-lingual retrieval. Checking the top hits per question showed they were all
  English summary pages. I rewrote the README conclusion.
- **Wrong commit in results metadata.** The eval script read the git commit at the *end* of
  the run, so commits made while it ran were recorded. It now reads it at the start. The saved
  run lists `a186bcc`, while the scoring code that ran was unchanged since `784d45e`.
- **Smaller fixes.** Windows PowerShell 5.1 rewrote a test file in the wrong encoding and broke
  å/ä/ö. It was caught in the diff, and files are now edited only with UTF-8-safe tools. Chroma
  rejects collection names shorter than 3 characters, which a test caught.
