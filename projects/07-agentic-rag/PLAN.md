# PLAN – Projekt 07: Agentic RAG

Status: **planerad** (2026-12-15). Ingen produktkod eller data har skapats ännu.

## Mål

Bygg en agent som själv väljer verktyg i en loop: dokumentsök (från projekt 01 och 03),
SQL (från projekt 04) och en miniräknare. Antalet steg har ett tak och varje steg loggas.
Agenten ska kunna svara på flerstegsfrågor som kräver kombination av verktyg.

## Problemet

Enkel RAG (projekt 01) räcker inte för frågor som kräver flera steg, till exempel:
- "Vad är skillnaden i skuldsättning mellan Stockholm och Göteborg, och hur många
  år skulle det ta att betala av den skillnaden med 5000 kr i månaden?"
  (kräver dokumentsök + kalkylator)
- "Vilken kommun har högst skuldsättning per invånare, och vad är medelskulden
  per hushåll där?" (kräver dokumentsök + SQL)

En agent som själv väljer verktyg kan hantera sådana frågor, men kostar mer
(tokens, tid) och kan fastna i loopar. Projekt 07 mäter om agenten är värd
den extra kostnaden jämfört med enkel RAG.

## Arkitektur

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
    T1 -->|svara--> R[Slutgiltigt svar + citat]
    A -->|max steg nådd--> H[Handoff till människa]
```

Verktyg:
1. **Dokumentsök** – hämtar textavsnitt från Chroma-index (projekt 01/03)
2. **SQL** – kör genererad SQL mot SQLite (projekt 04)
3. **Miniräknare** – utför enkla aritmetiska operationer
4. **Svara** – avslutar loopen och ger slutgiltigt svar

Komponenter i `projects/07-agentic-rag/agentic_rag/`:

| Fil | Ansvar |
|---|---|
| `__init__.py` | Paketmarkör |
| `tools.py` | Verktyg: dokumentsök, SQL-exekvering, kalkylator |
| `agent.py` | Agent-loop: väljer verktyg, hanterar steggräns, loopdetektion |
| `pipeline.py` | Agentic RAG-pipeline: fråga -> agent -> svar |
| `evaluate.py` | Eval-hjälpare: korrekthet (domare från 06), steg, tokens, loopar |
| `kb.py` | Återanvänd KB från projekt 01/03/04 |

## Mått

| Mått | Definition |
|---|---|
| Korrekthet (domare) | `correct` från `core.judge` (qwen2.5:7b) |
| Antal steg per fråga | Medel och max antal agent-steg |
| Tokens per fråga | Summerat från `core.llm` |
| Kostnad per fråga | $0.00 (lokal Ollama) |
| Loop-frekvens | Andel frågor där agenten upprepar samma verktyg |
| Baslinje jämförelse | Projekt 01:s enkelstegs-RAG |

## Baslinje

Projekt 01:s RAG i ett enda steg (ingen agent-loop, inga verktyg utom dokumentsök).

## Golden set

`data/eval/golden.jsonl`: minst 30 flerstegsfrågor på svenska och engelska.
Varje fråga kräver minst två verktyg. Referenssvar och nyckelfakta anges per fråga.

## Byggordning

1. Skapa projektstruktur och koppla in `core.llm`, `core.judge`, `core.chunking`
2. Implementera verktyg (dokumentsök, SQL, kalkylator) + tester
3. Implementera agent-loop med steggräns och loopdetektion + tester
4. Implementera agentic RAG-pipeline + tester
5. Skapa golden set med flerstegsfrågor
6. Implementera `run_eval.py` som kör agent + baslinje och sparar resultat
7. Kör verklig eval och spara resultat
8. Skriv README och INTERVIEW från den sparade resultatfilen
9. Uppdatera ROADMAP, kör ruff och pytest, gör små commits på engelska

## Definition av klart

- [ ] Engelsk README med problem, Mermaid-diagram, högst fem kommandon, resultattabell från `results/`, baslinjejämförelse, begränsningar, "What I'd do next".
- [ ] Bilingvalt golden set i `data/eval/` (minst 30 flerstegsfrågor).
- [ ] Ett evalkommando som skapar en ny resultatfil med full spårbarhet.
- [ ] Enhetstester + grön ruff och pytest.
- [ ] INTERVIEW.md med fem frågor och svarsiffror, tre designbeslut, vad som gick fel.
- [ ] ROADMAP visar projekt 07 som klart.

## Beslut att godkänna

- Max 5 steg per agent-loop (hindrar oändliga loopar)
- Loopdetektion: samma verktyg får inte väljas 3 gånger i rad
- Alla LLM-anrop via `core.llm.LLMClient`
- Dokumentationssök använder projekt 01/03:s index (BM25 + vector)
- SQL använder projekt 04:s guardrails (SELECT-only, read-only)