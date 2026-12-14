# PLAN – Projekt 03: Hybrid Search + Reranking

Status: **planerad** (2026-12-14). Ingen produktkod eller data har skapats ännu.

## Mål

Bygg en hybrid-sökmotor som kombinerar BM25 (nyckelord) och vektorsökning (E5) med Reciprocal Rank Fusion (RRF), och sedan omrankerar de bästa träffarna med en lokal flerspråkig cross-encoder. Alla komponenter är rena Python-implementationer som kan förklaras steg för steg på en intervju.

## Problem som löser

Projekt 01 visade att BM25 redan slår ren vektorsökning på hit@1 (88 % vs 75 %) och MRR (0.90 vs 0.86). Frågan är varför BM25 vinner och om en hybrid med omrankning kan bli bättre än båda ensamma. Projekt 03 svarar på det genom att:

1. Slå ihop BM25 och vektorsökning med RRF (ingen tröskel, bara rankfusion).
2. Omranka top-k träffarna med en cross-encoder som ser fråga + dokumentpar tillsammans.
3. Mäta om hybrid + reranking slår BM25 ensamt och vektorsökning ensamt.

## Data

Återanvänder SOU 2026:43 från projekt 01 (Riksdagens öppna data, samma licens) plus ytterligare ett offentligt dokument för att göra korpusen större och svårare.

| Dokument | Källa | Licens |
|---|---|---|
| SOU 2026:43 *Åtgärder mot överskuldsättning* | Riksdagens öppna data | Fri återanvändning med attribution, 9 § upphovsrättslagen |
| SOU 2026:44 *En stärkt förmåga till modern datadelning* | Riksdagens öppna data | Fri återanvändning med attribution, 9 § upphovsrättslagen |

Inga PDF-filer committas. Ett skript laddar ner dem med kontrollerade SHA-256-checksummor.

## Golden set

`data/eval/golden.jsonl`: minst 50 handgranskade frågor på svenska och engelska. Varje rad innehåller id, språk, fråga, svarbar, relevanta (fil, sida), och nyckelfakta.

För att skillnänder ska syns trots statistisk osäkerhet krävs minst 50 frågor. En skillnad på 1–2 frågor är brus på den storleken.

## Arkitektur

```mermaid
flowchart LR
    subgraph Indexing
        PDF[PDF] --> CH[Chunk per sida\n100 ord + överlapp]
        CH --> E1[E5 passage embedding]
        CH --> B[BM25 index]
        E1 --> V[Chroma vector index]
    end
    subgraph Retrieval
        Q[Fråga sv/en] --> E2[E5 query embedding]
        Q --> BM25[BM25 sökning]
        E2 --> VEC[Vektorsökning]
        BM25 --> RRF[Reciprocal Rank Fusion]
        VEC --> RRF
    end
    subgraph Reranking
        RRF --> CE[Cross-encoder omrankning\ntop-k -> omordning]
        CE --> ANS[Svar + källor]
    end
```

Komponenter i `projects/03-hybrid-search-reranking/hybrid_search/`:

| Fil | Ansvar |
|---|---|
| `__init__.py` | Paketmarkör |
| `rrf.py` | Reciprocal Rank Fusion: slår ihop BM25- och vektorrankningar |
| `reranker.py` | Cross-encoder omrankare (lokell modell via sentence-transformers) |
| `hybrid.py` | HybridPipeline: BM25 + vektor + RRF + cross-encoder |
| `evaluate.py` | Eval-hjälpare: hit@k, MRR, nDCG@10, Wilson-intervall, McNemar |
| `kb.py` | Ladda/cacha SOU-sidor, bygg chunkar, bygg BM25 + vektorindex |

## Mått

| Mått | Definition |
|---|---|
| hit@1 | Andel besvarbara frågor där rätt (fil, sida) finns på plats 1 |
| hit@5 | Andel besvarbara frågor där rätt (fil, sida) finns bland topp-5 |
| MRR | Medel av 1/rank för första rätta träffen |
| nDCG@10 | Normaliserad diskumulativ kumulativ vinst vid k=10 |
| Latens p50/p95 | Sökning + omrankning per fråga |

Jämförelser görs parvis med exakt McNemar-test (`core.stats`).

## Baslinjer

1. **BM25 ensamt** – projekt 01:s resultat (hit@1 88 %, MRR 0.90 vid 100 ord).
2. **Vektorsökning ensamt** – projekt 01:s resultat (hit@1 75 %, MRR 0.86 vid 100 ord).
3. **Hybrid utan reranking** – BM25 + vektor med RRF, ingen cross-encoder.

## Byggordning

1. Skapa projektstruktur och koppla in `doc_qa.bm25` från projekt 01 via sys.path.
2. Implementera RRF-fusion i ren Python + tester.
3. Implementera cross-encoder omrankare + tester (mock-modell för tester).
4. Implementera HybridPipeline som kombinerar allt.
5. Skapa golden set (50+ frågor, sv+en).
6. Implementera `run_eval.py` som kör alla tre system och sparar `results/<datum>.json`.
7. Kör verklig eval och spara resultat.
8. Skriv README och INTERVIEW från den sparade resultatfilen.
9. Uppdatera ROADMAP, kör ruff och pytest, gör små commits på engelska.

## Definition av klart

- [ ] Engelsk README med problem, Mermaid-diagram, högst fem kommandon, resultattabell från `results/`, baslinjejämförelse, begränsningar, "What I'd do next".
- [ ] Bilingvalt golden set i `data/eval/` (minst 50 frågor).
- [ ] Ett evalkommando som skapar en ny resultatfil med full spårbarhet.
- [ ] Enhetstester + grön ruff och pytest.
- [ ] INTERVIEW.md med fem frågor och svarsiffror, tre designbeslut, vad som gick fel.
- [ ] ROADMAP visar projekt 03 som klart.

## Beslut att godkänna

- Återanvänder SOU-källan från projekt 01 (ingen ny licensgranskning behövs).
- Cross-encoder-modell väljs som är liten nog att köra lokalt utan GPU-krav för tester (mock i tester, verklig modell i eval).
- RRF-konstant k=60 (standardvärde).
