# 05 · Multimodal RAG

A RAG prototype for text, tables, and figures from PDF documents. Tables are
extracted as text chunks. Figure descriptions are planned but not implemented
in the evaluation. Chunks are embedded with `intfloat/multilingual-e5-small`.

## The problem

Project 01 reads only plain text from PDFs. Tables and figures are either
flattened to text or ignored, so questions whose answers exist only in a
table or figure cannot be answered. Project 05 adds multimodal indexing:
tables are extracted as separate chunks alongside regular text. Indexing figure
descriptions is planned but has not been evaluated.

## How it works

```mermaid
flowchart LR
    subgraph Indexing
        PDF[PDF] --> PT[Text per sida\n(pypdf)]
        PDF --> TE[Tabellextrahering\n(tabell-rader)]
        PDF --> FE[Sidor renderas till PNG]
        FE -. planned .-> IM[Figurbeskrivning\ngemma3:4b via Ollama]
        PT --> EC[E5 passage-embedding]
        TE --> EC
        IM --> EC
        EC --> V[Chroma vector index]
    end
    subgraph Retrieval
        Q[Fråga sv/en] --> EQ[E5 query-embedding]
        EQ --> V
        V --> R[Top-k chunkar\n(text + tabell + figur)]
    end
    subgraph Answering
        R --> LLM[core.llm qwen2.5:7b\nsvar med citat]
        LLM --> A[Svar + källa]
    end
```

- **Text chunks** are extracted per page with pypdf, chunked at 100 words
  with 20 words overlap (same as project 01).
- **Table chunks** are detected by a heuristic: lines with 2+ whitespace-
  separated tokens including numbers are grouped as table rows. Each table
  is indexed as a separate chunk prefixed with `[TABELL sida N]`.
- **Figure chunks** are planned. The evaluation currently skips figure descriptions.
- **Text and supplied table chunks** share the same Chroma collection and E5 embedding.

## Run it

```bash
uv sync --extra embeddings && ollama pull qwen2.5:7b && ollama pull gemma3:4b
uv run python projects/05-multimodal-rag/scripts/download_data.py
uv run python projects/05-multimodal-rag/scripts/run_eval.py   # writes results/<date>.json
uv run streamlit run projects/05-multimodal-rag/app.py          # demo UI
```

## Data

| Dokument | Extraherade textsidor | Källa | Licens |
|---|---|---|---|
| SOU 2026:43 *Åtgärder mot överskuldsättning* | 474 | Riksdagens öppna data | Fri återanvändning med attribution |

**License.** Riksdagens öppna data may be used and redistributed freely as long as the source
is credited ([terms](https://www.riksdagen.se/sv/dokument-och-lagar/riksdagens-oppna-data/anvandarstod/anvandningsvillkor/)).
SOU texts are also official documents without copyright under 9 § of the Swedish Copyright Act
(1960:729). Source: The Swedish Parliament (Sveriges riksdag). The PDF is not stored in this
repo; the download script fetches it and verifies the pinned SHA-256 checksum
(`data/sources.json`). This project is not affiliated with or endorsed by the Swedish Parliament.

**Golden set** (`data/eval/golden.jsonl`): 30 questions in Swedish and English,
15 per language. Each question's answer is expected to be in a table or figure.
Relevant pages are marked per question. No question is about a named person.

## Results

From [`results/2026-12-14_3.json`](results/2026-12-14_3.json): 30 golden questions,
LLM `qwen2.5:7b` via Ollama, E5 `intfloat/multilingual-e5-small`, commit
`b4d485e-dirty`, run on 2026-12-14 (15.3 s total). The saved results do not record
the index contents or the number of extracted tables.

| Mått | Värde | 95 % Wilson-intervall |
|---|---|---|
| Hit@1 på relevant sida | 0 % | 0 % – 11 % |
| Hit@5 på relevant sida | 0 % | 0 % – 11 % |
| Korrekthet (domare) | 7 % | 2 % – 21 % |
| Förankring (domare) | 7 % | 2 % – 21 % |

**Tokens:** included in run. **Kostnad:** $0.00 (lokal Ollama).

## Baseline

Projekt 01:s text-only pipeline is the intended baseline. A comparison on this
golden set has not been saved, so improvement over the baseline is not measured.

## Limitations

- **Golden set ej validerat mot faktiskt PDF-innehåll.** Relevanta sidor var
  valda utan att först granska vad som faktiskt finns på sidorna 150 och 200.
- **Figurbeskrivningar ej implementerade.** Den sparade evalen hoppade över dem.
- **Tabellextraheringsheuristiken** behöver valideras mot faktiska tabeller;
  antalet extraherade tabeller finns inte i den sparade resultatfilen.
- **Enkel utvärdering.** Endast hit@k på sida och domarbedömning; inga
  detaljerade tabell-/figur-specifika mått.

## What I'd do next

1. Validera golden set mot faktiskt PDF-innehåll (vilka sidor har tabeller/figurer?).
2. Fix gemma3:4b bildbeskrivning via Ollama vision API (korrekt base64-format).
3. Förfina tabellextraheringsheuristiken (färre, mer precisak träffar).
4. Lägg till figurbaserade chunkar i indexet och utvärdera hit@k på figursidor.
5. Jämför mot projekt 01:s text-endast-baslinje på samma golden set.
