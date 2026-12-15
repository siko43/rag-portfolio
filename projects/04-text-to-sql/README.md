# 04 · Text-to-SQL

A system that translates natural language questions (Swedish/English) into SQL
against a SQLite database with Swedish municipality statistics. Three guardrails
protect the database:

1. **SELECT-only** – SQL is parsed with `sqlparse` (a real SQL parser, not regex);
   INSERT, UPDATE, DELETE, DROP, etc. are rejected.
2. **Read-only database** – SQLite opened with `PRAGMA query_only = ON`.
3. **SQLite busy timeout** – lock waits are limited; there is no deadline for
   long-running queries.

All LLM calls go through `core.llm.LLMClient`; default is Ollama with `qwen2.5:7b`.

## The problem

Letting users query a database with natural language is powerful but dangerous:
an LLM can generate destructive SQL (DELETE, DROP) or slow queries. Project 04
combines an LLM with SELECT-only validation and SQLite's query-only mode. It does
not yet enforce a deadline on long-running queries.

## How it works

```mermaid
flowchart LR
    Q[Fråga sv/en] --> P[Schema + exempelprompt]
    P --> LLM[core.llm qwen2.5:7b]
    LLM --> SQL[SQL-fråga]
    SQL --> G1{SELECT-only parser\n(sqlparse)}
    G1 -- ej SELECT --> B[Blockera farlig fråga]
    G1 -- SELECT --> R[Öppna DB skrivskyddad\nPRAGMA query_only = ON]
    R --> E[Kör SQL mot SQLite\nbusy timeout för lås]
    E --> RSLT[Resultat + execution accuracy]
```

- The system prompt includes the database schema (tables + columns) so the model
  knows what to query.
- `sqlparse` parses the generated SQL and checks that the first DML keyword is
  `SELECT`. Multiple statements are rejected.
- The connection is opened with `PRAGMA query_only = ON` as an extra safety
  layer, even though the parser already blocks non-SELECT.
- The configured 5-second busy timeout limits lock waits, not execution time.

## Run it

```bash
uv sync && ollama pull qwen2.5:7b
uv run python projects/04-text-to-sql/scripts/download_data.py
uv run python projects/04-text-to-sql/scripts/run_eval.py   # writes results/<date>.json
uv run streamlit run projects/04-text-to-sql/app.py          # demo UI
```

## Data

The SQLite database (`data/statistics.db`) uses hard-coded example municipality
data. The SCB API URL is a placeholder; the values have not been verified against SCB.

| Tabell | Kolumner | Källa | Licens |
|---|---|---|---|
| municipalities | code, name, county, population, area_km2 | Hard-coded example data | See repository license |

**License.** SCB:s statistik är öppen data som får återanvändas fritt.
Källa: Statistiska centralbyrån (SCB), https://www.scb.se/. Databasen skapas av
nedladdningsskriptet och committas inte. Detta projekt är inte affiliated med
eller godkänt av SCB.

**Golden set** (`data/eval/golden.jsonl`): 30 questions in Swedish and English,
15 per language. All answerable. Each question has reference SQL and key facts.
Tables and columns are from the `municipalities` table.

## Results

From [`results/2026-12-14_4.json`](results/2026-12-14_4.json): 30 golden questions,
LLM `qwen2.5:7b` via Ollama, SQLite database with 15 Swedish municipalities,
commit `f16442f`, run on 2026-12-14 (4.6 s total).

| Mått | Värde | 95 % Wilson-intervall |
|---|---|---|
| Execution accuracy | 60 % | 42 % – 75 % |
| Ogiltig SQL | 3 % | 1 % – 17 % |
| Genererad SQL avvisad som icke-SELECT | 0 % | 0 % – 11 % |
| Baslinje (utan schema) | 0 % | 0 % – 11 % |

**Tokens:** 4,945 in / 468 out. **Kostnad:** $0.00 (lokal Ollama).
The run was made with uncommitted changes (`f16442f-dirty`). The blocked rate is
over the golden questions, not a test set of dangerous SQL requests.

## Baseline

Baslinjen använder en prompt utan schemabeskrivning och exempel (endast en enkel
mallfråga baserad på nyckelord). Den når 0 % execution accuracy på samma 30
frågor.

McNemar-test: Text-to-SQL slår baslinjen med p = 7.6 × 10⁻⁶ (18 frågor där
Text-to-SQL har rätt och baslinjen fel, 0 åt andra hållet).

## Limitations

- **Litet golden set.** 30 frågor innebär att en fråga förändrar en andel med
  ungefär 3 procentenheter. Wilson-intervallen är breda.
- **Enkel databas.** Endast en tabell (`municipalities`) med 15 rader. Fler
  tabeller och mer komplexa frågor skulle testa systemet bättre.
- **Mock SCB-nedladdning.** SCB-API-URLen är en platshållare; databasen skapas
  från hårdkodade exempelvärden som inte verifierats mot SCB.
- **Ingen frågetidsgräns.** SQLite:s busy timeout stoppar inte långvarig exekvering.
- **Enkel baslinje.** Baslinjen är en enkel nyckelordsmall, inte en fullt
  utvecklad Text-to-SQL-baslinje.

## What I'd do next

1. Lägg till fler tabeller (t.ex. tidsserier, län, demografi) för mer komplexa
   frågor med JOINs.
2. Utöka golden set till 100+ frågor med en andra granskare.
3. Testa med en mer avancerad baslinje (few-shot prompting med exempel).
4. Lägg till felhantering som föreslår korrigering av SQL när exekvering misslyckas.
5. Utvärdera med en verklig SCB-API-nedladdning istället för exempeldata.
