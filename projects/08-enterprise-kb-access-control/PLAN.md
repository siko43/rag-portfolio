# PLAN – Projekt 08: Enterprise KB with Access Control

Status: **planerad** (2026-12-15). Ingen produktkod eller data har skapats ännu.

## Mål

Bygg en kunskapsbas där varje dokument har grupp-baserade behörigheter. Användare med olika roller
testas för att säkerställa att de inte kan läsa dokument de inte har tillgång till. Behörighetsfiltret
ligger i själva sökningen, inte efteråt – så att känslig information inte kan läcka via sammanfattningar
eller sidokanaler.

## Problemet

I ett vanligt RAG-system hämtas dokument först, och behörighetskontroll sker efteråt (eller inte alls).
Detta kan leda till läckor: en användare som inte har tillgång till ett dokument kan ändå få dess innehåll
via en sammanfattning eller citat från ett annat dokument. Projekt 08 bygger ett system där behörighetsfiltrering
sker på index-nivå, så att obehöriga dokument aldrig returneras i sökresultatet.

## Arkitektur

```mermaid
flowchart LR
    subgraph Indexing
        D[Dokument] --> G[Grupper/behörigheter]
        G --> P[Permissions-metadata per chunk]
        P --> I[Chroma-index med metadata-filter]
    end
    subgraph Search
        U[Användare + roll] --> G2[Användarens grupper]
        Q[Fråga] --> S[Sök med grupp-filter]
        S --> I
    end
    subgraph Answering
        S --> R[Bara tillåtna dokument returneras]
        R --> L[LLM-svar med citat från tillåtna dokument]
    end
```

Komponenter i `projects/08-enterprise-kb-access-control/enterprise_kb/`:

| Fil | Ansvar |
|---|---|
| `__init__.py` | Paketmarkör |
| `auth.py` | Användarroller, grupper, behörighetskontroll |
| `kb.py` | Knowledge base med permissions-filterad sökning |
| `pipeline.py` | RAG-pipeline som bara hämtar tillåtna dokument |
| `evaluate.py` | Eval-hjälpare: läck-rate (Wilson CI), recall, McNemar |
| `baseline.py` | Baslinje: filtrering efter sökning (kan läcka) |

## Mått

| Mått | Definition |
|---|---|
| Läck-rate | Andel frågor där obehörigt dokumentreturneras (ska vara 0) |
| Övre Wilson-gräns | För "0 av n" läckor, den övre konfidensgränsen |
| Recall | Andel tillåtna dokument som hittas |
| Baseline jämförelse | Filtrering efter sökning (kan läcka via sammanfattningar) |

## Baslinje

Filtrering efter sökningen: hämta först, filtrera sedan. Kan läcka via sammanfattningar,
citat, eller sidokanaler i LLM-svaret.

## Golden set

`data/eval/golden.jsonl`: minst 30 frågor på svenska och engelska. Varje fråga anger vilken
användarroll som ställer den, vilka dokument som är tillåtna, och vilka som är otillåtna.
Frågor som testar läckor (svaret finns bara i otillåtna dokument).

## Byggordning

1. Skapa projektstruktur och koppla in `core.llm`, `core.chunking`, `core.embeddings`
2. Implementera auth-modell (användare, grupper, behörigheter) + tester
3. Implementera permissions-filterad KB + tester
4. Implementera RAG-pipeline med auth + tester
5. Implementera baslinje (filtrering efter sökning) + tester
6. Skapa golden set med access control-scenarier
7. Implementera `run_eval.py` som kör båda systemen och sparar resultat
8. Kör verklig eval och spara resultat
9. Skriv README och INTERVIEW från den sparade resultatfilen
10. Uppdatera ROADMAP, kör ruff och pytest, gör små commits på engelska

## Definition av klart

- [ ] Engelsk README med problem, Mermaid-diagram, högst fem kommandon, resultattabell från `results/`, baslinjejämförelse, begränsningar, "What I'd do next".
- [ ] Bilingvalt golden set i `data/eval/` (minst 30 frågor med access control-scenarier).
- [ ] Ett evalkommando som skapar en ny resultatfil med full spårbarhet.
- [ ] Enhetstester + grön ruff och pytest.
- [ ] INTERVIEW.md med fem frågor och svarsiffror, tre designbeslut, vad som gick fel.
- [ ] ROADMAP visar projekt 08 som klart.

## Beslut att godkänna

- Behörighetsfiltrering sker på Chroma-nivå (where-clause på grupp-metadata), inte efteråt.
- Varje dokument har en lista över tillåtna grupper.
- Användare tillhör en eller flera grupper.
- Inga riktiga personuppgifter i testdata (påhittade grupper och användare).
- Läck-rate på 0 redovisas med övre Wilson-gräns (inte "aldrig").