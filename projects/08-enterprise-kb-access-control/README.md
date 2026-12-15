# 08 · Enterprise KB with Access Control

An enterprise knowledge base where every document has group-based permissions.
The prototype applies group-based filtering after retrieval, not inside the
search. It has no saved evaluation establishing leak prevention.

## The problem

In a typical RAG system, documents are retrieved first and permission checks
happen afterward (or not at all). This can lead to leaks: a user without access
to a document can still get its content via summaries or citations. Project 08
explores group-based filtering, but the current implementation retrieves
results before filtering them. This does not meet the intended security design.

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
        Q[Fråga] --> S[Sök och filtrera efter hämtning]
        S --> I
    end
    subgraph Answering
        S --> R[Bara tillåtna dokument returneras]
        R --> L[LLM-svar med citat från tillåtna dokument]
    end
```

- **Documents are tagged with allowed groups** at indexing time.
- **Filtering happens after retrieval** by parsing groups from source metadata.
  Unauthorized chunks are retrieved internally before the filter is applied.
- **Leak prevention is not established:** no evaluation is saved, and filtering
  at retrieval time remains to be implemented and tested.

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

1. Flytta behörighetsfiltret till sökningen och testa att otillåtna chunkar inte hämtas.
2. Utöka kunskapsbasen med flera dokument och olika behörighetsgrupper.
3. Lägg till fler användarroller och mer komplexa behörighetsregler.
4. Testa med mer komplexa läck-scenarier (t.ex. dokument som refererar till
   andra dokument).
5. Lägg till granskning av LLM-svar för att upptäcka indirekta läckor via
   sammanfattningar.
