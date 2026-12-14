# 04 · Text-to-SQL

A system that translates natural language questions (Swedish/English) into SQL
against a SQLite database with Swedish municipality statistics. Three guardrails
protect the database:

1. **SELECT-only** – SQL is parsed with `sqlparse` (a real SQL parser, not regex);
   INSERT, UPDATE, DELETE, DROP, etc. are rejected.
2. **Read-only database** – SQLite opened with `PRAGMA query_only = ON`.
3. **Query timeout** – each query has a 5-second timeout.

All LLM calls go through `core.llm.LLMClient`; default is Ollama with `qwen2.5:7b`.

## The problem

Letting users query a database with natural language is powerful but dangerous:
an LLM can generate destructive SQL (DELETE, DROP) or slow queries that lock the
database. Project 04 shows how to combine a capable LLM with strict guardrails
so that only safe, read-only SELECT queries ever reach the database.

## How it works

```mermaid
flowchart LR
    Q[Fråga sv/en] --> P[Schema + exempelprompt]
    P --> LLM[core.llm qwen2.5:7b]
    LLM --> SQL[SQL-fråga]
    SQL --> G1{SELECT-only parser\n(sqlparse)}
    G1 -- ej SELECT --> B[Blockera farlig fråga]
    G1 -- SELECT --> R[Öppna DB skrivskyddad\nPRAGMA query_only = ON]
    R --> T[Tidsgräns 5s per fråga]
    T -- timeout --> B
    T -- klart --> E[Kör SQL mot SQLite]
    E --> RSLT[Resultat + execution accuracy]
```

- The system prompt includes the database schema (tables + columns) so the model
  knows what to query.
- `sqlparse` parses the generated SQL and checks that the first DML keyword is
  `SELECT`. Multiple statements are rejected.
- The connection is opened with `PRAGMA query_only = ON` as an extra safety
  layer, even though the parser already blocks non-SELECT.
- A 5-second timeout prevents slow queries from blocking the database.

## Run it

```bash
uv sync && ollama pull qwen2.5:7b
uv run python projects/04-text-to-sql/scripts/download_data.py
uv run python projects/04-text-to-sql/scripts/run_eval.py   # writes results/<date>.json
uv run streamlit run projects/04-text-to-sql/app.py          # demo UI
```

## Data

The SQLite database (`data/statistics.db`) contains Swedish municipality
statistics from SCB (Statistiska centralbyrån), which is open data:

| Tabell | Kolumner | Källa | Licens |
|---|---|---|---|
| municipalities | code, name, county, population, area_km2 | SCB | Öppen data, fri återanvändning |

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
| Blockerade farliga frågor | 0 % | 0 % – 11 % |
| Baslinje (utan schema) | 0 % | 0 % – 11 % |

**Tokens:** 4,945 in / 468 out. **Kostnad:** $0.00 (lokal Ollama).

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
- **Mock SCB-nedladdning.** SCB-API-URLen i sources.json är en platshållare;
  databasen skapas från exempeldata som representerar SCB:s kommunstatistik.
- **Enkel baslinje.** Baslinjen är en enkel nyckelordsmall, inte en fullt
  utvecklad Text-to-SQL-baslinje.

## What I'd do next

1. Lägg till fler tabeller (t.ex. tidsserier, län, demografi) för mer komplexa
   frågor med JOINs.
2. Utöka golden set till 100+ frågor med en andra granskare.
3. Testa med en mer avancerad baslinje (few-shot prompting med exempel).
4. Lägg till felhantering som föreslår korrigering av SQL när exekvering misslyckas.
5. Utvärdera med en verklig SCB-API-nedladdning istället för exempeldata.
