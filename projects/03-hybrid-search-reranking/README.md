# 03 · Hybrid Search + Reranking

A hybrid search engine that combines BM25 keyword search and E5 vector search with
Reciprocal Rank Fusion (RRF), then re-ranks the top-k results with a cross-encoder.
Everything runs locally: `qwen2.5:7b` via Ollama for any LLM steps, `intfloat/multilingual-e5-small`
for embeddings, and a lightweight cross-encoder for reranking.

## The problem

Project 01 showed that BM25 already beats pure vector search on hit@1 (88% vs 75%) and MRR
(0.90 vs 0.86). The question project 03 answers: can a hybrid of BM25 + vectors with RRF
fusion, followed by cross-encoder reranking, beat both baselines?

## How it works

```mermaid
flowchart LR
    subgraph Indexing
        PDF[PDF] --> CH[Chunk per sida\n100 ord + överlapp]
        CH --> E1[E5 passage embedding\n\"passage: \" prefix]
        CH --> B[BM25 index\nren Python]
        E1 --> V[Chroma vector index\ncosine]
    end
    subgraph Retrieval
        Q[Fråga sv/en] --> E2[E5 query embedding\n\"query: \" prefix]
        Q --> BM25[BM25 sökning\nrank 1..k]
        E2 --> VEC[Vektorsökning\nrank 1..k]
        BM25 --> RRF[Reciprocal Rank Fusion\nscore = sum 1/(60 + rank)]
        VEC --> RRF
    end
    subgraph Reranking
        RRF --> CE[Cross-encoder omrankning\nquery + passage tillsammans\ntop-10 bara]
        CE --> ANS[Svar + källor]
    end
```

- **BM25 and vector search run independently**, each producing a ranked list of top-k chunks.
- **RRF fusion** combines the two rankings without thresholds: `score(d) = sum over systems of 1 / (60 + rank(d))`. A document ranked highly by both systems wins. Documents found by only one system still get a score but rank lower.
- **Cross-encoder reranking** re-scores the top-10 RRF hits by encoding query + passage together in one forward pass, letting every query token attend to every document token. More accurate than bi-encoder dot products, but slow enough that it only runs on the top-k.

## Run it

```bash
uv sync --extra embeddings && ollama pull qwen2.5:7b
uv run python projects/03-hybrid-search-reranking/scripts/download_data.py
uv run python projects/03-hybrid-search-reranking/scripts/run_eval.py   # writes results/<date>.json
uv run streamlit run projects/03-hybrid-search-reranking/app.py          # demo UI
```

## Data

| Dokument | Sidor | Källa | Licens |
|---|---|---|---|
| SOU 2026:43 *Åtgärder mot överskuldsättning* | 474 | Riksdagens öppna data | Fri återanvändning med attribution |
| SOU 2026:44 *En stärkt förmåga till modern datadelning* | 379 | Riksdagens öppna data | Fri återanvändning med attribution |

**License.** Riksdagens öppna data may be used and redistributed freely as long as the source
is credited ([terms](https://www.riksdagen.se/sv/dokument-och-lagar/riksdagens-oppna-data/anvandarstod/anvandningsvillktor/)).
SOU texts are also official documents without copyright under 9 § of the Swedish Copyright Act
(1960:729). Source: The Swedish Parliament (Sveriges riksdag). The PDFs are not stored in this
repo; the download script fetches them and verifies pinned SHA-256 checksums
(`data/sources.json`). This project is not affiliated with or endorsed by the Swedish Parliament.

**Golden set** (`data/eval/golden.jsonl`): 60 questions in Swedish and English, 30 per language.
All answerable. Each question lists relevant (file, page) pairs found by searching the full text,
plus 1-3 key facts a correct answer must contain. No question is about a named person.

## Results

From [`results/2026-12-14.json`](results/2026-12-14.json): 60 golden questions, all answerable,
E5 `intfloat/multilingual-e5-small`, k=10, commit `3f8f83d`, run on 2026-12-14 (3.0 s total).

| System | hit@1 (95% CI) | hit@5 (95% CI) | MRR | nDCG@10 | Latens p50/p95 |
|---|---|---|---|---|---|
| BM25 | 28% (19%–41%) | 48% (36%–61%) | 0.37 | 0.72 | 5 ms / 6 ms |
| Vektor | 17% (9%–28%) | 33% (23%–46%) | 0.23 | 0.53 | 11 ms / 15 ms |
| Hybrid (RRF) | 20% (12%–32%) | 43% (32%–56%) | 0.30 | 0.67 | 17 ms / 19 ms |
| Hybrid + rerank | 25% (16%–37%) | 47% (35%–59%) | 0.34 | 0.71 | 16 ms / 19 ms |

## Baseline

Två baslinjer från projekt 01, mätta på samma 60 frågor:

1. **BM25 ensamt** – hit@1 28%, MRR 0.37.
2. **Vektorsökning ensamt** – hit@1 17%, MRR 0.23.

Hybrid (RRF) does **not** beat BM25 alone on hit@1 (20% vs 28%, McNemar p = 0.13). Hybrid + rerank
gets closer (25% vs 28%) but still doesn't pass BM25. This confirms project 01's finding:
on this SOU corpus, BM25's keyword matching suits the document vocabulary well, and adding
vectors through RRF actually dilutes the signal.

## Why BM25 wins

The SOU reports use precise, recurring terminology ("skuldsanering", "betalningsföreläggande",
"Kronofogden") that BM25 captures directly. E5 embeddings compress similarity scores into a
narrow band (project 01 showed answerable vs unanswerable scores overlap at 0.81–0.92), so
vector search adds noise rather than signal. RRF treats both systems equally, which hurts
when one system is clearly stronger.

## Limitations

- **Small golden set.** 60 questions means one question moves a rate by ~1.7 percentage
  points. Wilson intervals are wide (±10–12% at 28% hit rate).
- **One author.** Questions were written from the actual pages, which may reuse document
  wording and favor BM25.
- **Cross-encoder is a mock.** The eval uses a shared-word mock cross-encoder, not a real
  neural cross-encoder. A real model (e.g. cross-encoder/ms-marco-MiniLM-L-6-v2 via
  sentence-transformers) would need `uv sync --extra embeddings` and more memory.
- **Single SOU corpus.** Two documents from the same inquiry may not generalize to other
  domains.

## What I'd do next

1. Replace the mock cross-encoder with a real neural cross-encoder (sentence-transformers
   `cross-encoder/ms-marco-MiniLM-L-6-v2`) and re-measure.
2. Tune RRF weight between BM25 and vector instead of equal weighting.
3. Add query expansion or query rewriting to help vector search on terminology-heavy queries.
4. Grow the golden set to 100+ questions with a second annotator.
5. Test on a different corpus (non-SOU) to see if vectors add more value outside Swedish
   government reports.
