# Interview notes – 03 Hybrid Search + Reranking

All numbers come from [`results/2026-12-14.json`](results/2026-12-14.json): 60 golden questions,
E5 `intfloat/multilingual-e5-small`, BM25 + vector + RRF + mock cross-encoder.

## Five likely questions

**1. Did hybrid search beat BM25 alone?**
No. BM25 hit@1 = 28% (19%–41%), hybrid RRF hit@1 = 20% (12%–32%), McNemar p = 0.13. Hybrid +
rerank got closer at 25% (16%–37%) but still didn't pass BM25. On this corpus, keyword search
is the stronger signal.

**2. Why does BM25 beat vector search here?**
The SOU reports use precise, recurring Swedish terminology ("skuldsanering", "Kronofogden",
"betalningsföreläggande") that BM25 captures exactly. E5 cosine scores are compressed into a
narrow band (project 01 showed overlapping ranges for answerable and unanswerable questions),
so vector search adds noise rather than signal. RRF treats both systems equally, which dilutes
BM25's advantage.

**3. What does Reciprocal Rank Fusion do?**
RRF combines two ranked lists without thresholds: `score(d) = sum over systems of 1 / (60 +
rank(d))`. A document ranked highly by both BM25 and vectors scores highest. Documents found
by only one system still get a score but rank lower. It's deterministic, needs no training,
and avoids the compressed-score problem of raw cosine similarity.

**4. Did the cross-encoder reranker help?**
Hybrid + rerank (25% hit@1) beat hybrid RRF alone (20% hit@1) but not BM25 alone (28%). The
eval uses a shared-word mock cross-encoder, not a real neural model. A real cross-encoder
(encoding query + passage together) might help more, but adds latency (~16 ms p50 vs 5 ms for
BM25 alone).

**5. Is vector search useless?**
Not useless, but not helpful on this corpus. Vector hit@1 = 17% vs BM25 28%. Vectors might
shine on paraphrased queries or cross-lingual retrieval, which this golden set doesn't test
well because the documents include English summaries. Project 01 already showed English
questions match English summary pages, not Swedish text.

## Three most important design decisions

1. **RRF instead of score fusion.** Raw E5 cosine scores and BM25 scores are on different
   scales and can't be meaningfully added. RRF operates on ranks only, which is scale-free
   and deterministic.
2. **Cross-encoder only on top-k.** A cross-encoder is O(n²) in query+passage length, so it
   only runs on the top-10 RRF hits. This keeps latency low (16 ms p95) while still letting
   the reranker reorder the most promising candidates.
3. **Page-level relevance, not chunk-level.** Chunk indices are a running counter across the
   document, so they're not predictable from page numbers. Matching by (source, page) avoids
   this problem and matches how project 01 marks relevance.

## What went wrong and how it was solved

- **Chunk ID matching failed initially.** I tried matching retrieved chunk IDs against golden
  set page numbers, but chunk indices are running counters, not per-page. Fix: match by
  (source, page) tuples instead, same as project 01.
- **All hit rates were 0 on the first run.** Same root cause — the `relevant_ids` helper
  constructed chunk IDs like `file:p{page}:c0`, which don't exist. Fixed by switching to
  page-based matching.
- **Mock cross-encoder instead of real model.** A real cross-encoder via sentence-transformers
  would need `torch` and more memory. The mock (shared-word counting) is deterministic and
  testable but doesn't reflect real reranking quality. This is noted in Limitations.
