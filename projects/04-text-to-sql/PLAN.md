# PLAN – Projekt 04: Text-to-SQL

Status: **planerad** (2026-12-14). Ingen produktkod eller data har skapats ännu.

## Mål

Bygg ett system som översätter frågor på naturligt språk (svenska/engelska) till SQL mot en SQLite-databas med öppen statistik. Tre skydd:

1. **Bara SELECT tillåts** – kontrolleras med en riktig SQL-parser, inte bara regex.
2. **Databasen öppnas skrivskyddad** – inga skrivningar möjliga.
3. **Varje fråga har en tidsgräns** – långsamma frågor avbryts.

Alla LLM-anrop går genom `core.llm.LLMClient`; standard är Ollama med `qwen2.5:7b`.

## Data

Använder öppen statistik från SCB (Statistiska centralbyrån) eller Riksdagens öppna data. Licensen kontrolleras före användning.

| Datakälla | Källa | Licens |
|---|---|---|
| SCB befolkningsstatistik | api.scb.se | SCB:s data är öppen och får återanvändas |
| Riksdagens öppna data | data.riksdagen.se | Fri återanvändning med attribution |

Inga databaser committas. Ett skript skapar SQLite-databasen från nedladdad CSV/JSON.

## Arkitektur

```mermaid
flowchart LR
    Q[Fråga sv/en] --> P[Schema + exempelprompt]
    P --> LLM[core.llm qwen2.5:7b]
    LLM --> SQL[SQL-fråga]
    SQL --> G1{SELECT-only parser}
    G1 -- ej SELECT --> B[Blockera farlig fråga]
    G1 -- SELECT --> R[Öppna DB skrivskyddad]
    R --> T[Tidsgräns per fråga]
    T -- timeout --> B
    T -- klart --> E[Kör SQL mot SQLite]
    E --> RSLT[Resultat + execution accuracy]
```

Komponenter i `projects/04-text-to-sql/text_to_sql/`:

| Fil | Ansvar |
|---|---|
| `__init__.py` | Paketmarkör |
| `guard.py` | SQL-parser (sqlparse), SELECT-only-kontroll, read-only-koppling, timeout |
| `pipeline.py` | Text-to-SQL-prompt, LLM-anrop, exekvering, resultatjämförelse |
| `db.py` | Skapa/ladda SQLite-databas från öppen data |
| `evaluate.py` | Eval-hjälpare: execution accuracy, ogiltig SQL, blockerade frågor, Wilson-intervall |
| `schema.py` | Schema-beskrivning för prompten |

## Mått

| Mått | Definition |
|---|---|
| Execution accuracy | Andel frågor där genererat SQL ger samma resultat som referens-SQL |
| Ogiltig SQL | Andel frågor där LLM producerar SQL som inte går att parsa eller exekvera |
| Blockerade farliga frågor | Andel icke-SELECT-frågor som blockeras av guardrails |
| Latens p50/p95 | Per fråga, från LLM-anrop till resultat |

## Baslinje

Prompt utan schemabeskrivning och exempel, eller enkla mallfrågor. Samma databas och samma referens-SQL.

## Golden set

`data/eval/golden.jsonl`: minst 30 frågor på svenska och engelska. Varje rad innehåller id, språk, fråga, referens-SQL, förväntat resultat (eller resultat-hash), samt svårighetsgrad.

## Byggordning

1. Skapa projektstruktur och koppla in `core.llm` samt `core.stats`.
2. Implementera SQL-guardrails med sqlparse (SELECT-only, read-only, timeout) + tester.
3. Implementera SQLite-databasskapande från öppen data + tester.
4. Implementera Text-to-SQL-pipeline (prompt, LLM-anrop, exekvering, jämförelse).
5. Skapa golden set med referens-SQL.
6. Implementera `run_eval.py` som kör pipeline + baslinje och sparar `results/<datum>.json`.
7. Kör verklig eval och spara resultat.
8. Skriv README och INTERVIEW från den sparade resultatfilen.
9. Uppdatera ROADMAP, kör ruff och pytest, gör små commits på engelska.

## Definition av klart

- [ ] Engelsk README med problem, Mermaid-diagram, högst fem kommandon, resultattabell från `results/`, baslinjejämförelse, begränsningar, "What I'd do next".
- [ ] Bilingvalt golden set i `data/eval/` med referens-SQL.
- [ ] Ett evalkommando som skapar en ny resultatfil med full spårbarhet.
- [ ] Enhetstester + grön ruff och pytest.
- [ ] INTERVIEW.md med fem frågor och svarsiffror, tre designbeslut, vad som gick fel.
- [ ] ROADMAP visar projekt 04 som klart.

## Beslut att godkänna

- SQL-parser via `sqlparse` (ren Python, ingen SQL-körning i parsern).
- Databasen öppnas med `mode=ro` (read-only) i SQLite.
- Timeout sätts per fråga via SQLite's `busy_timeout` eller egen tidsövervakning.
- Referens-SQL skrivs för hand per golden set-fråga och resultatet sparas i results-filen.
