# PLAN – Projekt 05: Multimodal RAG

Status: **planerad** (2026-12-14). Ingen produktkod eller data har skapats ännu.

## Mål

Bygg ett RAG-system som hanterar tabeller och figurer i PDF:er. Tabeller och bildbeskrivningar
indexeras som egna chunkar och kan återfinnas genom sökning. Figurer beskrivs med en lokal
bildmodell via Ollama (gemma3:4b har vision-stöd).

## Problemet

Projekt 01 läser bara text från PDF:er. Tabeller och figurer blir platt text eller ignoreras,
vilket gör att frågor vars svar bara finns i en tabell eller figur inte kan besvaras. Projekt 05
lägger till multimodal indexering: tabeller extraheras som strukturerade data, figurer beskrivs
med en lokal bildmodell, och båda indexeras som egna chunkar.

## Data

Använder samma SOU 2026:43 som projekt 01 (Riksdagens öppna data, redan verifierad licens).
Tabeller och figurer extraheras från PDF:en.

| Dokument | Källa | Licens |
|---|---|---|
| SOU 2026:43 *Åtgärder mot överskuldsättning* | Riksdagens öppna data | Fri återanvändning med attribution, 9 § upphovsrättslagen |

Inga PDF-filer committas. Ett skript laddar ner och bearbetar dem.

## Arkitektur

```mermaid
flowchart LR
    subgraph Indexing
        PDF[PDF] --> PT[Text per sida\n(pypdf)]
        PDF --> TE[Tabellextrahering\n(tabell-rader)]
        PDF --> FE[Tillgängliga bilder\n(renderas till PNG)]
        FE --> IM[Figurbeskrivning\ngemma3:4b via Ollama]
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

Komponenter i `projects/05-multimodal-rag/multimodal_rag/`:

| Fil | Ansvar |
|---|---|
| `__init__.py` | Paketmarkör |
| `table_extractor.py` | Extrahera tabeller från PDF-sidor (strukturerad text) |
| `figure_extractor.py` | Rendera PDF-sidor till PNG, hitta figurer |
| `image_describer.py` | Beskriv figurer med gemma3:4b via core.llm |
| `pipeline.py` | Multimodal RAG: indexera text + tabeller + figurer, sök och svara |
| `evaluate.py` | Eval-hjälpare: hit@k på rätt tabell/figur, domarbedömning från 06 |
| `kb.py` | Bygg Chroma-index med blandade chunktyper |

## Mått

| Mått | Definition |
|---|---|
| hit@k på rätt tabell/figur | Andel frågor där en chunk från rätt tabell eller figur finns bland topp-k |
| Korrekthet (domare) | `correct` och `grounded` från den validerade `qwen2.5:7b`-domaren i `core.judge` |
| Latens p50/p95 | Per fråga, inklusive bildbeskrivning vid indexering |

## Baslinje

Projekt 01:s pipeline (text-endast, ingen tabell/figur-hantering).

## Golden set

`data/eval/golden.jsonl`: minst 30 frågor på svenska och engelska. Varje fråga har svaret i en
tabell eller figur (inte i ren text). Varje rad anger vilken tabell/figur som innehåller svaret.

## Byggordning

1. Skapa projektstruktur och koppla in `core.llm`, `core.embeddings`, `core.judge`, `core.chunking`.
2. Implementera tabellextrahering från PDF + tester.
3. Implementera figurrendering och bildbeskrivning med gemma3:4b + tester (mock för tester).
4. Implementera multimodal indexering (text + tabeller + figurer som chunkar i Chroma).
5. Implementera RAG-pipeline (sökning + LLM-svar med citat).
6. Skapa golden set med tabell/figur-frågor.
7. Implementera `run_eval.py` som kör multimodal RAG + baslinje (projekt 01) och sparar resultat.
8. Kör verklig eval och spara resultat.
9. Skriv README och INTERVIEW från den sparade resultatfilen.
10. Uppdatera ROADMAP, kör ruff och pytest, gör små commits på engelska.

## Definition av klart

- [ ] Engelsk README med problem, Mermaid-diagram, högst fem kommandon, resultattabell från `results/`, baslinjejämförelse (projekt 01), begränsningar, "What I'd do next".
- [ ] Bilingvalt golden set i `data/eval/` (minst 30 frågor, svar i tabell/figur).
- [ ] Ett evalkommando som skapar en ny resultatfil med full spårbarhet.
- [ ] Enhetstester + grön ruff och pytest.
- [ ] INTERVIEW.md med fem frågor och svarsiffror, tre designbeslut, vad som gick fel.
- [ ] ROADMAP visar projekt 05 som klart.

## Beslut att godkänna

- gemma3:4b används för bildbeskrivning (har vision-stöd i Ollama).
- Tabeller extraheras som strukturerad text (rad för rad), inte som bilder.
- Figurer renderas till PNG och beskrivs med gemma3:4b; beskrivningen indexeras som en chunk.
- Alla chunkar (text, tabell, figur) indexeras i samma Chroma-samling med E5-embedding.
- Mock-modell för tester (ingen riktig bildmodell krävs i CI).