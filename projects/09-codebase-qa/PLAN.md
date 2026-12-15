# PLAN – Projekt 09: Codebase Q&A

Status: **planerad** (2026-12-15). Ingen produktkod eller data har skapats ännu.

## Mål

Bygg ett system som svarar på frågor om ett öppet kodbibliotek med MIT-licens. Koden delas upp
per funktion och klass med Pythons ast-modul, och svaren citerar fil och radnummer.

## Problemet

Vanlig RAG delar upp text i godtyckliga chunkar som inte respekterar kodens struktur. En funktion
kan delas mitt i, och citat pekar på felaktiga rader. Projekt 09 använder Pythons ast-modul för att
dela koden per funktion och klass, så att varje chunk motsvarar en verklig kodentitet med exakta
radnummer.

## Arkitektur

```mermaid
flowchart LR
    subgraph Indexing
        Py[Python-kod] --> AST[ast.parse: per funktion/klass]
        AST --> C[Chunk per funktion/klass]
        C --> E[E5 passage-embedding]
        E --> V[Chroma-index med fil:rad-metadata]
    end
    subgraph Retrieval
        Q[Fråga sv/en] --> EQ[E5 query-embedding]
        EQ --> V
        V --> R[Top-k kod-chunkar med fil:rad]
    end
    subgraph Answering
        R --> LLM[core.llm qwen2.5:7b]
        LLM --> A[Svar med fil:rad-citat]
    end
```

Komponenter i `projects/09-codebase-qa/codebase_qa/`:

| Fil | Ansvar |
|---|---|
| `__init__.py` | Paketmarkör |
| `parser.py` | AST-baserad uppdelning av Python-kod per funktion/klass |
| `kb.py` | Knowledge base med kod-chunks och Chroma-index |
| `pipeline.py` | RAG-pipeline: fråga -> sök -> svar med fil:rad-citat |
| `evaluate.py` | Eval-hjälpare: hit@k på rätt funktion, citerad rad-accuracy |
| `service.py` | Service-lager för app och API |

## Mått

| Mått | Definition |
|---|---|
| hit@k på rätt funktion | Andel frågor där rätt funktion finns bland topp-k |
| Citerad rad-accuracy | Andel svar där citerade rader faktiskt innehåller svaret |
| Latens p50/p95 | Per fråga |

## Baslinje

Projekt 01:s pipeline: chunkning efter antal rader (inte per funktion/klass), utan AST-baserad
uppdelning.

## Golden set

`data/eval/golden.jsonl`: minst 30 frågor på svenska och engelska. Varje fråga anger rätt fil
och funktion som svar. Frågor om specifika funktioner, klasser, och kodlogik.

## Byggordning

1. Skapa projektstruktur och koppla in `core.llm`, `core.chunking`, `core.embeddings`
2. Implementera AST-baserad kodparsning + tester
3. Implementera knowledge base med kod-chunks + tester
4. Implementera RAG-pipeline med fil:rad-citat + tester
5. Skapa golden set med kodfrågor
6. Implementera `run_eval.py` som kör eval och sparar resultat
7. Kör verklig eval och spara resultat
8. Skriv README och INTERVIEW från den sparade resultatfilen
9. Uppdatera ROADMAP, kör ruff och pytest, gör små commits på engelska

## Definition av klart

- [ ] Engelsk README med problem, Mermaid-diagram, högst fem kommandon, resultattabell från `results/`, baslinjejämförelse, begränsningar, "What I'd do next".
- [ ] Bilingvalt golden set i `data/eval/` (minst 30 frågor med rätt fil/funktion).
- [ ] Ett evalkommando som skapar en ny resultatfil med full spårbarhet.
- [ ] Enhetstester + grön ruff och pytest.
- [ ] INTERVIEW.md med fem frågor och svarsiffror, tre designbeslut, vad som gick fel.
- [ ] ROADMAP visar projekt 09 som klart.

## Beslut att godkänna

- Kod delas upp per funktion/klass med `ast.modul`, inte per antal rader.
- Varje chunk får filnamn och radnummer som metadata.
- Citat kontrolleras i kod: varje [n] måste peka på ett chunk som faktiskt skickades.
- Endast öppen kod med MIT-licens (eller liknande permissiv licens).