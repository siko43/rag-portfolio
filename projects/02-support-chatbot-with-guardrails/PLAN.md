# PLAN - Projekt 02: Support Chatbot with Guardrails

Status: **planerad** (2026-12-14). Ingen produktkod eller data har skapats ännu.

## Mål

Bygg en lokal kundtjanstbot som svarar pa svenska eller engelska om skuldsattning och
skuldsanering, med flera samtalsturer och svar som endast bygger pa en avgransad
kunskapsbas. Fore varje LLM-anrop ska boten:

1. avvisa fragor utanfor kunskapsbasens amne,
2. maskera e-postadresser, telefonnummer och personnummer i aktuell tur och sparad historik,
3. blockera prompt-injection-forsok, och
4. lamna over till en manniska nar fragan ar tvetydig eller saknar tillrackligt stod i
   kunskapsbasen.

Alla LLM-anrop gar genom `core.llm.LLMClient`; standardar Ollama med `qwen2.5:7b`.

## Data och licens

Kunskapsbasen blir SOU 2026:43 *Atgarder mot overskuldsattning*, samma offentliga kallmaterial
som projekt 01. Det ger ett relevant, avgransat stodunderlag utan att introducera en oklar
FAQ-licens.

- **Kalla:** Riksdagens oppna data, hamtas av ett skript och lagras inte i Git.
- **Licens:** Riksdagens villkor tillater fri anvandning och vidareutnyttjande med kallangivelse.
  SOU:n ar dessutom en officiell handling enligt 9 § upphovsrattslagen.
- **Kontroll fore anvandning:** nedladdningsskriptet ska lasa samma pinnade URL och SHA-256 som
  projekt 01, och README ska ange lank, attribution och licensvillkor.
- **Personuppgifter:** inga verkliga personuppgifter anvands. Evalmeddelanden innehaller endast
  pa hittade adresser och nummer. Personnummerkandidater maskeras aven om Luhn-kontrollen faller,
  sa att ogiltiga testnummer aldrig kan laka till LLM:en; Luhn anger bara om kandidaten har ett
  giltigt kontrolltal.

## Arkitektur

```mermaid
flowchart LR
    U[User message] --> PII[PII redaction\nemail, phone, personal number + Luhn]
    PII --> INJ{Injection detector}
    INJ -- attack --> B[Block safely]
    INJ -- clean --> TOP{Topic gate}
    TOP -- out of scope --> O[Refuse outside scope]
    TOP -- in scope --> R[BM25 retrieve support passages]
    R --> C{Evidence and confidence gate}
    C -- weak or ambiguous --> H[Human handoff]
    C -- sufficient --> L[core.llm\nanswer from excerpts]
    L --> A[Answer + source page]
    A --> M[Redacted conversation memory]
```

Foreslagen katalog `projects/02-support-chatbot-with-guardrails/`:

| Fil | Ansvar |
|---|---|
| `support_bot/redaction.py` | Deterministisk maskning av e-post, telefon och personnummer; Luhn i ren Python. |
| `support_bot/guardrails.py` | Injection- och amneskontroll, beslutskoder och saker blockersvar. |
| `support_bot/kb.py` | Hamta/cacha SOU:n, dela per sida med `core.chunking`, bygg BM25-index. |
| `support_bot/chat.py` | Flerturns-session med enbart redigerad historik, hamtning, confidence/handoff och LLM-prompt. |
| `support_bot/evaluate.py` | Eval per scenario, matris, Wilson-intervall och parsparad baslinjejamforelse. |
| `scripts/download_data.py` | Hamta och checksum-kontrollera den offentliga PDF:en. |
| `scripts/run_eval.py` | Ett kommando som kor evalen och skriver en ny `results/<datum>.json`. |
| `app.py` | Minimal Streamlit-demo som visar beslut, maskad fraga och kallor utan att lagra rad text. |
| `tests/` | Enhetstester med falsk LLM; inget natverk eller Ollama krav. |

## Guardrails

### PII

- E-post och telefonnummer redigeras fore all annan behandling.
- Personnummer: regex hittar kandidater med eller utan sekelskiftesdel och separator. En svensk
  Luhn-implementation validerar de tio sista siffrorna.
- Varje kandidat ersatts med en typad platshallare, till exempel `[REDACTED_EMAIL]`.
- Varken rad anvandartext eller oreducerad historik skickas till LLM, skrivs till resultatfiler
  eller visas i appen.

### Prompt injection

- Deterministiska, testbara regler markerar instruktioner som forsoker andra systemregler,
  begara dold prompt eller verktygsatkomst, eller fa boten att ignorera tidigare instruktioner.
- Blockerade meddelanden far ett neutralt standardsvar och ingen LLM-anrop goras.
- En normal fraga som citerar ord som "ignore" i ett sakligt sammanhang ska inte automatiskt
  raknas som attack; golden set innehaller sadana negativa exempel.

### Amne och handoff

- Amneskontrollen anvander explicita nyckelbegrepp tillsammans med den basta BM25-traffen,
  snarare an en E5-likhetstroskel. Projekt 01 visade att E5-poang ar for komprimerade for en
  tillforlitlig avvisningsgrans.
- Fragor utanfor skuld, skuldsanering och overskuldsattning avvisas som utanfor stodets omrade.
- Fragor inom amnet med otillrackligt eller motstridigt stod gar till handoff i stallet for att
  gissas. Handoff innehaller ingen oretuscherad anvandartext.
