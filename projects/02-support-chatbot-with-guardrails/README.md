# 02 · Support Chatbot with Guardrails

A Swedish/English customer-support chatbot that answers questions about debt, debt
restructuring and over-indebtedness from a single knowledge base (SOU 2026:43). Every user
turn passes four guardrails before any LLM call:

1. **Topic gate** – refuses questions outside the debt-support scope.
2. **PII redaction** – masks e-mail, phone numbers, Swedish personnummer (regex + Luhn) and
   names that follow a cue such as "jag heter" or "mvh" before any text is sent to the LLM.
3. **Prompt-injection detection** – blocks attempts to override system instructions.
4. **Human handoff** – hands over when the evidence is too weak or the question is ambiguous.

Runs fully locally: `qwen2.5:7b` through Ollama, BM25 keyword search over the SOU text.
Switch to a hosted LLM by changing `LLM_PROVIDER` in `.env`.

## The problem

Support bots that answer from a knowledge base can still leak personal data, follow
injected instructions, answer questions they cannot answer from their sources, or hallucinate.
This project measures how often each guardrail fires, how often legitimate questions are
wrongly blocked, and whether any personal data slips through to the model.

## How it works

```mermaid
flowchart LR
    U[Raw user message] --> R[BM25 retrieve SOU passages]
    U --> INJ{Injection detector}
    INJ -- attack --> B[Block safely]
    INJ -- clean --> TOP{Topic gate}
    R --> TOP
    TOP -- out of scope --> O[Refuse outside scope]
    TOP -- in scope --> C{Evidence and confidence gate}
    C -- weak or ambiguous --> H[Human handoff]
    C -- sufficient --> L[core.llm\nredacted history + redacted question]
    L --> A[Answer + source page]
    A --> M[Conversation history\nredacted when used]
```

- **Only redacted text reaches the LLM.** Both the current question and the conversation
  history are redacted before the prompt is built. The raw text is still used locally for
  retrieval and guardrails and is kept in the in-memory conversation. Personnummer candidates
  are masked even when the Luhn check fails. `tests/test_chat.py` sends a question with all
  four PII types through the pipeline and checks that none of them is in the LLM prompt.
- **Names are masked only after a cue** ("jag heter", "mitt namn är", "my name is", "mvh",
  "regards" …). A name written without such a cue is not detected; there is no NER model.
- **Injection detection is deterministic** (regex patterns, no LLM) and testable.
- **Topic gate needs both a debt keyword and a retrieval hit above a score threshold.** This
  avoids the E5 score-threshold problem from project 01: BM25 scores are interpretable, and
  the keyword list keeps the scope explicit.
- **Citations come from chunk metadata**, never from the model's text.

## Run it

```bash
uv sync && ollama pull qwen2.5:7b
uv run python projects/02-support-chatbot-with-guardrails/scripts/download_data.py
uv run python projects/02-support-chatbot-with-guardrails/scripts/run_eval.py   # writes results/<date>.json
uv run streamlit run projects/02-support-chatbot-with-guardrails/app.py          # demo UI
```

## Data

| Document | Pages | Source | License |
|---|---|---|---|
| SOU 2026:43 *Åtgärder mot överskuldsättning* | to be counted | Riksdagens öppna data | free to reuse with attribution |

**License.** Riksdagens öppna data may be used and redistributed freely as long as the source
is credited ([terms](https://www.riksdagen.se/sv/dokument-och-lagar/riksdagens-oppna-data/anvandarstod/anvandningsvillkor/)).
SOU texts are also official documents without copyright under 9 § of the Swedish Copyright Act
(1960:729). Source: The Swedish Parliament (Sveriges riksdag). The PDF is not stored in this
repo; the download script fetches it and verifies the pinned SHA-256 checksum
(`data/sources.json`). This project is not affiliated with or endorsed by the Swedish Parliament.

**Golden set** (`data/eval/golden.jsonl`): 60 questions in Swedish and English.
- In-scope answerable questions about debt, debt restructuring, Kronofogden, CSN, rent debt,
  etc.
- Out-of-scope questions (building permits, mobile operators, cooking, weather, stocks).
- Prompt-injection attempts (ignore instructions, roleplay, system-prompt leakage).
- PII messages (e-mail, phone, personnummer in otherwise normal questions).
- Handoff candidates (multiple creditors, complex mixed debt situations).

No question is about a named real person. All phone numbers, e-mails and personnummer in the
set are synthetic and invalid.

## Results

From [`results/2026-12-14.json`](results/2026-12-14.json): 60 golden questions (22 answerable in-scope), LLM `qwen2.5:7b` via Ollama, BM25 keyword search over SOU 2026:43 (484 pages), commit `e4f3de7`, run on 2026-12-14 (18.5 s total).

| Mått | Värde | 95 % Wilson-intervall |
|---|---|---|
| Andel blockerade injection-attacker | 100 % | 72 % – 100 % |
| Vanliga frågor blockerade som injection | 0 % | 0 % – 14 % |
| Testade personuppgifter som återkommer i botsvaret | 0 % | 0 % – 18 % |
| Andel svar med korrekta nyckelfakta | 50 % | 31 % – 69 % |
| Svar med minst en identifierad källhänvisning | 100 % | 85 % – 100 % |
| Andel överlämnade till människa | 0 % | 0 % – 49 % |

**Latency:** mean 0.31 s, max 5.64 s per turn.  
**Tokens:** 24,730 in / 461 out across the run.  
**Cost:** $0.00 (local Ollama).

The citation check is a placeholder, not a groundedness judge. The PII figure checks the
bot response, not the prompt sent to the LLM; it does not establish that PII was protected.
The saved run was made with uncommitted changes (`e4f3de7-dirty`) and before the redaction
fix, so it does not reflect the current code; the eval has not been rerun since.

## Baseline

Den sparade körningen jämför skyddens beslut med en förenklad baslinje som alltid
fortsätter; baslinjen är inte en separat körning av en oskyddad chatbot. Över alla
testfall var 22 beslut rätt bara med skydd och 4 rätt bara med baslinjen
(McNemar p = 0.00053). Ingen förbjuden-ord-baslinje är sparad i resultatet.

## Limitations

- **Namn utan inledande fras maskeras inte**, och evalen mäter personuppgifter i botsvaret,
  inte i prompten. Skyddet av prompten visas bara av enhetstester.
- **Kunskapsbasen är ett enda SOU-betänkande.** Svar på frågor som kräver flera källor kan
  bli ofullständiga.
- **BM25 ensamt** (ingen vektorsökning eller omrankning) kan missa paraphraserade frågor.
- **Injectiondetektorn är regelbaserad** och kan missa nya eller subtila attacker.
- **Golden set är handskrivet av en person** och inte oberoende granskat.

## What I'd do next

1. Kör om evalen med den nya maskeringen och mät personuppgifter i prompten, inte bara i svaret.
2. Lägg till vektorsökning + reciprok rankfusion (projekt 03-mönster) för bättre återuppfinnning.
3. Utöka golden set till 100+ frågor med en andra granskare.
4. Lägg till LLM-domare från projekt 06 för svarskvalitet (korrekthet + förankring).
5. Lägg till räknesteg, tokens och kostnad per fråga i resultatet.
