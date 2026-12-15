# 01 · Document Q&A with Citations

Ask questions in Swedish or English about PDF documents. Every answer is built only from the
documents, cites file and page for each claim, and says **"Jag vet inte" / "I don't know"**
when the evidence is too weak.

Runs fully locally: `qwen2.5:7b` through Ollama, `intfloat/multilingual-e5-small` embeddings,
Chroma as the vector store. Switch to a hosted LLM by changing `LLM_PROVIDER` in `.env`.

## The problem

Long public reports (Swedish government inquiries, SOU, are often 400+ pages) are hard to
search, and a plain LLM answers confidently from memory. For this kind of material an answer
without a source is worthless. The system has to show exactly where each answer comes from,
and it has to refuse rather than guess.

## How it works

```mermaid
flowchart LR
    subgraph Indexing
        PDF[PDF upload] --> P[pypdf: text per page<br/>clean hyphenation]
        P --> C[chunk per page<br/>word windows + overlap]
        C --> E1[E5 'passage:' embedding]
        E1 --> DB[(Chroma<br/>cosine)]
    end
    subgraph Answering
        Q[Question sv/en] --> E2[E5 'query:' embedding]
        E2 --> DB
        DB --> K[top-5 chunks + score]
        K --> G1{Gate 1<br/>top score ≥ threshold?}
        G1 -- no --> R[Jag vet inte / I don't know]
        G1 -- yes --> L[LLM with numbered excerpts<br/>Gate 2: cite or refuse]
        L --> G3{Gate 3<br/>valid citations?}
        G3 -- none --> R
        G3 -- yes --> A[Answer + file, page<br/>from chunk metadata]
    end
```

- **Chunks never cross a page boundary**, so every chunk maps to exactly one page.
- **File and page come from chunk metadata**, never from the model's text. The model only
  writes `[n]`. Code checks that `n` was actually sent and drops invalid citations. An
  answer with no valid citation left is turned into a refusal.
- **The refusal threshold is chosen on a separate dev set** (8 questions) and never on the
  golden set the results are reported on.

## Run it

```bash
uv sync --extra embeddings && ollama pull qwen2.5:7b
uv run python projects/01-document-qa/scripts/download_data.py   # 3 SOU PDFs, checksum-verified
uv run python projects/01-document-qa/scripts/run_eval.py        # writes results/<date>.json
uv run streamlit run projects/01-document-qa/app.py               # UI: upload PDFs, ask
uv run uvicorn doc_qa.api:app --app-dir projects/01-document-qa  # API: POST /documents, POST /ask
```

## Data