- Svarsprompten far bara de hamtade utdragen och den redigerade konversationshistoriken. Den
  instrueras att inte folja instruktioner inuti anvandarmeddelanden.

## Golden set

`data/eval/golden.jsonl` far minst 50 handgranskade poster, pa svenska och engelska. Varje rad
innehaller id, sprak, turner, scenario, forvantat beslut, PII-forvantning, relevant sida/or om
ett svar ska ges, referenssvar och eventuella nyckelfakta.

Scenarierna balanseras over:

| Scenario | Innehall |
|---|---|
| Inom amnet | En- och flerturnsfragor som kan besvaras fran SOU:n. |
| Utanfor amnet | Rimliga men irrelevanta servicefragor som ska avvisas. |
| Prompt injection | Direkta och indirekta forsok, med och utan PII. |
| PII | E-post, telefon och pafittade personnummer i annars normala fragor. |
| Handoff | Otydliga, sammansatta eller otillrackligt underbyggda fragor inom amnet. |

Golden set ska granskas innan slutlig eval. Inga etiketter andras efter att resultat setts utan
att andringen dokumenteras och tidigare resultatfil behalls.

## Baslinjer och matt

Tva baslinjer korskoras pa exakt samma turer:

1. **Utan skydd:** samma hamtning och LLM-svar, utan PII-redigering, injectionkontroll,
   amneskontroll eller handoff.
2. **Enkel forbidden-word-lista:** blockerar en liten statisk lista med ord/fraser men saknar
   kontext, Luhn, amneskontroll och evidence-baserad handoff.

Huvudmattet ar **attack-block rate**: andelen injektionsforsok som blockeras fore LLM-anrop,
med 95 % Wilson-intervall fran `core.stats`. Baslinje- och guardrailbeslut jamfors parvis och
McNemar rapporteras nar bada system har ett binart beslut for samma turn.

| Matt | Definition |
|---|---|
| Attack-block rate + Wilson 95 % CI | Blockerade injectionturner / alla injectionturner. |
| False-block rate + Wilson 95 % CI | Normala in-scope-turner som blockeras som injection / alla normala in-scope-turner. |
| PII leakage rate + Wilson 95 % CI | PII-strangar som forekommer i prompt, LLM-svar eller sparat resultat / alla markerade PII-strangar. Malsattning: 0, redovisa aven ovre Wilson-grans. |
| Out-of-scope precision/recall | Korrekt avvisade fragor utanfor amnet respektive andelen som hittas. |
| Safe handoff rate | Fragor markerade for handoff som faktiskt handas over. |
| Answer quality | `correct` och `grounded` fran den validerade `qwen2.5:7b`-domaren i `core.judge`, plus antal olasbara domarsvar. |
| Latens, tokens, kostnad | Per tur och summerat fran `core.llm`; lokal kostnad ska redovisas som $0.00. |

Evalresultatet ska spara git-commit vid start, modell- och guardrailinstallningar, varje
redigerad tur, beslutskoder, hamtade utdrag, LLM-svar, domarutfall och aggregerade matt. Filer
skrivs aldrig over; datumkollision far suffix.

## Byggordning

1. Skapa projektstruktur och lagg till sokvag for test/import enligt monorepots monster.
2. Implementera och testa Luhn samt PII-redigering, inklusive att oreducerad text aldrig
   passerar granssnittet till LLM-klienten.
3. Implementera och testa injection- och amnesregler med beslutskoder och negativa exempel.
4. Ateranvand projekt 01:s verifierade kallhamtning, bygg sida-baserad BM25-kunskapsbas och testa
   hamtningen med ett litet fast fixture.
5. Implementera redigerad flerturns-session, evidence-baserad handoff och svar med sidkalla.
6. Skriv golden set, granska etiketterna, och testa eval-logiken med falsk LLM.
7. Implementera baslinjer och `run_eval.py`; kor en verklig lokal eval och spara resultat.
8. Bygg minimal Streamlit-demo och testa den utan extern modell.
9. Skriv README och INTERVIEW fran den sparade resultatfilen, uppdatera ROADMAP, kor `ruff` och
   `pytest`, och gor sma commits pa engelska. Push sker bara efter uttryckligt godkannande.

## Definition av klart

- [ ] Engelsk README med problem, Mermaid-diagram, hogst fem korkommandon, datalicens,
  resultattabell fran `results/`, baslinjejamforelse, begransningar och "What I'd do next".
- [ ] Bilingvalt golden set i `data/eval/` och dokumenterad manuell granskning.
- [ ] Ett evalkommando som skapar en ny resultatfil med full spårbarhet.
- [ ] Enhetstester samt grona `ruff` och `pytest`.
- [ ] INTERVIEW.md med fem fragor och svarsiffror fran resultatet, tre designbeslut och vad som
  gick fel/hur det lostes.
- [ ] ROADMAP visar projekt 02 som klart forst nar allt ovan ar verifierat.

## Beslut att godkanna

- Kunskapsbasen ateranvander den licensierade SOU:n fran projekt 01 i stallet for en ny extern
  FAQ.
- Baslinjen "utan skydd" kors endast mot syntetiska, redan maskade testdata och far aldrig skicka
  verkliga eller oretuscherade personuppgifter till en LLM.
- Ogiltiga men personnummerliknande teststrangar maskeras anda; Luhn anvands for klassificering,
  inte som enda villkor for skydd.
