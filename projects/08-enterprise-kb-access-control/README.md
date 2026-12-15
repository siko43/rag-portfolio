# 08 · Enterprise KB with Access Control

An enterprise knowledge base where every document has group-based permissions.
The permission filter runs inside the vector search, so chunks from documents
the user may not read are never retrieved. Unit tests cover this; there is no
saved evaluation run yet.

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
- **Leak rate on the real data is not measured yet:** no evaluation run is saved.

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

**Golden set** (`data/eval/golden.jsonl`): 30 questions in Swedish and English,
15 per language. Each question specifies a user role (employee, manager,
contractor, guest) and which documents are allowed/denied. Questions test both
authorized access and leak prevention.

## Results

Resultat är **inte verifierade än**: ingen eval-körning finns sparad i `results/`.
Projektets dokumentation anger att ett fungerande Chroma-index behövs för att
dokumentsök ska returnera relevanta resultat.

| Mått | Värde | 95 % Wilson-intervall |
|---|---|---|
| Enterprise läck-rate | inte meningsfull än | – |
| Baseline läck-rate | inte meningsfull än | – |
| Återkallning | inte meningsfull än | – |

## Baseline

Filtrering efter sökning: hämta först, filtrera sedan. Kan läcka via
sammanfattningar eller citat från obehöriga dokument.

## Limitations

- **Index behöver verifieras.** Ingen sparad körning styrker läck-rate eller återkallning.
- **Syntetiska grupper och användare.** Inga riktiga personuppgifter används;
  grupper och användare är påhittade för testning.
- **Ett enda dokument.** Kunskapsbasen innehåller endast SOU 2026:43, vilket
  begränsar testningen av komplexa behörighetsscenarier.

## What I'd do next

1. Kör eval-skriptet och spara resultatet i `results/`.
2. Utöka kunskapsbasen med flera dokument och olika behörighetsgrupper.
3. Lägg till fler användarroller och mer komplexa behörighetsregler.
4. Testa med mer komplexa läck-scenarier (t.ex. dokument som refererar till
   andra dokument).
5. Lägg till granskning av LLM-svar för att upptäcka indirekta läckor via
   sammanfattningar.
