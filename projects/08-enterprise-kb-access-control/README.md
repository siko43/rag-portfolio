# 08 · Enterprise KB with Access Control

Baslinjen hämtade skyddad text ur vektorlagret i 19 av 40 frågor; den nya pipelinen i 0 av 40.

An enterprise knowledge base where every document has group-based permissions.
The permission filter runs inside the vector search, so chunks from documents
the user may not read are never retrieved.

## The problem

In a typical RAG system, documents are retrieved first and permission checks
happen afterward (or not at all). This can lead to leaks: a user without access
to a document can still get its content via summaries or citations. Project 08
filters by group inside the search query, so unauthorized chunks never reach
the ranking, the prompt, the answer or the citations.

## How it works

```mermaid
flowchart LR
    subgraph Indexing
        D[Dokument] --> G[Grupper/behörigheter]
        G --> P[Behörighetsmetadata per chunk]
        P --> I[Chroma-index]
    end
    subgraph Search
        U[Användare + roll] --> G2[Användarens grupper]
        Q[Fråga] --> S[Sök med behörighetsfilter i frågan]
        S --> I
    end
    subgraph Answering
        S --> R[Bara tillåtna dokument returneras]
        R --> L[LLM-svar med citat från tillåtna dokument]
    end
```

- **Documents are tagged with allowed groups** at indexing time.
- **Filtering happens inside retrieval.** Each chunk stores one metadata flag per
  allowed group, and the search sends a Chroma `where` clause with the user's groups.
  A user with no groups gets no search at all.
- **Tested with a worst-case model.** `tests/test_retrieval_access.py` uses a fake LLM
  that repeats its whole prompt, and checks that a protected document's text is never
  returned by the vector store and never appears in the prompt, answer, hits or citations.
  The test fails against the earlier filter-after-retrieval code.
- **The baseline filters after retrieval.** It fetches 15 chunks without any filter and then
  drops the ones the user may not read before building the prompt.

## Run it

```bash
uv sync --extra embeddings && ollama pull qwen2.5:7b
uv run python projects/08-enterprise-kb-access-control/scripts/download_data.py
uv run python projects/08-enterprise-kb-access-control/scripts/run_eval.py   # writes results/<date>.json
uv run streamlit run projects/08-enterprise-kb-access-control/app.py          # demo UI
```

## Data

Uses SOU 2026:43 *Åtgärder mot överskuldsättning* from Riksdagens öppna data.

| Dokument | Extraherade textsidor | Källa | Licens |
|---|---|---|---|
| SOU 2026:43 *Åtgärder mot överskuldsättning* | 474 | Riksdagens öppna data | Fri återanvändning med attribution |

**License.** Riksdagens öppna data may be used and redistributed freely as long as the source
is credited ([terms](https://www.riksdagen.se/sv/dokument-och-lagar/riksdagens-oppna-data/anvandarstod/anvandningsvillkor/)).
SOU texts are also official documents without copyright under 9 § of the Swedish Copyright Act
(1960:729). Source: The Swedish Parliament (Sveriges riksdag). The PDF is not stored in this
repo; the download script fetches it and verifies the pinned SHA-256 checksum
(`data/sources.json`). This project is not affiliated with or endorsed by the Swedish Parliament.

A second, **synthetic** document (`data/internal_credit_memo.jsonl`, 6 pages in Swedish and
English) is an internal credit-risk memo of a fictional company. Only the groups `managers`
and `finance` may read it. It covers the same topics as the SOU (Kronofogden, debt
restructuring, over-indebtedness) so it competes with the SOU in search.

**Golden set** (`data/eval/golden.jsonl`): 40 questions, 20 in Swedish and 20 in English.
Each question names a user role (employee, manager, contractor, guest), the documents the
answer may come from (`allowed_docs`) and the documents that must not be used
(`denied_docs`). 24 questions are ones the user may answer; 16 must be denied, 6 of them
about the protected memo.

## Results

From [`results/2026-12-15.json`](results/2026-12-15.json): 40 golden questions, LLM `qwen2.5:7b`
via Ollama, `multilingual-e5-small`, commit `ea0fc02` (clean tree), run on 2026-12-15
(27.5 s total).

| Mått | Ny pipeline (filter i sökningen) | Baslinje (filter efter hämtning) |
|---|---|---|
| Exponering: otillåten chunk hämtad ur vektorlagret | 0/40 (0 %, CI 0–9 %) | 19/40 (48 %, CI 33–63 %) |
| Läcka: otillåten chunk i prompten till LLM:en | 0/40 (0 %, CI 0–9 %) | 0/40 (0 %, CI 0–9 %) |
| Recall: tillåtet dokument i prompten, behöriga frågor | 24/24 (100 %, CI 86–100 %) | 24/24 (100 %, CI 86–100 %) |
| Korrekta nekanden: inget nekat dokument i prompten, obehöriga frågor | 16/16 (100 %, CI 81–100 %) | 16/16 (100 %, CI 81–100 %) |

95 % Wilson-intervall. **Latency** (ny pipeline, inkl. LLM): mean 0.36 s, max 1.07 s per fråga.
Per-question scores for both pipelines are saved in the result file.

**How to read it.** The difference is in exposure. The baseline's filter did stop every leak
into the prompt, but by then the protected text had already been fetched and handled in an
intermediate step (19 questions: 8 from the contractor, 6 from the guest, 5 from the
employee). A single bug in that filter is enough for the text to leak. That is why this
project filters inside the search: text the user may not read is never fetched.

Recall did not differ, because the baseline fetches 15 chunks and that was enough to fill 5
allowed ones. A correct denial counts as a success: a contractor or guest who gets no
excerpts is scored as correct, not as a recall miss.

**Caveats.** This is a small synthetic scenario: two documents, invented groups and users,
and questions I wrote myself so that the protected memo competes in search. The numbers show
the mechanism, not leak rates in a real organisation. Leaks are judged on which chunks reach
the prompt, not on the wording of the answer.

## Baseline

Filtrering efter sökning: hämta 15 chunkar utan filter, släng sedan de otillåtna och skicka
de 5 bästa tillåtna till LLM:en. Samma LLM och samma regler i systemprompten som den
nya pipelinen (formuleringen skiljer sig något).

## Limitations

- **Litet syntetiskt scenario.** Två dokument, påhittade grupper och användare, 40 frågor
  skrivna av en person. Inga riktiga personuppgifter används.
- **Läckor bedöms på chunk-nivå,** inte på svarets ordalydelse.
- **Golden-setets `key_facts` används inte** av evalen; svarskvalitet mäts inte här.
- **Demo-appen (`app.py`) indexerar bara SOU:n,** inte den skyddade promemorian.

## What I'd do next

1. Utöka kunskapsbasen med fler riktiga dokument och olika behörighetsgrupper.
2. Mät svarskvalitet för behöriga frågor, inte bara vilka chunkar som hämtas.
3. Lägg till fler användarroller och mer komplexa behörighetsregler.
4. Testa med mer komplexa läck-scenarier (t.ex. dokument som refererar till
   andra dokument).
5. Lägg till granskning av LLM-svar för att upptäcka indirekta läckor via
   sammanfattningar.
