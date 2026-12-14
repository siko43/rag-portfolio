# PLAN – Projekt 06: RAG Evaluation Dashboard

Status: **klart** (2026-12-14). Resultat i `results/`, se README.

**Avvikelser från planen:**
- **Bedömningssetet** har 72 svar i stället för 60. Projekt 01 avböjde 24 av de 60 frågorna,
  så bara 36 riktiga svar fanns, och bara 1 av dem var fel. Därför fick varje riktigt svar en
  handskriven störning: 26 ändrade fakta och 10 påhittade tillägg. Filerna heter
  `labels_original.jsonl`, `perturbations.jsonl` och `judge_set.jsonl` i stället för
  `judge_labels.jsonl`.
- **Inställningen `OLLAMA_THINK`** tillkom i core, eftersom qwen3:8b annars förbrukade hela
  tokenbudgeten på dolt resonerande. Alla domare kördes med `think` = false.
- **Nyckelfakta-baslinjen** kompletterades med en baslinje för förankring: varje tal i svaret
  ska finnas i utdragen.
- **En etikett omprövades** efter första körningen (`w500-g16`). Båda körningarna är sparade.

## Problemet

Projekt 01 visade två svagheter i hur RAG brukar utvärderas:
- **Rätt citat betyder inte rätt svar.** Ett svar citerade rätt sida men angav fel datum.
- **Nyckelfakta som strängmatchning är grovt.** `"10"` matchar i vilket svar som helst som innehåller 10.

Dessutom är skillnader på 1–2 frågor brus, men tabellerna visar inga osäkerhetsintervall.

Projekt 06 bygger två saker:
1. **En LLM-domare** som bedömer varje svar: är det *korrekt* och är det *förankrat* i de utdrag
   som skickades? Domaren valideras mot mänskliga bedömningar, och det är den valideringen som
   är projektets huvudresultat. En domare som inte stämmer med människor är värdelös.
2. **En dashboard** (Streamlit) som läser alla `results/*.json` i repot. Den visar mått med
   konfidensintervall, jämför två körningar fråga för fråga och låter en klicka sig ner till
   svar, citat och utdrag.

## Golden set: bedömningsset (`data/eval/judge_labels.jsonl`)

- **Underlag:** svaren från en ny körning av projekt 01. Det blir 20 frågor × 3 chunkstorlekar
  = 60 svar, varav 30 på svenska och 30 på engelska.
- **Etiketter per svar**, satta för hand:
  - `correct`: svaret stämmer med dokumentet. Ett korrekt avböjande på en obesvarbar fråga räknas som korrekt.
  - `grounded`: varje påstående stöds av de utdrag som skickades till modellen.
  - En kort motivering.
- **Jag sätter etiketterna och du granskar dem**, precis som för golden set i 01. Alla
  siffror om domarens träffsäkerhet bygger på dem.
- **Hur svaren fördelar sig** mellan korrekta och felaktiga rapporteras öppet. Från 01 vet vi
  att de flesta svar är korrekta. Därför mäts *Cohens kappa* och inte bara träffsäkerhet,
  eftersom en domare som alltid säger "korrekt" annars får hög träffsäkerhet.

## Ändring i projekt 01 (krävs)

Resultatfilen i 01 sparar idag inte texten i de utdrag som skickades. Domaren behöver den för
att kunna bedöma förankring. Jag lägger därför till fältet `excerpts` (chunk-id, fil, sida,
text) per fråga i `run_eval.py` och gör en ny körning av 01, som sparas som en ny fil.
Den gamla resultatfilen och README-tabellerna i 01 rörs inte, men README får en notering om
den nya körningen. Svaren bör bli i stort sett desamma, eftersom temperaturen är 0, men det
mäts och redovisas i stället för att antas.

## Arkitektur

```
projects/01 results/*.json ─▶ adapter (gemensamt schema) ─▶ Streamlit-dashboard
                                      │
judge_labels.jsonl ─▶ LLM-domare (core.llm) ─▶ överensstämmelse vs människa ─▶ 06 results/
```

| Fil | Gör |
|---|---|
| `core/stats.py` | Wilson-intervall för andelar, bootstrap-intervall för medelvärden, exakt McNemar-test för parade jämförelser. Ren Python, återanvänds av senare projekt |
| `core/judge.py` | Domarprompt, JSON-svar, parsning med striktvalidering (ogiltigt svar ger ett fel, aldrig en gissning) |
| `eval_dashboard/runs.py` | Läser `results/*.json` från alla projekt till ett gemensamt schema |
| `eval_dashboard/agreement.py` | Träffsäkerhet, Cohens kappa, förväxlingsmatris, per språk |
| `app.py` | Dashboard: välj körning, måtten med intervall, jämför två körningar, detaljvy per fråga |
| `scripts/run_eval.py` | Kör domarna på bedömningssetet och sparar `results/<datum>.json` |
| `tests/` | Enhetstester med falsk LLM, inget nätverk |

## Eval (`uv run python projects/06-rag-eval-dashboard/scripts/run_eval.py`)

Domare som jämförs. Alla är lokala och gratis och finns redan installerade i Ollama:
- `qwen2.5:7b`, samma modell som skrev svaren. Det mäter *självbedömningsbias*.
- `qwen3:8b`, en annan och nyare modellfamilj.
- `gemma3:4b`, en mindre modell. Klarar en billigare domare jobbet?

Per domare och etikett (`correct` och `grounded`):

| Mått | Definition |
|---|---|
| Träffsäkerhet + 95 % Wilson-intervall | andel där domaren håller med människan |
| Cohens kappa | överensstämmelse justerad för slump |
| Förväxlingsmatris | särskilt *falskt godkända*, dvs. fel svar som domaren godkänner |
| Per språk | svenska och engelska var för sig |
| Ogiltiga domarsvar | andel svar som inte gick att tolka som JSON (räknas, döljs inte) |
| Latens och tokens per bedömning | från LLM-loggen |

**Baseline:** nyckelfaktakontrollen från 01 (strängmatchning) jämförs mot samma mänskliga
`correct`-etiketter. Domaren måste slå den för att vara värd sin kostnad.

## Byggordning (små commits)

1. `core/stats.py` + tester (kända värden för Wilson och McNemar)
2. 01: spara `excerpts` + ny körning → ny resultatfil
3. Bedömningsset: 60 svar, etiketter (du granskar)
4. `core/judge.py` + tester med falsk LLM
5. `agreement.py` + tester
6. `run_eval.py` → riktig körning → `results/`
7. `runs.py` (adapter) + tester
8. `app.py` (dashboard) + röktest med Streamlit AppTest
9. README, INTERVIEW.md, ROADMAP → 06 done

## Beslut jag tagit (säg till om du vill ändra)

- **Bara lokala domare.** En Anthropic-domare som jämförelse vore intressant men kostar pengar,
  så den kräver ditt ok och en kostnadsuppskattning först. Det går att lägga till senare genom
  att byta `LLM_PROVIDER`.
- **Binära etiketter** (ja/nej) i stället för skalor 1–5. De är lättare att sätta konsekvent
  och ger tydligare kappa.
- **60 svar är lite.** Intervallen blir breda (ungefär ±10–12 procentenheter vid 80 %
  träffsäkerhet), och det står i README i stället för att döljas.
- Dashboarden **läser bara filer** och anropar ingen LLM. Den går därför att köra utan Ollama.