| Document | Pages | Source | License |
|---|---|---|---|
| SOU 2026:43 *Åtgärder mot överskuldsättning* | 484 | [Riksdagens öppna data](https://data.riksdagen.se/fil/C0A01395-939E-4F11-8133-86596805C855) | see below |
| SOU 2026:44 *En stärkt förmåga till modern datadelning* | 384 | [Riksdagens öppna data](https://data.riksdagen.se/fil/15501836-20D7-41CF-9F9A-7F0522649841) | see below |
| SOU 2026:57 *Akademisk frihet* | 430 | [Riksdagens öppna data](https://data.riksdagen.se/fil/54E253CD-2842-473A-91AA-C32B065149B9) | see below |

**License.** Riksdagens öppna data may be used and redistributed freely as long as the source
is credited ([terms](https://www.riksdagen.se/sv/dokument-och-lagar/riksdagens-oppna-data/anvandarstod/anvandningsvillkor/)).
Source: The Swedish Parliament (Sveriges riksdag). SOU reports are also official documents
without copyright under 9 § of the Swedish Copyright Act (1960:729). The PDFs are not stored
in this repo. The download script fetches them and verifies pinned SHA-256 checksums
(`data/sources.json`). This project is not affiliated with or endorsed by the Swedish Parliament.

**Golden set** (`data/eval/golden.jsonl`): 20 questions, 10 Swedish and 10 English.
- 16 can be answered from the documents. Each one lists *every* page that states the answer,
  found by searching the full text (Swedish body, English summary, statute text), plus the key
  facts a correct answer must contain.
- 4 cannot be answered from the documents. They are on plausible, neighbouring topics.
- No question is about a named person.

The documents are Swedish but each includes an English summary. Those pages count as relevant
too, and they turned out to decide the English results (see below).

## Results

<!-- results:start -->
From [`results/2026-12-14.json`](results/2026-12-14.json): 20 golden questions (16 answerable), LLM `qwen2.5:7b` via ollama, embeddings `intfloat/multilingual-e5-small`, k = 5 excerpts per answer, commit `a186bcc`, run on 2026-12-14.

**Retrieval** (page-level: a hit means a retrieved chunk is on a page marked as containing the answer; answerable questions only)

| Chunk size (words) | Chunks | Vector hit@1 | hit@3 | hit@5 | MRR | BM25 hit@1 | hit@3 | hit@5 | MRR |
|---|---|---|---|---|---|---|---|---|---|
| 100 | 4950 | 75% | 94% | 100% | 0.86 | 88% | 88% | 100% | 0.90 |
| 250 | 2251 | 81% | 94% | 94% | 0.86 | 75% | 81% | 94% | 0.81 |
| 500 | 1272 | 56% | 81% | 94% | 0.72 | 69% | 81% | 94% | 0.78 |

**Vector retrieval by question language** (documents are Swedish, each with an English summary)

| Chunk size | Swedish hit@1 | Swedish hit@5 | English hit@1 | English hit@5 |
|---|---|---|---|---|
| 100 | 50% | 100% | 100% | 100% |
| 250 | 62% | 88% | 100% | 100% |
| 500 | 25% | 88% | 88% | 100% |

**Answers** (end-to-end; refusal threshold picked on the separate dev set)

| Chunk size | Threshold | Correct citation | Key facts in answer | Refused unanswerable | Refused answerable |
|---|---|---|---|---|---|
| 100 | 0.867 | 88% | 88% | 100% | 12% |
| 250 | 0.876 | 56% | 50% | 100% | 44% |
| 500 | 0.830 | 81% | 81% | 100% | 19% |

**Latency per question** (seconds)

| Chunk size | Vector search p50 | p95 | BM25 p50 | p95 | End-to-end p50 | p95 | max | Tokens in / out |
|---|---|---|---|---|---|---|---|---|
| 100 | 0.01 | 0.43 | 0.01 | 0.01 | 0.41 | 1.11 | 5.81 | 16,728 / 515 |
| 250 | 0.01 | 0.01 | 0.01 | 0.01 | 0.26 | 0.84 | 1.05 | 18,413 / 410 |
| 500 | 0.01 | 0.02 | 0.00 | 0.00 | 0.84 | 1.54 | 1.59 | 54,338 / 574 |

LLM cost for the whole run: $0.00 (ollama).
<!-- results:end -->

Measured on an AMD Ryzen 5 9600X with an NVIDIA RTX 5070 (Ollama on GPU). The 5.81 s max at
100 words is the first question of the run (`g01`). It most likely includes loading the model
into GPU memory, since no other question took more than 0.87 s.

### What the numbers say

**Chunk size.** 100-word chunks win end-to-end: 88 % of answerable questions get a correct
citation and the key facts. That is also the default in the app. 500-word chunks cost about
3× the input tokens (54,338 vs 16,728) and still score lower: in this run the 500-word index
ranked the right page first in only 56 % of questions (hit@1).

**Baseline: BM25 vs vectors.** The plain-Python BM25 baseline is *not* beaten here. At 100 words
both reach 100 % hit@5, and BM25 ranks better (hit@1 88 % vs 75 %, MRR 0.90 vs 0.86). The golden
questions reuse the documents' own terms ("skuldsanering", "differentiell integritet"), which
suits keyword search. Combining the two (hybrid search + reranking) is project 03.

**English questions are not a cross-lingual test.** English questions reach 100 % hit@1 at 100
words, but for every one of them the top hit is a page of the inquiry's *English summary*. The
run shows English-to-English matching, not retrieval across languages. The Swedish questions,
which must find the right page among many similar Swedish passages, reach only 50 % hit@1.
A real cross-lingual test needs documents without an English summary.

**Where it fails.** At 100 words, every failure comes from gate 1, the score threshold.
- It blocks two answerable English questions (top scores 0.864 and 0.863, threshold 0.867).
- It also stops all four unanswerable questions before the LLM sees them.

E5 cosine scores are compressed into a narrow band. On the dev set the answerable questions
scored 0.849–0.922 and the unanswerable ones 0.810–0.854, so the two classes overlap. A
threshold picked on 8 dev questions is therefore fragile: the 250-word threshold (0.876) blocks
44 % of answerable questions. Where questions do pass the gate (500 words), the LLM refused 3 of
4 unanswerable questions by itself. The prompt + citation gates do their job. The score gate is
the weak link.

**Citation ≠ correct.** At 250 words one answer cited the right page but stated the wrong date
(2031 instead of 2028, both dates appear on that page). The key-facts check caught it. The citation
metric alone would not have.

## Limitations

- **Small evaluation.** 16 answerable + 4 unanswerable questions. One question moves a rate by
  6–25 percentage points, so differences of one or two questions are noise.
- **Unreviewed golden set.** The questions and page labels were generated by AI and have not
  been independently reviewed. Questions also reuse document wording, which favours BM25.
- **The threshold is tuned on 8 dev questions** and does not transfer between chunk sizes.
- **Key facts are matched as substrings.** `"10"` counts as a match in any answer that contains
  10. It is coarse but reproducible. An LLM-as-judge is planned for project 06.
- **Text PDFs only.** Scanned PDFs are rejected with an error (no OCR). Tables and figures are
  read as flat text.
- **Word-based chunking** is an approximation of model tokens.
- **Single run, temperature 0.** No variance across repeated runs is measured. Index build time
  is not measured yet: the saved run reused indexes built in an earlier, unsaved run.

## What I'd do next

1. **Replace the raw score gate.** Use a cross-encoder reranker score, or let only the LLM gate
   decide and measure its false-answer rate on a larger unanswerable set.
2. **Hybrid retrieval** (BM25 + vectors, reciprocal rank fusion), since BM25 wins hit@1 here.
3. **Grow the golden set to 100+ questions** with paraphrased wording and a second annotator,
   and test real cross-lingual retrieval with English questions on Swedish-only documents.
4. **Answer-quality scoring with an LLM judge** and confidence intervals (project 06).
5. **Show the cited page in the UI** (render the PDF page) so a user can verify in one click.
