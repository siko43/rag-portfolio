# 07 · Agentic RAG

An autonomous RAG agent that selects tools in a loop: document search (from projects 01/03),
SQL (from project 04), and a calculator. The agent decides which tool to use at each step,
up to a maximum of 5 steps, with loop detection to prevent infinite cycles.

## The problem

Simple RAG (project 01) answers questions in a single step using only retrieved documents.
But many real-world questions require multiple steps: finding data in documents, computing
derived values, or querying a database. An agentic RAG system lets the LLM choose tools
autonomously, but adds complexity: step limits, loop detection, and higher token costs.

## How it works

```mermaid
flowchart LR
    Q[Användarfråga] --> A{Agent loop\nmax 5 steg}
    A --> T1{Välj verktyg:\ndokumentsök / SQL / kalkylator / svara}
    T1 --> D[dokumentsök\n(projekt 01/03)]
    T1 --> S[SQL-fråga\n(projekt 04)]
    T1 --> C[miniräknare]
    D --> A
    S --> A
    C --> A
    T1 -->|svara--> R[Slutgiltigt svar]
    A -->|max steg nådd--> H[Handoff / avbryt]
```

Verktyg:
1. **Dokumentsök** – söker i Chroma-index med E5-embeddings (projekt 01/03)
2. **SQL** – kör SELECT-frågor mot SQLite med sqlparse-validering (projekt 04)
3. **Miniräknare** – utför enkla aritmetiska operationer
4. **Svara** – avslutar loopen med slutgiltigt svar

## Run it

```bash
uv sync --extra embeddings && ollama pull qwen2.5:7b
uv run python projects/07-agentic-rag/scripts/download_data.py
uv run python projects/07-agentic-rag/scripts/run_eval.py   # writes results/<date>.json
uv run streamlit run projects/07-agentic-rag/app.py          # demo UI
```

## Data

Uses the same data sources as projects 01 and 04:
- SOU 2026:43 *Åtgärder mot överskuldsättning* (Riksdagens öppna data)
- SOU 2026:44 *En stärkt förmåga till modern datadelning* (Riksdagens öppna data)
- SQLite database from project 04 (Swedish municipality statistics)

**License.** Riksdagens öppna data may be used and redistributed freely as long as the source
is credited ([terms](https://www.riksdagen.se/sv/dokument-och-lagar/riksdagens-oppna-data/anvandarstod/anvandningsvillkor/)).
SOU texts are also official documents without copyright under 9 § of the Swedish Copyright Act
(1960:729).

**Golden set** (`data/eval/golden.jsonl`): 30 multi-step questions in Swedish and English,
15 per language. Each question requires at least two tools (e.g., document search + calculator,
or SQL + document search).

## Results

Resultat är **inte meningsfulla än**. Agent-loopen upplever höga loopfrekvenser eftersom
Chroma-indexet från projekt 01 inte är tillgängligt i denna körning. Dokument-sökningsverktyget
returnerar inga resultat, vilket leder till upprepade verktygsanrop.

| Mått | Värde | 95 % Wilson-intervall |
|---|---|---|
| Korrekthet (domare) | inte meningsfull än | – |
| Förankring (domare) | inte meningsfull än | – |
| Loopfrekvens | inte meningsfull än | – |
| Genomsnittliga steg | inte meningsfull än | – |

## Baseline

Projekt 01:s enkelstegs-RAG (ingen agent-loop, endast dokumentsök). Baslinjen är enklare
men kan inte hantera flerstegsfrågor som kräver kalkylator eller SQL.

## Limitations

- **Tomt Chroma-index.** Dokument-sökningsverktyget har inga indexerade dokument eftersom
  projekt 01:s Chroma-index inte är tillgängligt. Agenten kan inte hitta information via
  dokumentsök.
- **Hög loopfrekvens.** Utan dokument-sökresultat fastnar agenten i upprepade verktygsanrop.
  Loop-detektorn (3 gånger samma verktyg i rad) fångar de flesta, men svaret blir ofullständigt.
- **Inte utvärderat mot baslinje.** Baslinje-jämförelse med projekt 01:s enkelstegs-RAG har
  inte genomförts meningsfullt.
- **Litet golden set.** 30 flerstegsfrågor ger breda konfidensintervall.

## What I'd do next

1. Koppla ihop med projekt 01:s Chroma-index så dokument-sök fungerar.
2. Testa agenten med riktiga flerstegsfrågor där dokument-sök returnerar relevanta resultat.
3. Jämför agenten mot projekt 01:s enkelstegs-RAG på samma golden set.
4. Utöka verktygsuppsättningen (t.ex. webbsökning, diagramläsning).
5. Lägg till steg-vis utvärdering (varje steg bedöms separat, inte bara slutresultatet).
